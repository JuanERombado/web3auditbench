"""Normalize agent outputs into a common finding format."""

import json
from pathlib import Path


def normalize_findings(agent_output_dir: Path, findings_dir: Path) -> list[dict]:
    """Parse agent output files and normalize into finding format.

    Args:
        agent_output_dir: Directory containing per-agent output markdown.
        findings_dir: Directory to write normalized findings.

    Returns:
        List of normalized finding dicts.
    """
    findings_dir = Path(findings_dir)
    findings_dir.mkdir(parents=True, exist_ok=True)

    findings = []

    for md_file in sorted(Path(agent_output_dir).glob("*.md")):
        if md_file.name == "RUN_INSTRUCTIONS.md":
            continue
        try:
            text = md_file.read_text()
        except Exception:
            continue

        # Simple extraction — look for finding sections.
        # In practice, this would parse the agent's structured output.
        finding = {
            "source_file": str(md_file.name),
            "agent": md_file.stem,
            "raw_output": text[:2000],  # truncate
            "normalized": False,
        }
        findings.append(finding)

    # Write normalized findings
    for i, finding in enumerate(findings):
        out_path = findings_dir / f"finding-{i + 1:03d}.json"
        out_path.write_text(json.dumps(finding, indent=2) + "\n", encoding="utf-8")

    return findings
