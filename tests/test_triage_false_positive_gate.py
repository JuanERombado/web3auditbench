"""Test false-positive gate."""

from auditbench.triage.models import NormalizedFinding
from auditbench.triage.false_positive_gate import gate_false_positives


def _make(title, **kwargs):
    defaults = {
        "finding_id": "",
        "title": title,
        "affected_files": kwargs.get("affected_files", ["Vault.sol"]),
        "affected_functions": kwargs.get("affected_functions", ["withdraw()"]),
        "attack_path": kwargs.get("attack_path", ["1. Call withdraw", "2. Drain funds"]),
        "impact": kwargs.get("impact", "Loss of funds"),
        "confidence": kwargs.get("confidence", "High"),
        "root_cause": kwargs.get("root_cause", ""),
        "evidence": kwargs.get("evidence", ["line 42"]),
    }
    return NormalizedFinding(**defaults)


def test_admin_only_rejected():
    f = _make("Admin can withdraw all funds",
              root_cause="admin can call withdraw and send funds to any address",
              affected_files=["Vault.sol"], affected_functions=["withdraw()"],
              attack_path=["1. Admin calls withdraw()", "2. Funds sent to any address"])
    result = gate_false_positives([f])
    assert result[0].triage_status == "weak_reject"
    assert "admin_action_only" in result[0].rejection_reasons


def test_admin_with_amplifier_passes():
    f = _make("Admin frontrun enables oracle manipulation",
              root_cause="admin can frontrun oracle updates and manipulate pricing before user withdraws",
              affected_files=["Oracle.sol"], affected_functions=["updatePrice()"])
    result = gate_false_positives([f])
    # Should NOT be rejected because it mentions "frontrun" (unprivileged amplifier)
    assert result[0].triage_status != "weak_reject"


def test_missing_files_rejected():
    f = _make("Vague finding", affected_files=[], attack_path=[])
    result = gate_false_positives([f])
    assert result[0].triage_status == "weak_reject"
    assert "missing_affected_code" in result[0].rejection_reasons


def test_missing_attack_path_rejected():
    f = _make("No attack path", affected_files=["Vault.sol"], attack_path=[])
    result = gate_false_positives([f])
    assert "missing_attack_path" in result[0].rejection_reasons


def test_missing_impact_rejected():
    f = _make("No impact", affected_files=["Vault.sol"],
              attack_path=["1. call"], impact="")
    result = gate_false_positives([f])
    assert "no_direct_security_impact" in result[0].rejection_reasons


def test_best_practice_only_rejected():
    f = _make("Should use SafeMath for readability",
              root_cause="best practice recommendation", confidence="Low",
              attack_path=[])
    result = gate_false_positives([f])
    assert "best_practice_only" in result[0].rejection_reasons


def test_speculative_language_flag():
    f = _make("Maybe possible reentrancy could maybe be exploited",
              root_cause="maybe there could be a reentrancy might seem exploitable",
              confidence="Low", attack_path=[])
    result = gate_false_positives([f])
    assert "speculative" in result[0].rejection_reasons


def test_good_finding_unaffected():
    f = _make("Reentrancy in Vault.withdraw",
              root_cause="External call before state change in withdraw()",
              affected_files=["Vault.sol"], affected_functions=["withdraw()"],
              attack_path=["1. Deposit funds", "2. Call withdraw()", "3. Re-enter during external call", "4. Drain contract"],
              impact="Complete fund drain possible",
              evidence=["Line 42: call() before balance update", "Line 55: balance decrement after external call"])
    result = gate_false_positives([f])
    assert result[0].triage_status == "candidate"
    assert len(result[0].rejection_reasons) == 0
