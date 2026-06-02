"""Live-state gate: read-only RPC/mock checks for production config premises."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path
from auditbench.presubmit.models import GateResult, PresubmitFindingInput


def run_live_state_gate(inp: PresubmitFindingInput, out_dir: Path) -> GateResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    checks_path = out_dir / "live_checks.json"
    output_path = out_dir / "live_state_checks.json"
    if not checks_path.exists():
        result = GateResult("live_state", "unknown", ["No live_checks.json provided; live production config/state was not proven."], [], ["Create runs/<target>/08_presubmit/live_checks.json and rerun presubmit-live-state with RPC."])
        output_path.write_text(json.dumps({"result": result.to_dict(), "checks": []}, indent=2) + "\n", encoding="utf-8")
        return result
    data = json.loads(checks_path.read_text())
    failures, warnings, evidence = [], [], []
    for check in data.get("checks", []):
        value = _read_value(inp.rpc_url_optional, check)
        ok = _compare(value, str(check.get("operator", "equals")), str(check.get("expected", "")))
        ev = {"name": check.get("name"), "address": check.get("address"), "operator": check.get("operator"), "expected": check.get("expected"), "value": value, "pass": ok}
        evidence.append(json.dumps(ev, sort_keys=True))
        if value is None:
            warnings.append(f"Live check {check.get('name')} could not be executed without RPC/mock_value.")
        elif not ok:
            failures.append(f"LIVE_STATE_DISPROVES: {check.get('name')} value {value} does not satisfy {check.get('operator')} {check.get('expected')}")
    if failures:
        result = GateResult("live_state", "fail", failures, evidence, ["Drop or revise finding premise; live/forked production state contradicts it."])
    elif warnings:
        result = GateResult("live_state", "unknown", warnings, evidence, ["Provide RPC URL or mockable fork evidence for all critical config values."])
    else:
        result = GateResult("live_state", "pass", ["All configured read-only live-state checks support the premise."], evidence, [])
    output_path.write_text(json.dumps({"result": result.to_dict(), "checks": evidence}, indent=2) + "\n", encoding="utf-8")
    return result


def _read_value(rpc_url: str, check: dict) -> str | None:
    if "mock_value" in check:
        return str(check["mock_value"])
    if not rpc_url:
        return None
    if rpc_url.startswith("mock://"):
        return str(check.get("mock_value")) if "mock_value" in check else None
    # Minimal read-only eth_call support for simple zero-arg view functions.
    try:
        import hashlib
        sig = re.search(r"function\s+([^;{]+)", check.get("abi", ""))
        if not sig:
            return None
        # Python stdlib lacks keccak; use user-supplied selector when available.
        selector = check.get("selector")
        if not selector:
            return None
        payload = {"jsonrpc": "2.0", "id": 1, "method": "eth_call", "params": [{"to": check["address"], "data": selector}, "latest"]}
        req = urllib.request.Request(rpc_url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        resp = json.loads(urllib.request.urlopen(req, timeout=10).read().decode())
        raw = resp.get("result")
        if isinstance(raw, str) and raw.startswith("0x"):
            return str(int(raw, 16))
    except Exception:
        return None
    return None


def _compare(value: str | None, operator: str, expected: str) -> bool:
    if value is None:
        return False
    def num(x):
        try:
            return int(str(x), 0)
        except ValueError:
            return None
    vnum, enum = num(value), num(expected)
    left, right = (vnum, enum) if vnum is not None and enum is not None else (str(value), str(expected))
    if operator == "equals": return left == right
    if operator == "not_equals": return left != right
    if operator == "gt": return vnum is not None and enum is not None and vnum > enum
    if operator == "gte": return vnum is not None and enum is not None and vnum >= enum
    if operator == "lt": return vnum is not None and enum is not None and vnum < enum
    if operator == "lte": return vnum is not None and enum is not None and vnum <= enum
    if operator == "nonzero": return vnum is not None and vnum != 0
    if operator == "zero": return vnum is not None and vnum == 0
    return False
