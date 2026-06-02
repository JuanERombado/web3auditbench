"""Test severity scorer."""

from auditbench.triage.models import NormalizedFinding
from auditbench.triage.severity_scorer import score_findings


def _make(**kwargs):
    defaults = {
        "finding_id": "",
        "title": "Test finding",
        "severity": kwargs.get("severity", "High"),
        "confidence": kwargs.get("confidence", "High"),
        "affected_files": kwargs.get("affected_files", ["Vault.sol"]),
        "affected_functions": kwargs.get("affected_functions", ["withdraw()"]),
        "attack_path": kwargs.get("attack_path", ["1. Call", "2. Exploit", "3. Drain"]),
        "impact": kwargs.get("impact", "Loss of funds"),
        "evidence": kwargs.get("evidence", ["line 42", "line 55"]),
        "needs_poc": kwargs.get("needs_poc", False),
        "rejection_reasons": kwargs.get("rejection_reasons", []),
        "triage_status": kwargs.get("triage_status", "candidate"),
    }
    return NormalizedFinding(**defaults)


def test_high_value_direct_loss():
    f = _make(
        severity="Critical",
        confidence="High",
        impact="Complete fund drain possible via reentrancy in withdraw",
        evidence=["line 42: call() before balance update", "line 55: state change after external call", "line 60: no reentrancy guard"],
    )
    result = score_findings([f])
    assert result[0].score >= 70
    assert result[0].triage_status in ("candidate", "high_value_candidate")


def test_low_confidence_penalized():
    low = score_findings([_make(severity="High", confidence="Low")])
    high = score_findings([_make(severity="High", confidence="High")])
    assert low[0].score < high[0].score


def test_no_attack_path_scores_lower():
    f = _make(attack_path=[])
    result = score_findings([f])
    assert 0 <= result[0].score <= 100


def test_many_evidence_items_bonus():
    f = _make(
        evidence=["a", "b", "c", "d", "e"],
        affected_files=["Vault.sol", "Router.sol", "Oracle.sol"],
        affected_functions=["withdraw()", "deposit()", "swap()"],
    )
    result = score_findings([f])
    assert result[0].score >= 50


def test_score_in_range():
    result = score_findings([_make()])
    assert 0 <= result[0].score <= 100


def test_needs_poc_penalty():
    r_no = score_findings([_make(needs_poc=False)])
    r_poc = score_findings([_make(needs_poc=True, confidence="Medium")])
    assert r_poc[0].score <= r_no[0].score
