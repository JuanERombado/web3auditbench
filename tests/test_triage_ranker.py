"""Test ranking logic."""

from auditbench.triage.models import NormalizedFinding
from auditbench.triage.ranker import rank_findings


def _make(score=50, status="candidate", confidence="Medium", has_path=True):
    return NormalizedFinding(
        finding_id="",
        title=f"Finding score={score}",
        score=score,
        triage_status=status,
        confidence=confidence,
        attack_path=["1. Call", "2. Exploit"] if has_path else [],
        impact="Loss of funds",
    )


def test_higher_score_first():
    findings = [_make(score=30), _make(score=90), _make(score=60)]
    ranked = rank_findings(findings)
    assert ranked[0].score == 90
    assert ranked[1].score == 60
    assert ranked[2].score == 30


def test_weak_reject_at_bottom():
    findings = [
        _make(score=82, status="high_value_candidate"),
        _make(score=30, status="weak_reject"),
        _make(score=70, status="candidate"),
        _make(score=99, status="high_value_candidate"),
    ]
    ranked = rank_findings(findings)
    assert ranked[0].score == 99
    assert ranked[1].score == 82
    assert ranked[2].score == 70
    assert ranked[3].triage_status == "weak_reject"


def test_duplicate_at_bottom():
    findings = [
        _make(score=80, status="candidate"),
        _make(score=50, status="duplicate"),
        _make(score=90, status="high_value_candidate"),
    ]
    ranked = rank_findings(findings)
    assert ranked[0].score == 90
    assert ranked[-1].triage_status == "duplicate"


def test_empty_list():
    assert rank_findings([]) == []
