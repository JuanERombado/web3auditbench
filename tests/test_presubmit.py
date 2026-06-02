"""Tests for Phase 6 — Pre-Submit Reality Gate.

Lightweight tests: no network, no API keys, no real RPC.
"""

import json
import subprocess
import sys
from pathlib import Path

from auditbench.presubmit.models import PresubmitFindingInput
from auditbench.presubmit.live_state_gate import run_live_state_gate
from auditbench.presubmit.fork_poc_gate import run_fork_poc_gate
from auditbench.presubmit.attacker_path_gate import run_attacker_path_gate
from auditbench.presubmit.scope_gate import run_scope_gate
from auditbench.presubmit.duplicate_gate import run_duplicate_gate
from auditbench.presubmit.platform_gate import run_platform_gate
from auditbench.presubmit.decision_report import build_presubmit_decision, run_presubmit


def make_target(tmp_path: Path, finding_id: str = "F-001", *, title: str = "Unchecked transfer drains Vault") -> Path:
    tdir = tmp_path / "runs" / "demo"
    (tdir / "00_scope").mkdir(parents=True)
    (tdir / "05_findings").mkdir(parents=True)
    (tdir / "06_validation" / "poc_tasks" / "T-001").mkdir(parents=True)
    (tdir / "06_validation" / "results").mkdir(parents=True)
    (tdir / "07_reports" / "submission_packages" / f"immunefi_{finding_id}").mkdir(parents=True)
    (tdir / "target.json").write_text(json.dumps({"name": "Demo", "slug": "demo", "platform": "immunefi"}))
    (tdir / "00_scope" / "scope.md").write_text("In scope: contracts/Vault.sol 0x1234567890123456789012345678901234567890\n")
    finding = {
        "finding_id": finding_id,
        "title": title,
        "severity": "High",
        "affected_files": ["contracts/Vault.sol"],
        "affected_functions": ["withdraw(uint256)"],
        "affected_addresses": ["0x1234567890123456789012345678901234567890"],
        "attack_path": "Unprivileged attacker calls withdraw(uint256) through the public production withdrawal flow.",
        "impact": "Direct theft of user funds quantified as excess withdrawal.",
        "root_cause": "Missing accounting update before transfer.",
    }
    (tdir / "05_findings" / "top_findings.json").write_text(json.dumps({"findings": [finding]}))
    (tdir / "06_validation" / "results" / "validation_results.json").write_text(json.dumps({"tasks": [{"finding_id": finding_id, "status": "validated", "task_id": "T-001"}]}))
    report = "# Unchecked transfer drains Vault\n\nAttacker: unprivileged user.\nPath: calls withdraw(uint256) public production flow.\nImpact: direct theft of user funds.\n"
    report_path = tdir / "07_reports" / "submission_packages" / f"immunefi_{finding_id}" / "report.md"
    report_path.write_text(report)
    (tdir / "06_validation" / "poc_tasks" / "T-001" / "SuggestedPoC.t.sol").write_text("function testExploit() public { vm.prank(attacker); vault.withdraw(1 ether); }\n")
    return tdir


def input_for(tdir: Path, finding_id: str = "F-001", platform: str = "immunefi", **overrides) -> PresubmitFindingInput:
    data = PresubmitFindingInput.from_target(tdir, finding_id, platform).__dict__
    data.update(overrides)
    return PresubmitFindingInput(**data)


def test_live_state_gate_marks_live_state_disproves_when_expected_zero_but_live_config_nonzero(tmp_path):
    tdir = make_target(tmp_path)
    out = tdir / "08_presubmit"
    out.mkdir()
    (out / "live_checks.json").write_text(json.dumps({"checks": [{"name": "config", "address": "0x1234567890123456789012345678901234567890", "abi": "function config() view returns (uint256)", "expected": "0", "operator": "equals", "mock_value": "16382"}]}))
    result = run_live_state_gate(input_for(tdir, rpc_url_optional="mock://local"), out)
    assert result.status == "fail"
    assert any("LIVE_STATE_DISPROVES" in r for r in result.reasons)


def test_fork_poc_gate_detects_vm_store_as_dangerous_when_it_modifies_claimed_vulnerable_config(tmp_path):
    tdir = make_target(tmp_path)
    poc = tdir / "06_validation" / "poc_tasks" / "T-001" / "SuggestedPoC.t.sol"
    poc.write_text("function testExploit() public { vm.store(address(beraChef), CONFIG_SLOT, bytes32(0)); exploit(); }\n")
    result = run_fork_poc_gate(input_for(tdir, claimed_production_path="depends on zero config"), tdir / "08_presubmit")
    assert result.status == "fail"
    assert any("SYNTHETIC_POC_ONLY" in r for r in result.reasons)


def test_fork_poc_gate_allows_harmless_setup_cheatcodes(tmp_path):
    tdir = make_target(tmp_path)
    result = run_fork_poc_gate(input_for(tdir), tdir / "08_presubmit")
    assert result.status in {"pass", "warning"}
    assert not any("SYNTHETIC_POC_ONLY" in r for r in result.reasons)


def test_attacker_path_gate_rejects_admin_only_path(tmp_path):
    tdir = make_target(tmp_path)
    inp = input_for(tdir, claimed_attacker="owner/admin", claimed_production_path="owner calls setFee")
    result = run_attacker_path_gate(inp, tdir / "08_presubmit")
    assert result.status == "fail"
    assert any("NO_REAL_ATTACKER_PATH" in r for r in result.reasons)


def test_scope_gate_marks_unknown_when_asset_not_in_scope(tmp_path):
    tdir = make_target(tmp_path)
    inp = input_for(tdir, affected_files=["contracts/OutOfScope.sol"], affected_addresses=[])
    result = run_scope_gate(inp, tdir / "08_presubmit")
    assert result.status == "unknown"


def test_duplicate_gate_marks_fatal_when_exact_known_issue_appears_in_local_notes(tmp_path):
    tdir = make_target(tmp_path, title="BeraChef uninitialized params")
    (tdir / "08_lessons").mkdir()
    (tdir / "08_lessons" / "known.md").write_text("Known issue: BeraChef uninitialized params from Spearbit prior report\n")
    result = run_duplicate_gate(input_for(tdir, title="BeraChef uninitialized params"), tdir / "08_presubmit")
    assert result.status == "fail"
    assert any("DUPLICATE_RISK_FATAL" in r for r in result.reasons)


def test_platform_gate_rejects_immunefi_synthetic_only_poc(tmp_path):
    tdir = make_target(tmp_path)
    synthetic = [type("R", (), {"gate_name": "fork_poc", "status": "fail", "reasons": ["SYNTHETIC_POC_ONLY: vm.store creates vulnerable config"], "evidence": [], "next_actions": []})()]
    result = run_platform_gate(input_for(tdir, platform="immunefi"), tdir / "08_presubmit", prior_results=synthetic)
    assert result.status == "fail"


def test_platform_gate_allows_cantina_candidate_with_validated_local_poc_and_no_fatal_blockers(tmp_path):
    tdir = make_target(tmp_path)
    result = run_platform_gate(input_for(tdir, platform="cantina"), tdir / "08_presubmit", prior_results=[])
    assert result.status == "pass"


def test_decision_report_produces_submit_ready_only_when_all_required_gates_pass(tmp_path):
    tdir = make_target(tmp_path)
    inp = input_for(tdir)
    passing = [
        type("R", (), {"gate_name": name, "status": "pass", "reasons": [], "evidence": [], "next_actions": []})()
        for name in ["scope", "attacker_path", "fork_poc", "duplicate", "platform"]
    ]
    decision = build_presubmit_decision(inp, passing, tdir / "08_presubmit")
    assert decision.final_status == "SUBMIT_READY"
    assert decision.submit_ready is True


def test_presubmit_command_writes_all_expected_output_files(tmp_path):
    tdir = make_target(tmp_path)
    run_presubmit(tdir, "F-001", "immunefi")
    out = tdir / "08_presubmit"
    for name in ["presubmit_input.json", "scope_gate.json", "live_state_checks.json", "attacker_path.md", "fork_poc_gate.json", "duplicate_sweep.md", "platform_gate.json", "presubmit_decision.md", "presubmit_decision.json", "NEXT_ACTIONS.md"]:
        assert (out / name).exists(), name
