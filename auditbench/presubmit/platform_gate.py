"""Platform-specific pre-submit rule fit."""

import json
from pathlib import Path
from auditbench.presubmit.models import GateResult, PresubmitFindingInput, FATAL_BLOCKERS

IMPACT_TERMS = ["loss", "theft", "steal", "drain", "over-mint", "undercollateral", "under-collateral", "freeze", "privilege", "unauthorized", "funds", "direct"]


def run_platform_gate(inp: PresubmitFindingInput, out_dir: Path, prior_results: list | None = None) -> GateResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    prior_results = prior_results or []
    reasons, evidence, next_actions = [], [], []
    prior_text = "\n".join("\n".join(getattr(r, "reasons", [])) for r in prior_results)
    impact_text = (inp.claimed_impact + " " + inp.title).lower()
    no_impact = not any(t in impact_text for t in IMPACT_TERMS)
    if inp.platform == "immunefi":
        for blocker in FATAL_BLOCKERS:
            if blocker in prior_text:
                reasons.append(f"{blocker}: Immunefi strictness rejects this blocker before submission.")
        if no_impact:
            reasons.append("NO_MEASURABLE_IMPACT: Immunefi requires real production security impact, not design concern/theory.")
        status = "fail" if reasons else "pass"
        if not reasons:
            reasons.append("Immunefi rule fit passed: no synthetic-only PoC, live-state disproof, missing attacker path, or no-impact blocker detected.")
    elif inp.platform == "cantina":
        for blocker in FATAL_BLOCKERS:
            if blocker in prior_text:
                reasons.append(f"{blocker}: Cantina candidate blocked by fatal pre-submit gate.")
        if inp.severity in {"High", "Critical"} and not inp.validation_result_path:
            reasons.append("Cantina High/Critical candidates need validated PoC evidence when scope/rules require it.")
        status = "fail" if reasons else "pass"
        if not reasons:
            reasons.append("Cantina rule fit passed for a validated candidate with no fatal blockers.")
    else:
        status = "warning" if no_impact else "pass"
        reasons.append("Generic platform fallback applied; verify platform-specific out-of-scope and severity rules manually." if status == "warning" else "Generic platform fallback found no obvious rule blocker.")
    if status == "fail":
        next_actions.append("Do not submit until platform blocker is resolved with production evidence.")
    result = GateResult("platform", status, reasons, evidence, next_actions)
    (out_dir / "platform_gate.json").write_text(json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8")
    return result
