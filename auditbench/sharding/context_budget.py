"""Context budget estimation and enforcement."""

from auditbench.config import (
    DEFAULT_SHARD_BUDGET,
    HARD_SHARD_BUDGET,
    TOKEN_ESTIMATE_CHARS_PER_TOKEN,
)


def estimate_tokens(text: str) -> int:
    """Rough token estimate: characters / 4."""
    return len(text) // TOKEN_ESTIMATE_CHARS_PER_TOKEN


def is_within_budget(text: str, budget: int | None = None) -> bool:
    """Check if text is within the shard budget."""
    budget = budget or DEFAULT_SHARD_BUDGET
    return estimate_tokens(text) <= budget


def hard_limit_check(text: str) -> bool:
    """Check if text exceeds the hard maximum."""
    return estimate_tokens(text) <= HARD_SHARD_BUDGET
