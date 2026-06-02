"""False-positive gate: reject or penalize weak/speculative findings."""

import re
from typing import List

from auditbench.triage.models import NormalizedFinding, REJECTION_REASONS


SPECULATIVE_PATTERNS = [
    r"maybe", r"could", r"might", r"seems?",
    r"appears?", r"possible", r"potentially",
    r"presumably", r"probably", r"likely",
    r"can be.*exploit",
]


def _count_speculative_words(text: str) -> int:
    """Count speculative language markers in text."""
    count = 0
    for pat in SPECULATIVE_PATTERNS:
        count += len(re.findall(pat, text.lower()))
    return count


def _is_admin_only(finding: NormalizedFinding) -> bool:
    """Check if finding requires admin without unprivileged amplifier."""
    combined = " ".join([
        finding.title, finding.root_cause, finding.impact, finding.notes
    ]).lower()

    admin_indicators = any(w in combined for w in [
        "admin", "owner", "governance", "onlyowner", "onlyadmin",
        "privileged", "restricted", "authorized"
    ])

    if not admin_indicators:
        return False

    amplifier_indicators = any(w in combined for w in [
        "race", "frontrun", "front-run", "sandwich",
        "retroactive", "sweep", "asymmetric",
        "access gap", "permissionless", "anyone can",
        "oracle", "grief", "replay", "signature replay",
        "flash loan", "flashloan", "manipulation",
        "slippage", "rounding"
    ])

    return admin_indicators and not amplifier_indicators


def gate_false_positives(findings: List[NormalizedFinding]) -> List[NormalizedFinding]:
    """Apply false-positive rejection rules. Weak findings are marked weak_reject, not deleted.

    Rejection rules:
    1. Vague/missing affected files
    2. Missing affected functions
    3. Missing attack path
    4. Missing impact
    5. Only best-practice advice
    6. Admin-only with no unprivileged amplifier
    7. No attacker-controlled input (weak signal check)
    8. No evidence
    9. Heavy speculative language without proof
    """
    for finding in findings:
        if finding.triage_status == "duplicate":
            continue

        reasons = []

        # 1. Missing affected files
        if not finding.affected_files:
            reasons.append("missing_affected_code")

        # 2. Missing affected functions
        if not finding.affected_functions:
            reasons.append("missing_affected_code")

        # 3. Missing attack path
        if not finding.attack_path:
            reasons.append("missing_attack_path")

        # 4. Missing impact
        if not finding.impact or len(finding.impact.strip()) < 10:
            reasons.append("no_direct_security_impact")

        # 5. Best-practice only
        bp_indicators = ["best practice", "recommend", "should consider",
                         "gas optimization", "code quality", "naming convention",
                         "style guide", "cleaner", "more readable"]
        combined_text = " ".join([finding.title, finding.root_cause, finding.notes]).lower()
        if any(bp in combined_text for bp in bp_indicators):
            reasons.append("best_practice_only")

        # 6. Admin only
        if _is_admin_only(finding):
            reasons.append("admin_action_only")

        # 7. No evidence
        if not finding.evidence:
            reasons.append("informational_only")

        # 8. Speculative language
        spec_count = _count_speculative_words(
            " ".join([finding.title, finding.root_cause, finding.impact,
                       " ".join(finding.attack_path), finding.notes])
        )
        if spec_count >= 3 and finding.confidence.lower() != "high":
            reasons.append("speculative")
        if finding.confidence.lower() == "low" and not finding.attack_path:
            reasons.append("speculative")

        # 9. Missing attacker control (heuristic)
        if finding.attack_path and all(
            "anyone" not in step.lower() and "attacker" not in step.lower()
            and "malicious" not in step.lower() and "user" not in step.lower()
            and "re-enter" not in step.lower() and "exploit" not in step.lower()
            and "drain" not in step.lower() and "steal" not in step.lower()
            and "sweep" not in step.lower() and "re-enter" not in step.lower()
            for step in finding.attack_path
        ):
            reasons.append("missing_attacker_control")

        finding.rejection_reasons = reasons

        # Apply verdict
        fatal_combos = [
            ({"missing_affected_code", "missing_attack_path"}),
            ({"admin_action_only", "missing_attack_path"}),
            ({"admin_action_only"}),  # admin-only always rejected
            ({"speculative", "informational_only"}),
            ({"speculative", "missing_attack_path"}),
        ]
        reason_set = set(reasons)

        if any(combo.issubset(reason_set) for combo in fatal_combos):
            finding.triage_status = "weak_reject"
        elif "best_practice_only" in reason_set and len(reasons) >= 2:
            finding.triage_status = "weak_reject"
        elif len(reasons) >= 4:
            finding.triage_status = "weak_reject"

    return findings
