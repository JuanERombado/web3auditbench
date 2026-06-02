"""Platform rejection simulator — add rejection reasons per finding."""

from typing import List

from auditbench.triage.models import NormalizedFinding


def simulate_platform_rejection(findings: List[NormalizedFinding]) -> List[NormalizedFinding]:
    """For each finding, simulate bounty platform rejection risks.

    Adds rejection reasons to each finding WITHOUT modifying triage_status.
    The ranker uses these to further deprioritize risky findings.
    """
    for finding in findings:
        if finding.triage_status in ("duplicate", "weak_reject"):
            continue

        reasons = list(finding.rejection_reasons)  # preserve existing

        # 1. No PoC
        if finding.needs_poc:
            reasons.append("no_poc")

        # 2. Low confidence
        if finding.confidence.lower() == "low":
            reasons.append("speculative")

        # 3. Missing affected code
        if not finding.affected_files or not finding.affected_functions:
            if "missing_affected_code" not in reasons:
                reasons.append("missing_affected_code")

        # 4. Missing attack path
        if not finding.attack_path:
            if "missing_attack_path" not in reasons:
                reasons.append("missing_attack_path")

        # 5. Informational only
        if finding.severity.lower() in ("informational", "low") and len(finding.evidence) < 2:
            reasons.append("informational_only")

        # 6. Out of scope risk: if no attacker-controlled input path
        if "missing_attacker_control" in reasons:
            reasons.append("out_of_scope")

        # 7. Known issue / duplicate risk (already flagged as duplicate)
        if finding.triage_status == "duplicate":
            reasons.append("duplicate_risk")

        # 8. Admin-only
        if "admin_action_only" in reasons:
            reasons.append("no_direct_security_impact")

        # 9. Best practice only
        if "best_practice_only" in reasons:
            reasons.append("no_direct_security_impact")

        # Deduplicate reasons
        finding.rejection_reasons = list(dict.fromkeys(reasons))

    return findings
