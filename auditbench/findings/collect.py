"""Collect agent outputs into normalized findings JSON — robust, tolerant, never-crash."""

import json
import re
from pathlib import Path
from typing import List, Optional


def _extract_json_blocks(text: str) -> List[dict]:
    """Extract all JSON blocks from agent output text. Tolerates multiple blocks,
    missing closing braces, and markdown fenced code blocks."""
    results = []

    # Try fenced code blocks (```json ... ```)
    fence_pattern = re.compile(r"[`]{3}(?:json)?\s*\n(.*?)\n\s*[`]{3}", re.DOTALL)
    for match in fence_pattern.finditer(text):
        try:
            data = json.loads(match.group(1))
            results.append(data)
        except json.JSONDecodeError:
            # Try to fix common issues
            try:
                cleaned = match.group(1).strip()
                # Remove trailing commas
                cleaned = re.sub(r",\s*}", "}", cleaned)
                cleaned = re.sub(r",\s*]", "]", cleaned)
                data = json.loads(cleaned)
                results.append(data)
            except json.JSONDecodeError:
                pass

    # If no fenced blocks found, try raw JSON
    if not results:
        # Find {...} blocks
        brace_pattern = re.compile(r"\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}", re.DOTALL)
        for match in brace_pattern.finditer(text):
            try:
                data = json.loads(match.group())
                if "findings" in data or "agent" in data or "title" in data:
                    results.append(data)
            except json.JSONDecodeError:
                pass

    return results


def _infer_shard_agent_from_path(file_path: Path, target_dir: Path) -> tuple:
    """Infer shard_id and agent from the file path relative to target_dir."""
    try:
        rel = file_path.resolve().relative_to(target_dir.resolve())
    except ValueError:
        return ("", "")

    parts = rel.parts
    shard_id = ""
    agent = ""

    # Look for 04_agent_outputs/<shard_id>/<agent>.md
    if "04_agent_outputs" in parts:
        idx = parts.index("04_agent_outputs")
        if idx + 1 < len(parts):
            shard_id = parts[idx + 1]
        if idx + 2 < len(parts):
            agent = Path(parts[idx + 2]).stem

    return (shard_id, agent)


def collect_findings(target_dir: Path) -> dict:
    """Collect and normalize findings from agent output files.

    Args:
        target_dir: runs/<target>/ directory.

    Returns:
        Dict with raw_findings list and metadata.
    """
    target_dir = Path(target_dir)
    outputs_dir = target_dir / "04_agent_outputs"
    findings_dir = target_dir / "05_findings"
    findings_dir.mkdir(parents=True, exist_ok=True)

    raw_findings = []
    file_count = 0
    error_count = 0
    errors = []

    # Scan all output files
    if outputs_dir.exists():
        for md_file in sorted(outputs_dir.rglob("*.md")):
            if md_file.name == "RUN_INSTRUCTIONS.md":
                continue
            try:
                text = md_file.read_text(encoding="utf-8", errors="replace")
            except Exception as e:
                error_count += 1
                errors.append({"file": str(md_file), "error": str(e)})
                continue

            file_count += 1
            shard_id, agent = _infer_shard_agent_from_path(md_file, target_dir)

            # Extract JSON blocks
            json_blocks = _extract_json_blocks(text)

            if json_blocks:
                for block in json_blocks:
                    # Top-level findings array, wrapped object, or single finding object.
                    # Some agent outputs legitimately emit `[]`; do not call .get() on lists.
                    if isinstance(block, list):
                        findings_list = block
                    elif isinstance(block, dict):
                        findings_list = block.get("findings", [block])
                    else:
                        findings_list = []

                    if isinstance(findings_list, list):
                        for item in findings_list:
                            if not isinstance(item, dict):
                                continue
                            finding = {
                                "title": item.get("title", ""),
                                "severity": item.get("severity", ""),
                                "confidence": item.get("confidence", ""),
                                "shard_id": shard_id or item.get("shard_id", ""),
                                "shard_type": "",
                                "agent": agent or item.get("agent", md_file.stem),
                                "affected_files": item.get("affected_files", []),
                                "affected_functions": item.get("affected_functions", []),
                                "root_cause": item.get("root_cause", ""),
                                "attack_path": item.get("attack_path", []),
                                "impact": item.get("impact", ""),
                                "evidence": item.get("evidence", []),
                                "needs_poc": item.get("needs_poc", False),
                                "false_positive_risks": item.get("false_positive_risks", []),
                                "notes": item.get("notes", ""),
                                "source_file": str(md_file.name),
                            }
                            raw_findings.append(finding)
            else:
                # No JSON found — preserve raw truncated text
                raw_findings.append({
                    "title": "Raw output from {0}".format(md_file.name),
                    "severity": "",
                    "confidence": "",
                    "shard_id": shard_id,
                    "agent": agent or md_file.stem,
                    "affected_files": [],
                    "affected_functions": [],
                    "root_cause": "",
                    "attack_path": [],
                    "impact": "",
                    "evidence": [],
                    "needs_poc": False,
                    "false_positive_risks": [],
                    "notes": "JSON parsing failed — raw output preserved.",
                    "source_file": str(md_file.name),
                    "raw_output": text[:3000],
                })

    # Assign finding IDs
    for i, finding in enumerate(raw_findings):
        finding["finding_id"] = "F-{0:04d}".format(i + 1)

    # Write raw findings
    raw_path = findings_dir / "raw_findings.json"
    raw_data = {
        "total_files_scanned": file_count,
        "total_findings": len(raw_findings),
        "parse_errors": error_count,
        "parse_error_details": errors,
        "findings": raw_findings,
    }
    raw_path.write_text(json.dumps(raw_data, indent=2), encoding="utf-8")

    return raw_data
