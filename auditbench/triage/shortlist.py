"""Write top findings as markdown and JSON."""

import json
from pathlib import Path
from typing import List

from auditbench.triage.models import NormalizedFinding


def write_shortlist(
    findings: List[NormalizedFinding],
    findings_dir: Path,
    top_n: int = 5,
) -> tuple[Path, Path]:
    """Write top N findings to markdown and JSON files.

    Args:
        findings: Ranked list of findings.
        findings_dir: runs/<target>/05_findings/ directory.
        top_n: Number of top findings to include.

    Returns:
        Tuple of (top_findings.json path, top_findings.md path).
    """
    findings_dir = Path(findings_dir)
    findings_dir.mkdir(parents=True, exist_ok=True)

    candidates = [f for f in findings if f.triage_status not in ("weak_reject", "duplicate")]
    top = candidates[:top_n]

    # JSON
    json_path = findings_dir / "top_findings.json"
    json_data = {
        "total_findings": len(findings),
        "total_candidates": len(candidates),
        "top_n": top_n,
        "findings": [f.to_dict() for f in top],
    }
    json_path.write_text(json.dumps(json_data, indent=2) + "\n", encoding="utf-8")

    # Markdown
    md_path = findings_dir / "top_findings.md"
    lines = [
        "# Top Findings",
        "",
        f"**Total findings:** {len(findings)} | **Candidates:** {len(candidates)} | **Top:** {top_n}",
        "",
    ]

    if not top:
        lines.append("No strong findings to report.")
        md_path.write_text("\n".join(lines) + "\n")
        return json_path, md_path

    for rank, finding in enumerate(top, 1):
        severity_emoji = {
            "critical": "🔴",
            "high": "🟠",
            "medium": "🟡",
            "low": "🟢",
            "informational": "⚪",
        }.get(finding.severity.lower(), "❓")

        lines += [
            f"---",
            f"",
            f"## {rank}. {severity_emoji} {finding.title}",
            f"",
            f"| Field | Value |",
            f"|-------|-------|",
            f"| **Score** | {finding.score}/100 |",
            f"| **Severity** | {finding.severity} |",
            f"| **Confidence** | {finding.confidence} |",
            f"| **Agent** | {finding.agent} |",
            f"| **Shard** | {finding.shard_id} ({finding.shard_type}) |",
            f"| **Status** | {finding.triage_status} |",
            f"",
            f"### Affected Code",
            f"",
        ]
        if finding.affected_files:
            for fp in finding.affected_files:
                lines.append(f"- `{fp}`")
        if finding.affected_functions:
            for fn in finding.affected_functions:
                lines.append(f"  - `{fn}()`")
        lines.append("")

        lines += [
            f"### Root Cause",
            f"",
            f"{finding.root_cause}",
            f"",
            f"### Attack Path",
            f"",
        ]
        for step in finding.attack_path:
            lines.append(f"- {step}")
        lines.append("")

        lines += [
            f"### Impact",
            f"",
            f"{finding.impact}",
            f"",
            f"### Evidence",
            f"",
        ]
        for ev in finding.evidence:
            lines.append(f"- {ev}")
        lines.append("")

        lines += [
            f"### Why It Survived Triage",
            f"",
            f"- Score: {finding.score}/100",
            f"- Confidence: {finding.confidence}",
            f"- Attack path: {len(finding.attack_path)} steps",
            f"- Evidence items: {len(finding.evidence)}",
        ]
        if not finding.rejection_reasons:
            lines.append("- No rejection reasons flagged")
        else:
            lines.append(f"- Rejection risks (overcome): {', '.join(finding.rejection_reasons)}")
        lines.append("")

        lines += [
            f"### What Proof is Still Needed",
            f"",
        ]
        if finding.needs_poc:
            lines.append("- **Full PoC required** — this finding needs a working exploit to confirm.")
        if not finding.attack_path:
            lines.append("- **Attack path** is incomplete — map out exact steps.")
        if not finding.evidence:
            lines.append("- **Evidence** is missing — trace to specific source lines.")
        if finding.false_positive_risks:
            lines.append("- **False positive risks to rule out:**")
            for fp_risk in finding.false_positive_risks:
                lines.append(f"  - {fp_risk}")
        if not finding.needs_poc and finding.attack_path and finding.evidence:
            lines.append("- None — finding appears well-supported. Verify with a code-level walkthrough.")
        lines.append("")

        lines += [
            f"### Recommended Next Step",
            f"",
        ]
        if finding.needs_poc:
            lines.append(f"1. Write a Foundry PoC targeting `{', '.join(finding.affected_files[:2])}`.")
            lines.append("2. Verify the exploit executes successfully.")
            lines.append("3. If confirmed, prepare for bounty submission.")
        else:
            lines.append(f"1. Verify the attack path against source code at `{', '.join(finding.affected_files[:2])}`.")
            lines.append("2. If validated, write a confirmatory test.")
            lines.append("3. Prepare report with full impact analysis.")
        lines.append("")

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return json_path, md_path
