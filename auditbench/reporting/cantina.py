"""Cantina report format — concise technical finding with root cause and remediation."""

from auditbench.reporting.models import ReportDraft


def render_report(report: ReportDraft) -> str:
    """Render a ReportDraft as a Cantina-style bounty report."""

    poc = report.proof_of_concept or "_PoC not yet available._"

    lines = [
        f"# {report.title}",
        "",
        f"**Severity:** {report.severity}  |  "
        f"**Confidence:** {report.confidence}  |  "
        f"**Readiness:** {report.readiness_status}",
        "",
        "---",
        "",
        "## Finding",
        "",
        report.summary or report.root_cause or "_No summary._",
        "",
        "## Root Cause",
        "",
        report.root_cause or "_Root cause analysis needed._",
        "",
    ]

    if report.affected_files:
        lines += [
            "## Affected Code",
            "",
        ]
        for fpath in report.affected_files:
            lines.append(f"- `{fpath}`")
        lines.append("")

    if report.affected_functions:
        for fn in report.affected_functions:
            lines.append(f"  - `{fn}`")
        lines.append("")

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
        report.impact or "_Impact description needed._",
        "",
        "## Recommended Fix",
        "",
        report.recommended_fix or "_Remediation guidance to be provided._",
        "",
    ]

    if report.evidence_files:
        lines += [
            "## Evidence",
            "",
        ]
        for ev in report.evidence_files:
            lines.append(f"- {ev}")
        lines.append("")

    if report.rejection_risks:
        lines += [
            "## Rejection Risks",
            "",
        ]
        for risk in report.rejection_risks:
            lines.append(f"- ⚠️ {risk}")
        lines.append("")

    return "\n".join(lines)
