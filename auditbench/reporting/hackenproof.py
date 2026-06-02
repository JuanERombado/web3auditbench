"""HackenProof report format — clear reproduction steps, impact, affected component, mitigation."""

from auditbench.reporting.models import ReportDraft


def render_report(report: ReportDraft) -> str:
    """Render a ReportDraft as a HackenProof-style bounty report."""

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
        "## Vulnerability Details",
        "",
        report.summary or report.root_cause or "_Details not yet provided._",
        "",
        "## Affected Component",
        "",
    ]

    if report.affected_files:
        for fpath in report.affected_files:
            lines.append(f"- `{fpath}`")
    else:
        lines.append("- _No specific component identified._")
    lines.append("")

    if report.affected_functions:
        lines += [
            "### Affected Functions",
            "",
        ]
        for fn in report.affected_functions:
            lines.append(f"- `{fn}`")
        lines.append("")

    lines += [
        "## Steps to Reproduce",
        "",
    ]

    if report.attack_path:
        for step_num, step in enumerate(report.attack_path, 1):
            lines.append(f"{step_num}. {step}")
    else:
        lines.append("_Reproduction steps not yet documented._")
    lines.append("")

    lines += [
        "## Proof of Concept",
        "",
        poc,
        "",
        "## Impact",
        "",
        report.impact or "_Security/financial impact analysis needed._",
        "",
        "## Mitigation",
        "",
        report.recommended_fix or "_Mitigation recommendation to be provided._",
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
            "## Notes for Triage",
            "",
        ]
        for risk in report.rejection_risks:
            lines.append(f"- ⚠️ {risk}")
        lines.append("")

    return "\n".join(lines)
