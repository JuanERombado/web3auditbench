"""Adapter for solidity — Full Solidity profiling via solidity_profiler.py"""

from pathlib import Path

from auditbench.adapters.base import BaseAdapter, AdapterProfile


class SolidityAdapter(BaseAdapter):
    language = "solidity"
    framework = "" or None

    def can_handle(self, repo_path: Path) -> bool:
        raise NotImplementedError("Phase 2")

    def profile(self, repo_path: Path) -> AdapterProfile:
        raise NotImplementedError("Phase 2")
