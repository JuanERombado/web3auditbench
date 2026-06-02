"""Validation package — PoC planning, local test running, validation gating.

Phase 4 of the AuditBench pipeline: takes top findings from Phase 3 triage
and validates them with local tests before any bounty report is written.
"""

from auditbench.validation.models import ValidationTask, ValidationResult

__all__ = ["ValidationTask", "ValidationResult"]
