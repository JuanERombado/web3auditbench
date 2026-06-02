"""Submission package builder — local-only, never submits to bounty platforms."""

import json
import shutil
from pathlib import Path
from datetime import datetime

from auditbench.reporting.models import ReportDraft


def create_submission_package(
    target_dir: Path,
    report: ReportDraft,
    report_md_path: str,
    checklist_md_path: str,
) -> dict:
    """Create a local submission package folder.

    Args:
        target_dir: runs/<target>/ directory.
        report: The ReportDraft to package.
        report_md_path: Path to the draft report .md file.
        checklist_md_path: Path to the rejection checklist .md file.

    Returns:
        Dict with package_path and metadata_path.
    """
    package_dir = target_dir / "07_reports" / "submission_packages" / f"{report.platform}_{report.finding_id}"
    package_dir.mkdir(parents=True, exist_ok=True)

    # 1. Copy report.md
    shutil.copy2(report_md_path, package_dir / "report.md")

    # 2. Copy checklist.md
    shutil.copy2(checklist_md_path, package_dir / "checklist.md")

    # 3. Build evidence_index.md
    evidence_lines = [
        f"# Evidence Index — {report.finding_id}",
        "",
        f"**Title:** {report.title}",
        f"**Platform:** {report.platform}",
        f"**Severity:** {report.severity}",
        "",
        "## Evidence Files",
        "",
    ]
    if report.evidence_files:
        for ev in report.evidence_files:
            evidence_lines.append(f"- {ev}")
    else:
        evidence_lines.append("- _No evidence files collected._")

    evidence_lines += [
        "",
        "## Validation Status",
        "",
        f"**Status:** {report.validation_status}",
        "",
        "## Source Files",
        "",
    ]
    if report.affected_files:
        for af in report.affected_files:
            evidence_lines.append(f"- `{af}`")
    else:
        evidence_lines.append("- _No affected source files listed._")
    evidence_lines.append("")

    (package_dir / "evidence_index.md").write_text("\n".join(evidence_lines) + "\n", encoding="utf-8")

    # 4. Copy validation_summary.md if available
    val_summary = target_dir / "06_validation" / "validation_summary.md"
    if val_summary.exists():
        shutil.copy2(val_summary, package_dir / "validation_summary.md")

    # 5. Build metadata.json
    metadata = {
        "target": report.target,
        "platform": report.platform,
        "finding_id": report.finding_id,
        "report_id": report.report_id,
        "created_at": datetime.utcnow().isoformat() + "Z",
        "readiness_status": report.readiness_status,
        "evidence_files": report.evidence_files,
        "source_files": report.affected_files,
        "validation_status": report.validation_status,
        "severity": report.severity,
        "confidence": report.confidence,
        "scope_hash": getattr(report, "scope_hash", ""),
    }

    meta_path = package_dir / "metadata.json"
    meta_path.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    return {
        "package_path": str(package_dir),
        "metadata_path": str(meta_path),
        "contents": [
            str(f.relative_to(package_dir))
            for f in sorted(package_dir.rglob("*"))
            if f.is_file()
        ],
    }
