"""Adapter for python — Python profiling — Phase 2"""

from pathlib import Path

from auditbench.adapters.base import BaseAdapter, AdapterProfile


class PythonAdapter(BaseAdapter):
    language = "python"
    framework = "" or None

    def can_handle(self, repo_path: Path) -> bool:
        raise NotImplementedError("Phase 2")

    def profile(self, repo_path: Path) -> AdapterProfile:
        raise NotImplementedError("Phase 2")
