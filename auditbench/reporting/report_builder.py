"""Build a draft report from a finding + validation result + target metadata.

CLI: python -m auditbench build-report --target <name> --finding <finding_id> --platform <platform>
"""

import json
from pathlib import Path
from dataclasses import asdict

from auditbench.reporting.models import ReportDraft, READINESS_STATUSES
from auditbench.reporting.rejection_checklist import readiness_decision
from auditbench.triage.models import NormalizedFinding
from auditbench.validation.models import ValidationResult, ValidationTask
from auditbench.dashboard.scope import load_scope_manifest

# Per-platform renderers
RENDERERS = {
    "immunefi": "auditbench.reporting.immunefi",
    "cantina": "auditbench.reporting.cantina",
    "hackenproof": "auditbench.reporting.hackenproof",
    "generic": "auditbench.reporting.generic",
}


def build_report(
    target_dir: Path,
    finding_id: str,
    platform: str,
) -> dict:
    """Build a single draft report for a finding on a given platform.

    Args:
        target_dir: Path to runs/<target_slug>/ directory.
        finding_id: The finding ID (e.g. "F-001").
        platform: One of immunefi, cantina, hackenproof, generic.

    Returns:
        Dict with report metadata and output paths.
    """
    # 1. Load finding
    finding = _load_finding(target_dir, finding_id)
    if not finding:
        raise ValueError(f"Finding '{finding_id}' not found in triaged/tested outputs.")

    # 2. Load validation result if available
    validation_result = _load_validation_result(target_dir, finding_id)

    # 3. Load target metadata
    target_meta = _load_target_metadata(target_dir)

    # 4. Build ReportDraft
    report = _assemble_report_draft(
        finding=finding,
        validation_result=validation_result,
        target_dir=target_dir,
        target_meta=target_meta,
        platform=platform,
    )

    # 5. Determine readiness
    report.readiness_status = readiness_decision(report, validation_result)

    # 6. Render via the platform formatter
    report_md = _render_report(report, platform)

    # 7. Write draft report
    reports_dir = target_dir / "07_reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    draft_dir = reports_dir / "draft_reports"
    draft_dir.mkdir(parents=True, exist_ok=True)
    draft_path = draft_dir / f"{platform}_{finding_id}.md"
    draft_path.write_text(report_md + "\n", encoding="utf-8")

    # 8. Write report metadata JSON
    meta_path = draft_dir / f"{platform}_{finding_id}.json"
    meta_path.write_text(json.dumps(report.to_dict(), indent=2) + "\n", encoding="utf-8")

    return {
        "report_id": report.report_id,
        "finding_id": finding_id,
        "platform": platform,
        "title": report.title,
        "readiness_status": report.readiness_status,
        "draft_path": str(draft_path),
        "meta_path": str(meta_path),
    }


def _assemble_report_draft(
    finding: NormalizedFinding,
    validation_result: ValidationResult | None,
    target_dir: Path,
    target_meta: dict,
    platform: str,
) -> ReportDraft:
    """Populate a ReportDraft from a finding and surrounding evidence."""

    report_id = f"RPT-{finding.finding_id.lstrip('F-')}"

    # Build proof_of_concept from validation evidence
    poc_text = ""
    if validation_result:
        if validation_result.evidence_summary:
            poc_text = validation_result.evidence_summary
        elif validation_result.stdout_path:
            poc_path = target_dir / "06_validation" / "results" / validation_result.stdout_path
            if poc_path.exists():
                poc_text = poc_path.read_text()[:3000]

    # Build recommended_fix
    fix_text = ""
    if hasattr(finding, "root_cause") and finding.root_cause:
        fix_text = f"**Root cause:** {finding.root_cause}\n\n"
    fix_text += "_Fix should be tailored by the development team based on the root cause above._"

    # Gather evidence files
    evidence = list(finding.evidence) if hasattr(finding, "evidence") else []
    if validation_result and validation_result.evidence_summary:
        evidence.append(validation_result.evidence_summary)

    # Normalize attack_path (can be str or list from finding)
    attack_path_raw = getattr(finding, "attack_path", [])
    if isinstance(attack_path_raw, str):
        attack_path = [attack_path_raw] if attack_path_raw.strip() else []
    elif isinstance(attack_path_raw, list):
        attack_path = attack_path_raw
    else:
        attack_path = []

    # Normalize confidence (can be float or str)
    confidence = getattr(finding, "confidence", "Medium")
    if isinstance(confidence, float):
        if confidence >= 0.85:
            confidence = "High"
        elif confidence >= 0.60:
            confidence = "Medium"
        else:
            confidence = "Low"

    report = ReportDraft(
        report_id=report_id,
        finding_id=finding.finding_id,
        platform=platform,
        title=finding.title,
        severity=finding.severity,
        confidence=confidence,
        validation_status=validation_result.status if validation_result else "inconclusive",
        target=target_meta.get("name", target_dir.name),
        affected_assets=list(finding.affected_files) if finding.affected_files else [],
        affected_files=list(finding.affected_files) if finding.affected_files else [],
        affected_functions=list(finding.affected_functions) if finding.affected_functions else [],
        summary=finding.root_cause or finding.title,
        root_cause=finding.root_cause or "",
        attack_path=attack_path,
        proof_of_concept=poc_text,
        impact=getattr(finding, "impact", ""),
        recommended_fix=fix_text,
        evidence_files=evidence,
        rejection_risks=list(finding.rejection_reasons) if hasattr(finding, "rejection_reasons") else [],
        scope_hash=(load_scope_manifest(target_dir) or {}).get("scope_hash", ""),
    )

    return report


def _load_finding(target_dir: Path, finding_id: str) -> NormalizedFinding | None:
    """Load a finding from triaged findings, trying each possible source file."""
    sources = [
        target_dir / "05_findings" / "triaged_findings.json",
        target_dir / "05_findings" / "top_findings.json",
    ]
    for src in sources:
        if not src.exists():
            continue
        data = json.loads(src.read_text())
        findings = data.get("findings", [])
        for fdict in findings:
            if fdict.get("finding_id") == finding_id:
                return NormalizedFinding.from_dict(fdict)
    return None


def _load_validation_result(target_dir: Path, finding_id: str) -> ValidationResult | None:
    """Load the validation result for a finding if available."""
    results_path = target_dir / "06_validation" / "results" / "validation_results.json"
    if not results_path.exists():
        return None

    data = json.loads(results_path.read_text())
    # Results may be keyed as "results" or "tasks"
    task_list = data.get("results", []) or data.get("tasks", [])
    for rdict in task_list:
        if rdict.get("finding_id") == finding_id:
            return ValidationResult.from_dict(rdict)

    return None


def _load_target_metadata(target_dir: Path) -> dict:
    """Load target.json and profile.json and merge relevant fields."""
    meta = {}
    target_path = target_dir / "target.json"
    if target_path.exists():
        meta.update(json.loads(target_path.read_text()))

    profile_path = target_dir / "01_profile" / "repo_profile.json"
    if profile_path.exists():
        profile = json.loads(profile_path.read_text())
        meta.setdefault("language", profile.get("language", ""))
        meta.setdefault("build_system", profile.get("build_system", ""))

    return meta


def _render_report(report: ReportDraft, platform: str) -> str:
    """Dispatch to the correct platform renderer."""
    if platform == "immunefi":
        from auditbench.reporting.immunefi import render_report as fn
    elif platform == "cantina":
        from auditbench.reporting.cantina import render_report as fn
    elif platform == "hackenproof":
        from auditbench.reporting.hackenproof import render_report as fn
    else:
        from auditbench.reporting.generic import render_report as fn
    return fn(report)
