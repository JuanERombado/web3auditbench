"""Normalized finding model for the triage pipeline."""

from dataclasses import dataclass, field, asdict
from typing import Optional


TRIAGE_STATUSES = [
    "candidate",
    "needs_poc",
    "weak_reject",
    "duplicate",
    "out_of_scope_risk",
    "high_value_candidate",
]

REJECTION_REASONS = [
    "out_of_scope",
    "known_issue_risk",
    "duplicate_risk",
    "no_poc",
    "speculative",
    "best_practice_only",
    "admin_action_only",
    "no_direct_security_impact",
    "missing_affected_code",
    "missing_attack_path",
    "missing_attacker_control",
    "informational_only",
]


@dataclass
class NormalizedFinding:
    finding_id: str
    title: str = ""
    severity: str = ""  # Critical, High, Medium, Low, Informational
    confidence: str = ""  # High, Medium, Low
    shard_id: str = ""
    shard_type: str = ""
    agent: str = ""
    affected_files: list[str] = field(default_factory=list)
    affected_functions: list[str] = field(default_factory=list)
    root_cause: str = ""
    attack_path: list[str] = field(default_factory=list)
    impact: str = ""
    evidence: list[str] = field(default_factory=list)
    needs_poc: bool = False
    false_positive_risks: list[str] = field(default_factory=list)
    duplicate_group_id: str = ""
    rejection_reasons: list[str] = field(default_factory=list)
    score: int = 0
    triage_status: str = "candidate"
    notes: str = ""
    raw_output: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "NormalizedFinding":
        # Map common alias fields that appear in findings JSON
        mapped = dict(d)
        if "triage_labels" in mapped and "rejection_reasons" not in mapped:
            mapped["rejection_reasons"] = mapped.pop("triage_labels")
        # Also support singular rejection_risk as a list
        if "rejection_risk" in mapped and isinstance(mapped["rejection_risk"], str):
            risk_val = mapped.pop("rejection_risk")
            if risk_val == "high" and "rejection_reasons" not in mapped:
                pass  # handled by triage_labels above
        return cls(**{k: v for k, v in mapped.items() if k in cls.__dataclass_fields__})
