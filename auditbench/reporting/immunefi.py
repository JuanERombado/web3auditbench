"""Immunefi report format — emphasizes direct security impact, reproducible PoC, and clear in-scope asset."""

from auditbench.reporting.models import ReportDraft


def render_report(report: ReportDraft) -> str:
    """Render a ReportDraft as an Immunefi-style bounty report."""

    severity_header = _severity_header(report)
    poc = report.proof_of_concept or "_PoC not yet available — validation "
    poc += f"status: **{report.validation_status}**_"

    lines = [
        f"# {report.title}",
        "",
        f"**Severity:** {severity_header}  ",
        f"**Confidence:** {report.confidence}  ",
        f"**Readiness:** {report.readiness_status}",
        "",
        "---",
        "",
        "## Target / Asset",
        "",
    ]

    for asset in report.affected_assets or report.affected_files:
        lines.append(f"- {asset}")
    lines.append("")

    lines += [
        "## Summary",
        "",
        report.summary or report.root_cause or "_No summary provided._",
        "",
        "## Root Cause",
        "",
        report.root_cause or "_Root cause not yet identified._",
        "",
        "## Affected Code",
        "",
    ]

    for fpath in report.affected_files:
        lines.append(f"- `{fpath}`")
    if report.affected_functions:
        lines.append("")
        lines.append("### Affected Functions")
        for fn in report.affected_functions:
            lines.append(f"- `{fn}`")
    lines.append("")

    lines += [
        "## Preconditions",
        "",
        "_Derived from the attack path — list specific conditions required for exploitation._",
        "",
    ]

    if report.attack_path:
        lines += [
            "## Attack Path",
            "",
        ]
        for step_num, step in enumerate(report.attack_path, 1):
            lines.append(f"{step_num}. {step}")
        lines.append("")

    lines += [
        "## Proof of Concept",
        "",
        poc,
        "",
        "## Impact",
        "",
        report.impact or "_Direct security/financial impact description needed._",
        "",
        "## Recommended Fix",
        "",
        report.recommended_fix or "_Fix recommendation to be provided._",
        "",
        "## Evidence",
        "",
    ]

    if report.evidence_files:
        for ev in report.evidence_files:
            lines.append(f"- {ev}")
    else:
        lines.append("- _No evidence files attached._")
    lines.append("")

    lines += [
        "## Scope Notes",
        "",
        f"- Platform: **{report.platform}**",
        f"- Target: **{report.target}**",
        "- Confirm in-scope status before submission.",
        "",
    ]

    if report.rejection_risks:
        lines += [
            "## Rejection Risks",
            "",
        ]
        for risk in report.rejection_risks:
            lines.append(f"- ⚠️ {risk}")
        lines.append("")

    lines += [
        "## Remaining Uncertainty",
        "",
        f"- Validation status: **{report.validation_status}**",
        f"- Readiness: **{report.readiness_status}**",
        "- Manual review required before any submission.",
        "",
    ]

    return "\n".join(lines)


def _severity_header(report: ReportDraft) -> str:
    """Format severity with Immunefi-style emphasis on impact."""
    sev = report.severity.title()
    if sev == "Critical":
        return f"🔴 **CRITICAL** — Direct loss of funds / permanent freezing"
    elif sev == "High":
        return f"🟠 **HIGH** — Loss of funds / protocol insolvency risk"
    elif sev == "Medium":
        return f"🟡 **MEDIUM** — Disruption / partial loss under specific conditions"
    elif sev == "Low":
        return f"🟢 **LOW** — Minor impact / edge case"
    else:
        return f"⚪ **{sev.upper()}**"
