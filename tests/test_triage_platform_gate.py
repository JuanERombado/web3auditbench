"""Test platform rejection simulator."""

from auditbench.triage.models import NormalizedFinding
from auditbench.triage.platform_gate import simulate_platform_rejection


def _make(**kwargs):
    defaults = {
        "finding_id": "",
        "title": "Test",
        "severity": kwargs.get("severity", "High"),
        "confidence": kwargs.get("confidence", "High"),
        "affected_files": kwargs.get("affected_files", ["Vault.sol"]),
        "affected_functions": kwargs.get("affected_functions", ["withdraw()"]),
        "attack_path": kwargs.get("attack_path", ["1. Call", "2. Exploit"]),
        "impact": "Loss of funds",
        "evidence": ["line 42"],
        "needs_poc": kwargs.get("needs_poc", False),
        "triage_status": "candidate",
        "rejection_reasons": [],
    }
    return NormalizedFinding(**defaults)


def test_no_poc_added():
    result = simulate_platform_rejection([_make(needs_poc=True)])
    assert "no_poc" in result[0].rejection_reasons


def test_low_confidence_gets_speculative():
    result = simulate_platform_rejection([_make(confidence="Low")])
    assert "speculative" in result[0].rejection_reasons


def test_missing_attack_path():
    result = simulate_platform_rejection([_make(attack_path=[])])
    assert "missing_attack_path" in result[0].rejection_reasons


def test_informational_only():
    result = simulate_platform_rejection([_make(severity="Informational", evidence=[], attack_path=[])])
    assert "informational_only" in result[0].rejection_reasons


def test_good_finding_minimal_rejection():
    result = simulate_platform_rejection([_make()])
    assert len(result[0].rejection_reasons) <= 2
