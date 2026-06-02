"""Models for the Phase 6 Pre-Submit Reality Gate."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

DECISION_STATUSES = [
    "SUBMIT_READY",
    "NEEDS_MORE_PROOF",
    "DO_NOT_SUBMIT",
    "DUPLICATE_RISK_FATAL",
    "LIVE_STATE_DISPROVES",
    "SYNTHETIC_POC_ONLY",
    "OUT_OF_SCOPE",
    "NO_REAL_ATTACKER_PATH",
    "NO_MEASURABLE_IMPACT",
]

FATAL_BLOCKERS = {
    "OUT_OF_SCOPE",
    "DUPLICATE_RISK_FATAL",
    "LIVE_STATE_DISPROVES",
    "SYNTHETIC_POC_ONLY",
    "NO_REAL_ATTACKER_PATH",
    "NO_MEASURABLE_IMPACT",
}


@dataclass
class PresubmitFindingInput:
    target: str
    finding_id: str
    platform: str
    title: str = ""
    severity: str = ""
    affected_files: list[str] = field(default_factory=list)
    affected_functions: list[str] = field(default_factory=list)
    affected_addresses: list[str] = field(default_factory=list)
    report_path: str = ""
    validation_result_path: str = ""
    poc_path: str = ""
    claimed_impact: str = ""
    claimed_attacker: str = ""
    claimed_production_path: str = ""
    rpc_url_optional: str = ""
    scope_path: str = ""
    scope_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "PresubmitFindingInput":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    @classmethod
    def from_target(cls, target_dir: Path, finding_id: str, platform: str, rpc_url: str = "") -> "PresubmitFindingInput":
        finding = _load_finding(target_dir, finding_id)
        report_path = _find_first([
            target_dir / "07_reports" / "submission_packages" / f"{platform}_{finding_id}" / "report.md",
            target_dir / "07_reports" / "draft_reports" / f"{platform}_{finding_id}.md",
        ])
        validation_path = target_dir / "06_validation" / "results" / "validation_results.json"
        poc_path = _find_poc(target_dir, finding_id)
        scope_path = target_dir / "00_scope" / "SCOPE_LOCK.md"
        scope_manifest_path = target_dir / "00_scope" / "scope_manifest.json"
        scope_hash = ""
        if scope_manifest_path.exists():
            try:
                scope_hash = json.loads(scope_manifest_path.read_text(encoding="utf-8")).get("scope_hash", "")
            except Exception:
                scope_hash = ""
        attack_path = finding.get("attack_path", "")
        if isinstance(attack_path, list):
            attack_path = "\n".join(str(x) for x in attack_path)
        return cls(
            target=target_dir.name,
            finding_id=finding_id,
            platform=platform,
            title=finding.get("title", ""),
            severity=finding.get("severity", ""),
            affected_files=list(finding.get("affected_files") or finding.get("affected_assets") or []),
            affected_functions=list(finding.get("affected_functions") or []),
            affected_addresses=list(finding.get("affected_addresses") or []),
            report_path=str(report_path) if report_path else "",
            validation_result_path=str(validation_path) if validation_path.exists() else "",
            poc_path=str(poc_path) if poc_path else "",
            claimed_impact=finding.get("impact", "") or finding.get("claimed_impact", ""),
            claimed_attacker=finding.get("claimed_attacker", "") or attack_path,
            claimed_production_path=finding.get("claimed_production_path", "") or attack_path,
            rpc_url_optional=rpc_url or "",
            scope_path=str(scope_path) if scope_path.exists() else "",
            scope_hash=scope_hash,
        )


@dataclass
class GateResult:
    gate_name: str
    status: str  # pass | fail | warning | unknown
    reasons: list[str] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    next_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "GateResult":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


@dataclass
class PresubmitDecision:
    finding_id: str
    final_status: str
    submit_ready: bool
    fatal_blockers: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    evidence_paths: list[str] = field(default_factory=list)
    required_next_actions: list[str] = field(default_factory=list)
    decision_summary: str = ""
    scope_hash: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _load_finding(target_dir: Path, finding_id: str) -> dict[str, Any]:
    for src in [target_dir / "05_findings" / "triaged_findings.json", target_dir / "05_findings" / "top_findings.json", target_dir / "05_findings" / "raw_findings.json"]:
        if not src.exists():
            continue
        data = json.loads(src.read_text())
        for f in data.get("findings", []):
            if f.get("finding_id") == finding_id:
                return f
    return {"finding_id": finding_id}


def _find_first(paths: list[Path]) -> Path | None:
    for p in paths:
        if p.exists():
            return p
    return None


def _find_poc(target_dir: Path, finding_id: str) -> Path | None:
    val_path = target_dir / "06_validation" / "results" / "validation_results.json"
    task_id = ""
    if val_path.exists():
        data = json.loads(val_path.read_text())
        for r in data.get("results", []) or data.get("tasks", []):
            if r.get("finding_id") == finding_id:
                task_id = r.get("task_id", "")
                break
    candidates = []
    if task_id:
        candidates.extend((target_dir / "06_validation" / "poc_tasks" / task_id).glob("*"))
    candidates.extend((target_dir / "06_validation" / "poc_tasks").glob("**/*"))
    for p in candidates:
        if p.is_file() and p.suffix in {".sol", ".js", ".ts", ".py"}:
            return p
    return None
