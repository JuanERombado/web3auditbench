"""Global constants for auditbench."""
from pathlib import Path

DEFAULT_RUNS_DIR = Path.cwd() / "runs"
DEFAULT_SHARD_BUDGET = 20_000
HARD_SHARD_BUDGET = 35_000
TOKEN_ESTIMATE_CHARS_PER_TOKEN = 4

RUN_SUBDIRS = [
    "00_scope",
    "01_profile",
    "02_shards",
    "03_agent_bundles",
    "04_agent_outputs",
    "05_findings",
    "06_validation",
    "07_reports",
    "08_presubmit",
    "08_lessons",
    "agent_runs",
    "dashboard",
]

SUPPORTED_PLATFORMS = ["immunefi", "cantina", "hackenproof", "direct"]

def estimate_tokens(text: str) -> int:
    return len(text) // TOKEN_ESTIMATE_CHARS_PER_TOKEN
