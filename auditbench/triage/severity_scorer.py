"""Severity scorer: re-score findings 0-100 independently of agent-provided severity."""

from typing import List

from auditbench.triage.models import NormalizedFinding


def _severity_base_score(finding: NormalizedFinding) -> int:
    """Base score from agent-provided severity."""
    sev = finding.severity.lower() if finding.severity else ""
    if "critical" in sev:
        return 40
    elif "high" in sev:
        return 30
    elif "medium" in sev:
        return 20
    elif "low" in sev:
        return 10
    return 5


def _confidence_bonus(finding: NormalizedFinding) -> int:
    """Bonus for confidence level."""
    conf = finding.confidence.lower() if finding.confidence else ""
    if "high" in conf:
        return 15
    elif "medium" in conf:
        return 10
    elif "low" in conf:
        return 2
    return 5


def _impact_score(finding: NormalizedFinding) -> int:
    """Score based on impact description."""
    impact = (finding.impact or "").lower()

    score = 0
    if any(w in impact for w in ["drain", "theft", "steal", "loss of funds",
                                  "unauthorized transfer", "rug pull"]):
        score += 15
    elif any(w in impact for w in ["freeze", "lock", "permanent lock",
                                     "asset freeze", "dos", "denial"]):
        score += 10
    elif any(w in impact for w in ["insolvency", "accounting", "mint unlimited",
                                     "infinite mint", "inflate"]):
        score += 12
    elif any(w in impact for w in ["manipulation", "oracle", "price"]):
        score += 10
    elif any(w in impact for w in ["privilege", "escalation", "unauthorized"]):
        score += 8
    return score


def _evidence_score(finding: NormalizedFinding) -> int:
    """Score based on evidence quality."""
    score = 0
    num_evidence = len(finding.evidence)
    score += min(num_evidence * 4, 12)

    for ev in finding.evidence:
        if "line" in ev.lower() or "loc" in ev.lower():
            score += 2
        if "file" in ev.lower() or ".sol" in ev.lower():
            score += 1

    return min(score, 15)


def _attack_path_score(finding: NormalizedFinding) -> int:
    """Score based on attack path completeness."""
    num_steps = len(finding.attack_path)
    if num_steps >= 3:
        return 10
    elif num_steps >= 2:
        return 7
    elif num_steps >= 1:
        return 4
    return 0


def _specificity_bonus(finding: NormalizedFinding) -> int:
    """Bonus for specificity — more files/functions referenced = more concrete."""
    score = 0
    score += min(len(finding.affected_files), 3) * 2
    score += min(len(finding.affected_functions), 3) * 2
    return min(score, 10)


def score_findings(findings: List[NormalizedFinding]) -> List[NormalizedFinding]:
    """Score each finding 0-100 and assign triage status based on score bands.

    Score components:
    - Direct fund loss potential (via impact scoring)
    - Asset freeze potential
    - Protocol insolvency / accounting break
    - Privilege escalation
    - Oracle manipulation
    - Reproducibility (attack path completeness)
    - Evidence quality
    - Attacker control (specificity)
    - Confidence
    - Needs PoC penalty

    Score bands:
    - 85-100: high_value_candidate
    - 65-84: candidate
    - 40-64: needs_poc
    - < 40: weak_reject
    """
    for finding in findings:
        if finding.triage_status == "duplicate":
            continue
        if finding.triage_status == "weak_reject":
            finding.score = 0
            continue

        score = 0

        # Base severity
        score += _severity_base_score(finding)

        # Confidence
        score += _confidence_bonus(finding)

        # Impact
        score += _impact_score(finding)

        # Evidence
        score += _evidence_score(finding)

        # Attack path
        score += _attack_path_score(finding)

        # Specificity
        score += _specificity_bonus(finding)

        # Needs PoC penalty: if needs_poc and low confidence, penalize
        if finding.needs_poc and finding.confidence.lower() in ("low", "medium"):
            score -= 10
        elif finding.needs_poc:
            score -= 5

        # Rejection penalty
        score -= len(finding.rejection_reasons) * 3

        finding.score = max(0, min(100, score))

        # Assign status band
        if finding.triage_status in ("weak_reject", "duplicate"):
            pass  # keep existing status
        elif finding.score >= 85:
            finding.triage_status = "high_value_candidate"
        elif finding.score >= 65:
            finding.triage_status = "candidate"
        elif finding.score >= 40:
            finding.triage_status = "needs_poc"
        else:
            finding.triage_status = "weak_reject"

    return findings
