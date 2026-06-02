"""Attacker-path gate: reject admin-only and non-canonical production paths."""

import json
from pathlib import Path
from auditbench.presubmit.models import GateResult, PresubmitFindingInput

ADMIN_TERMS = ["owner", "admin", "governance", "multisig", "operator only", "onlyowner", "onlyrole", "privileged"]
REAL_ACTOR_TERMS = ["unprivileged", "user", "attacker", "keeper", "validator", "searcher", "borrower", "trader", "depositor", "withdraw"]
CANONICAL_TERMS = ["public", "external", "calls", "normal", "production", "flow", "function", "deposit", "withdraw", "swap", "claim"]


def run_attacker_path_gate(inp: PresubmitFindingInput, out_dir: Path) -> GateResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    report = Path(inp.report_path).read_text(errors="ignore") if inp.report_path and Path(inp.report_path).exists() else ""
    claimed_text = "\n".join([inp.claimed_attacker, inp.claimed_production_path]).lower()
    text = "\n".join([claimed_text, report.lower()])
    # Claimed admin/owner/governance reachability is fatal unless the claim itself
    # documents an accepted unprivileged amplifier. Do not let generic report text
    # accidentally rescue an admin-only claimed path.
    admin_only = any(t in claimed_text for t in ADMIN_TERMS) and not any(t in claimed_text for t in ["front-run", "frontrun", "race", "amplifier", "unprivileged"])
    has_actor = any(t in text for t in REAL_ACTOR_TERMS)
    has_path = any(t in text for t in CANONICAL_TERMS) and (inp.affected_functions or "(" in text)
    if admin_only:
        result = GateResult("attacker_path", "fail", ["NO_REAL_ATTACKER_PATH: exploit depends on owner/admin/governance-only action without accepted unprivileged amplifier."], [], ["Identify a real authorized/unprivileged actor and canonical production trigger, or kill finding."])
    elif not has_actor:
        result = GateResult("attacker_path", "fail", ["NO_REAL_ATTACKER_PATH: no realistic attacker role identified."], [], ["Name the actor that can trigger the vulnerable path in production."])
    elif not has_path:
        result = GateResult("attacker_path", "unknown", ["Canonical production function path is not sufficiently documented."], inp.affected_functions, ["Document exact normal production function sequence; no bypassed init/manual state."])
    else:
        result = GateResult("attacker_path", "pass", ["Realistic attacker role and canonical production path are documented."], inp.affected_functions, [])
    (out_dir / "attacker_path.md").write_text(_render(result) + "\n", encoding="utf-8")
    return result


def _render(result: GateResult) -> str:
    return f"# Attacker Path Gate\n\nStatus: **{result.status}**\n\n## Reasons\n" + "\n".join(f"- {r}" for r in result.reasons) + "\n\n## Next actions\n" + "\n".join(f"- {a}" for a in result.next_actions)
