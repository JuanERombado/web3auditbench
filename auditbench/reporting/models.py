"""Reporting models — ReportDraft, readiness statuses, platform identifiers."""

from dataclasses import dataclass, field, asdict
from typing import Optional

READINESS_STATUSES = [
    "ready_for_manual_review",
    "needs_poc",
    "needs_more_evidence",
    "weak_do_not_submit",
    "rejected_by_gate",
]

PLATFORMS = ["immunefi", "cantina", "hackenproof", "generic"]


@dataclass
class ReportDraft:
    """A single draft bounty report built from a validated finding."""

    report_id: str
    finding_id: str
    platform: str  # immunefi | cantina | hackenproof | generic
    title: str = ""
    severity: str = ""  # Critical, High, Medium, Low, Informational
    confidence: str = ""  # High, Medium, Low
    validation_status: str = ""  # validated | rejected | inconclusive | needs_manual_poc
    target: str = ""
    affected_assets: list[str] = field(default_factory=list)
    affected_files: list[str] = field(default_factory=list)
    affected_functions: list[str] = field(default_factory=list)
    summary: str = ""
    root_cause: str = ""
    attack_path: list[str] = field(default_factory=list)
    proof_of_concept: str = ""
    impact: str = ""
    recommended_fix: str = ""
    evidence_files: list[str] = field(default_factory=list)
    rejection_risks: list[str] = field(default_factory=list)
    readiness_status: str = "needs_more_evidence"  # one of READINESS_STATUSES
    scope_hash: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ReportDraft":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
