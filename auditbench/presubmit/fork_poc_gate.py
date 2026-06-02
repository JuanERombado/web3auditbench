"""Fork/local PoC realism gate."""

import json
import re
from pathlib import Path
from auditbench.presubmit.models import GateResult, PresubmitFindingInput

DANGEROUS_PATTERNS = ["vm.store", "stdstore", "sstore", "assembly { sstore", "bypass initialization", "manual zero", "force zero", "bytes32(0)"]
SETUP_PATTERNS = ["deal(", "vm.deal", "vm.prank", "startPrank", "mockCall", "etch", "warp", "roll", "mint"]
PREMISE_TERMS = ["config", "delay", "param", "commission", "allocation", "weight", "zero", "uninitialized", "initialized"]


def run_fork_poc_gate(inp: PresubmitFindingInput, out_dir: Path) -> GateResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    pocs = []
    if inp.poc_path and Path(inp.poc_path).exists():
        pocs = [Path(inp.poc_path)]
    else:
        root = out_dir.parent / "06_validation" / "poc_tasks"
        pocs = [p for p in root.glob("**/*") if p.is_file() and p.suffix in {".sol", ".js", ".ts", ".py"}]
    text = "\n".join(p.read_text(errors="ignore") for p in pocs).lower()
    evidence = []
    for pat in [*DANGEROUS_PATTERNS, *SETUP_PATTERNS]:
        if pat.lower() in text:
            evidence.append(f"Detected {pat}")
    production_text = (inp.claimed_production_path + " " + inp.title + " " + inp.claimed_impact).lower()
    premise_sensitive = any(t in production_text for t in PREMISE_TERMS)
    dangerous = any(p.lower() in text for p in DANGEROUS_PATTERNS)
    vm_store = "vm.store" in text or "sstore" in text
    if vm_store and (premise_sensitive or re.search(r"store\([^\n]*(0|bytes32\(0\))", text)):
        result = GateResult("fork_poc", "fail", ["SYNTHETIC_POC_ONLY: PoC uses vm.store/direct storage writes to create or zero the vulnerable configuration instead of reaching it through production flow."], evidence, ["Prove a production path to that state or replace with fork PoC using live config."])
    elif dangerous:
        result = GateResult("fork_poc", "warning", ["Dangerous cheatcodes/direct state mutation detected; classify whether setup-only or premise dependency."], evidence, ["Document why artificial state does not create the vulnerability premise."])
    elif evidence:
        result = GateResult("fork_poc", "pass", ["Only setup-convenience cheatcodes detected; no premise-changing state mutation found."], evidence, [])
    elif not text.strip():
        result = GateResult("fork_poc", "unknown", ["No PoC/test file found for realism inspection."], [], ["Add fork or realistic local PoC evidence."])
    else:
        result = GateResult("fork_poc", "pass", ["PoC did not contain dangerous synthetic-state patterns."], evidence, [])
    (out_dir / "fork_poc_gate.json").write_text(json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8")
    return result
