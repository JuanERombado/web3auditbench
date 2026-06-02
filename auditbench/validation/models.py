"""Validation models — tasks, results, statuses."""

from dataclasses import dataclass, field, asdict
from typing import Optional

VALIDATION_TYPES = [
    "foundry_test",
    "hardhat_test",
    "manual_poc_needed",
    "static_reasoning_only",
]

VALIDATION_STATUSES = [
    "pending",
    "skipped",
    "needs_manual_poc",
    "validated",
    "rejected",
    "inconclusive",
]

TASK_STATUSES = [
    "pending",
    "running",
    "completed",
    "failed",
    "skipped",
]


@dataclass
class ValidationTask:
    """A single PoC validation task generated from a top finding."""

    task_id: str
    finding_id: str
    title: str = ""
    target_framework: str = ""  # "foundry", "hardhat", "generic"
    affected_files: list[str] = field(default_factory=list)
    affected_functions: list[str] = field(default_factory=list)
    validation_type: str = "manual_poc_needed"
    status: str = "pending"
    test_file_path: str = ""  # relative to target_dir
    command: str = ""
    expected_result: str = ""
    actual_result: str = ""
    evidence_path: str = ""
    notes: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ValidationTask":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class ValidationResult:
    """Result of running a single validation task."""

    finding_id: str
    status: str = "inconclusive"  # validated | rejected | inconclusive | needs_manual_poc
    confidence_after_validation: str = "Unchanged"
    command_run: str = ""
    exit_code: int = -1
    stdout_path: str = ""
    stderr_path: str = ""
    evidence_summary: str = ""
    next_step: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ValidationResult":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})
