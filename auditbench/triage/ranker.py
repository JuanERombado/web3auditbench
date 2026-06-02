"""Rank findings by score, confidence, impact, and exploit clarity."""

from typing import List

from auditbench.triage.models import NormalizedFinding


def rank_findings(findings: List[NormalizedFinding]) -> List[NormalizedFinding]:
    """Rank findings and return sorted list.

    Ranking priority:
    1. Higher score
    2. Higher confidence
    3. Clear exploit path (has attack_path)
    4. Financial impact
    5. Fewer rejection reasons
    6. Non-duplicate status

    Weak rejects and duplicates are pushed to the bottom.
    """
    def sort_key(finding: NormalizedFinding) -> tuple:
        # Negative score = high score first
        score = -finding.score

        # Confidence tiebreaker
        conf_rank = {"high": 0, "medium": 1, "low": 2}
        conf = conf_rank.get(finding.confidence.lower(), 3)

        # Has attack path
        has_path = 0 if finding.attack_path else 1

        # Has financial impact
        impact_lower = (finding.impact or "").lower()
        has_financial = 0 if any(w in impact_lower for w in
            ["drain", "theft", "steal", "loss", "funds", "insolvency"]
        ) else 1

        # Number of rejection reasons
        num_rejections = len(finding.rejection_reasons or [])

        # Status penalty
        status_rank = {
            "high_value_candidate": 0,
            "candidate": 1,
            "needs_poc": 2,
            "duplicate": 3,
            "out_of_scope_risk": 3,
            "weak_reject": 4,
        }
        status = status_rank.get(finding.triage_status, 5)

        return (status, score, conf, has_path, has_financial, num_rejections)

    return sorted(findings, key=sort_key)
