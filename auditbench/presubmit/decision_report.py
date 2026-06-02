"""Combine pre-submit gates and write final decision artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from auditbench.presubmit.models import FATAL_BLOCKERS, GateResult, PresubmitDecision, PresubmitFindingInput
from auditbench.presubmit.scope_gate import run_scope_gate
from auditbench.presubmit.live_state_gate import run_live_state_gate
from auditbench.presubmit.attacker_path_gate import run_attacker_path_gate
from auditbench.presubmit.fork_poc_gate import run_fork_poc_gate
from auditbench.presubmit.duplicate_gate import run_duplicate_gate
from auditbench.presubmit.platform_gate import run_platform_gate
from auditbench.dashboard.scope import verify_scope


def run_presubmit(target_dir: Path, finding_id: str, platform: str, rpc_url: str = "") -> PresubmitDecision:
    out_dir = target_dir / "08_presubmit"
    out_dir.mkdir(parents=True, exist_ok=True)
    inp = PresubmitFindingInput.from_target(target_dir, finding_id, platform, rpc_url)
    (out_dir / "presubmit_input.json").write_text(json.dumps(inp.to_dict(), indent=2) + "\n", encoding="utf-8")
    results = [
        _scope_lock_gate(target_dir),
        run_scope_gate(inp, out_dir),
        run_live_state_gate(inp, out_dir),
        run_attacker_path_gate(inp, out_dir),
        run_fork_poc_gate(inp, out_dir),
        run_duplicate_gate(inp, out_dir),
    ]
    results.append(run_platform_gate(inp, out_dir, results))
    return build_presubmit_decision(inp, results, out_dir)


def _scope_lock_gate(target_dir: Path) -> GateResult:
    result = verify_scope(target_dir)
    if result["status"] == "missing":
        return GateResult(
            gate_name="scope_lock_gate",
            status="fail",
            reasons=["OUT_OF_SCOPE: missing SCOPE_LOCK.md or scope_manifest.json"],
            next_actions=["Run python -m auditbench lock-scope --target <target> before presubmit."],
        )
    if result["mismatches"]:
        return GateResult(
            gate_name="scope_lock_gate",
            status="fail",
            reasons=["OUT_OF_SCOPE: scope hash mismatch in artifacts"],
            evidence=[m["path"] for m in result["mismatches"]],
            next_actions=["Regenerate mismatched artifacts from the locked scope."],
        )
    if result["status"] == "warning":
        return GateResult(
            gate_name="scope_lock_gate",
            status="warning",
            reasons=["Some artifacts do not carry scope_hash."],
            evidence=result["missing_hash"][:20],
        )
    return GateResult(
        gate_name="scope_lock_gate",
        status="pass",
        reasons=[f"Scope lock verified: {result['scope_hash']}"],
    )


def build_presubmit_decision(inp: PresubmitFindingInput, gate_results: list, out_dir: Path) -> PresubmitDecision:
    out_dir.mkdir(parents=True, exist_ok=True)
    fatal = []
    warnings = []
    evidence_paths = []
    actions = []
    for r in gate_results:
        reasons = list(getattr(r, "reasons", []))
        for reason in reasons:
            for blocker in FATAL_BLOCKERS:
                if blocker in reason and blocker not in fatal:
                    fatal.append(blocker)
        if getattr(r, "status", "") in {"warning", "unknown"}:
            warnings.extend(reasons)
        evidence_paths.extend(str(e) for e in getattr(r, "evidence", []))
        actions.extend(str(a) for a in getattr(r, "next_actions", []))
    fail_statuses = {getattr(r, "status", "") for r in gate_results}
    if fatal:
        final = fatal[0]
    elif "fail" in fail_statuses:
        final = "DO_NOT_SUBMIT"
    elif "unknown" in fail_statuses or "warning" in fail_statuses:
        final = "NEEDS_MORE_PROOF"
    else:
        final = "SUBMIT_READY"
    submit_ready = final == "SUBMIT_READY"
    if not submit_ready and not actions:
        actions.append("Collect missing production evidence, then rerun pre-submit gate.")
    decision = PresubmitDecision(
        finding_id=inp.finding_id,
        final_status=final,
        submit_ready=submit_ready,
        fatal_blockers=fatal,
        warnings=warnings,
        evidence_paths=list(dict.fromkeys(evidence_paths)),
        required_next_actions=list(dict.fromkeys(actions)),
        decision_summary=_summary(final, fatal, warnings),
        scope_hash=getattr(inp, "scope_hash", ""),
    )
    (out_dir / "presubmit_decision.json").write_text(json.dumps(decision.to_dict(), indent=2) + "\n", encoding="utf-8")
    (out_dir / "presubmit_decision.md").write_text(render_decision_md(inp, gate_results, decision) + "\n", encoding="utf-8")
    (out_dir / "NEXT_ACTIONS.md").write_text(render_next_actions(decision) + "\n", encoding="utf-8")
    return decision


def render_decision_md(inp: PresubmitFindingInput, gate_results: list, decision: PresubmitDecision) -> str:
    lines = [
        "# Phase 6: Pre-Submit Reality Gate Decision",
        "",
        f"Finding: **{inp.finding_id}** — {inp.title}",
        f"Platform: **{inp.platform}**",
        f"Final status: **{decision.final_status}**",
        f"Submit ready: **{decision.submit_ready}**",
        "",
        "## Gate Results",
    ]
    for r in gate_results:
        lines += [f"### {getattr(r, 'gate_name', 'gate')}", f"Status: **{getattr(r, 'status', '')}**", ""]
        lines += [f"- {x}" for x in getattr(r, "reasons", [])] or ["- No issues recorded."]
        lines.append("")
    lines += ["## Fatal blockers", *(f"- {b}" for b in decision.fatal_blockers or ["None"]), "", "## Required next actions", *(f"- {a}" for a in decision.required_next_actions or ["None"])]
    return "\n".join(lines)


def render_next_actions(decision: PresubmitDecision) -> str:
    if decision.submit_ready:
        return "# NEXT ACTIONS\n\n- Final status is SUBMIT_READY. Proceed only after normal platform-safe submission handling."
    return "# NEXT ACTIONS\n\n" + "\n".join(f"- {a}" for a in decision.required_next_actions)


def _summary(final: str, fatal: list[str], warnings: list[str]) -> str:
    if final == "SUBMIT_READY":
        return "All required pre-submit gates passed."
    if fatal:
        return "Fatal blocker(s) prevent submission: " + ", ".join(fatal)
    return "More proof is required before submission."
