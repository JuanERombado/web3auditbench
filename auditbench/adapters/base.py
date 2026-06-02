"""Base adapter interface for language/framework profilers."""

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AdapterProfile:
    language: str
    framework: str | None = None
    total_files: int = 0
    total_chars: int = 0
    estimated_tokens: int = 0
    files: list[str] = field(default_factory=list)
    keywords: dict[str, list[str]] = field(default_factory=dict)
    metadata: dict = field(default_factory=dict)


class BaseAdapter:
    """Base class for language-specific repositories profiling."""

    language: str = "unknown"
    framework: str | None = None

    def can_handle(self, repo_path: Path) -> bool:
        """Return True if this adapter can profile the given repo."""
        raise NotImplementedError

    def profile(self, repo_path: Path) -> AdapterProfile:
        """Profile the repo and return an AdapterProfile."""
        raise NotImplementedError
