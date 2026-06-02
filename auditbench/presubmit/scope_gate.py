"""Scope gate: confirm claimed asset/address is explicitly or plausibly in scope."""

from pathlib import Path
import json
from auditbench.presubmit.models import GateResult, PresubmitFindingInput


def run_scope_gate(inp: PresubmitFindingInput, out_dir: Path) -> GateResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    scope_text = ""
    if inp.scope_path and Path(inp.scope_path).exists():
        scope_text += Path(inp.scope_path).read_text(errors="ignore")
    meta = _read_report_metadata(inp)
    scope_text_l = (scope_text + "\n" + json.dumps(meta)).lower()
    assets = [*inp.affected_files, *inp.affected_addresses]
    if not assets:
        result = GateResult("scope", "unknown", ["No affected asset/address provided; cannot prove in-scope asset."], [], ["Add affected file, contract, or deployed address and source it from scope docs."])
    else:
        matched = [a for a in assets if a and a.lower() in scope_text_l]
        if matched:
            result = GateResult("scope", "pass", ["Affected asset/address is mentioned in scope or report metadata."], matched, [])
        elif not scope_text_l.strip():
            result = GateResult("scope", "unknown", ["No scope.md or metadata available; scope cannot be confirmed."], [], ["Add runs/<target>/00_scope/scope.md or package metadata with in-scope assets."])
        else:
            result = GateResult("scope", "unknown", ["Affected asset/address was not found in available scope text; do not treat as pass."], assets, ["Confirm asset/address from official scope docs before submission."])
    (out_dir / "scope_gate.json").write_text(json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8")
    return result


def _read_report_metadata(inp: PresubmitFindingInput) -> dict:
    if not inp.report_path:
        return {}
    base = Path(inp.report_path).parent
    meta = base / "metadata.json"
    if meta.exists():
        try:
            return json.loads(meta.read_text())
        except json.JSONDecodeError:
            return {}
    return {}
