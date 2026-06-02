"""Build per-agent, per-shard audit bundles using existing references."""

import json
from pathlib import Path

from auditbench.agents.agent_registry import AGENT_REGISTRY, BUNDLE_REFERENCES, SHARD_AGENT_MAP
from auditbench.dashboard.scope import load_scope_manifest, require_scope_lock, scope_lock_path


STRICT_HEADER_TEMPLATE = """\
# AuditBench Shard Agent Bundle

**Target:** {target_name}
**Shard:** {shard_title} ({shard_type})
**Agent:** {agent_name}
**Bundle Purpose:** Analyze the `{shard_type}` attack surface using the `{agent_name}` mental model.
**Context Budget:** {estimated_tokens} estimated tokens (shard source only)
**Source Scope:** Only files listed in the shard manifest — do NOT load full repository source.
**Output Path:** runs/{target_slug}/04_agent_outputs/{shard_id}/{agent_name}.md

---

## Mandatory Instructions

- **Analyze ONLY this shard** and its listed dependencies. Do not look at files outside the shard.
- **Do not invent files, functions, or contract names.** Only reference code present in `source_excerpt.md`.
- **If evidence is insufficient** to confirm a vulnerability, state that clearly. Do not fabricate.
- **Every finding MUST include:** affected file, affected function, full attack path, impact, and confidence level.
- **Do not submit speculative findings.** Prefer one strong validated lead over many weak leads.
- **Respect the context budget.** This bundle is scoped to keep you within safe token limits.

---

"""

STRICT_HEADER_TEMPLATE = """\
# AuditBench Agent Bundle

**Target:** {target_name}
**Platform:** {platform}
**Shard:** {shard_title} ({shard_type})
**Agent:** {agent_name}
**Scope Lock:** {scope_lock}
**Scope Hash:** {scope_hash}
**Allowed Files:** {allowed_files}
**Out-of-Scope Rules:** {out_of_scope_rules}
**Bundle Path:** {bundle_path}
**Expected Output Path:** {expected_output_path}
**Bundle Purpose:** Analyze the `{shard_type}` attack surface using the `{agent_name}` mental model.
**Context Budget:** {estimated_tokens} estimated tokens (shard source only)
**Source Scope:** Only files listed in the shard manifest - do NOT load full repository source.
**Output Path:** {expected_output_path}

Before starting this agent, run:

```bash
python -m auditbench agent-start --target {target_slug} --shard {shard_id} --agent {agent_name}
```

After writing output, run:

```bash
python -m auditbench agent-finish --target {target_slug} --shard {shard_id} --agent {agent_name} --output <path-to-output.md>
```

---

## Mandatory Instructions

- **Analyze ONLY this shard** and its listed dependencies. Do not look at files outside the shard.
- **Do not invent files, functions, or contract names.** Only reference code present in `source_excerpt.md`.
- **If evidence is insufficient** to confirm a vulnerability, state that clearly. Do not fabricate.
- **Every finding MUST include:** affected file, affected function, full attack path, impact, and confidence level.
- **Do not submit speculative findings.** Prefer one strong validated lead over many weak leads.
- **Respect the context budget.** This bundle is scoped to keep you within safe token limits.

---

"""

OUTPUT_SCHEMA_TEMPLATE = """\

## Required Output

After analysis, produce findings in this exact JSON format. Place the JSON inside a fenced code block.

```json
{{
  "agent": "{agent_name}",
  "shard_id": "{shard_id}",
  "findings": [
    {{
      "title": "Concise one-line summary of the issue",
      "severity": "Critical|High|Medium|Low|Informational",
      "confidence": "High|Medium|Low",
      "affected_files": ["path/to/file.sol"],
      "affected_functions": ["functionName"],
      "root_cause": "What makes this vulnerable at the architectural level",
      "attack_path": [
        "Step 1: ...",
        "Step 2: ...",
        "Step 3: ..."
      ],
      "impact": "What the attacker gains — be specific (e.g. drain all deposits, mint unlimited tokens)",
      "evidence": [
        "Line X in File.sol shows ...",
        "The missing check at ... enables ..."
      ],
      "needs_poc": true,
      "false_positive_risks": ["Why this might NOT be exploitable"]
    }}
  ],
  "notes": "Any additional context, limitations, or follow-up needed"
}}
```

If no findings were discovered, return an empty `findings` array and explain in `notes` why nothing was found.
"""


def build_bundles(
    target_dir: Path,
    shard_id: str,
    repo_root: Path | None = None,
    allow_unlocked_scope: bool = False,
) -> list[dict]:
    """Build agent bundles for a specific shard.

    Args:
        target_dir: runs/<target>/ directory.
        shard_id: Shard ID (e.g. 'shard-001-oracle_pricing').
        repo_root: Root of the solidity-auditor-jrv3 repo (for reference files). Defaults to cwd.

    Returns:
        List of bundle metadata dicts.
    """
    target_dir = Path(target_dir)
    repo_root = repo_root or Path.cwd()
    scope_manifest = load_scope_manifest(target_dir)
    if not allow_unlocked_scope:
        scope_manifest = require_scope_lock(target_dir)
    scope_manifest = scope_manifest or {}

    # Load target
    target = json.loads((target_dir / "target.json").read_text(encoding="utf-8"))

    # Load shard manifest
    shard_dir = target_dir / "02_shards" / shard_id
    manifest_path = shard_dir / "manifest.json"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Shard manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    scope_hash = scope_manifest.get("scope_hash", "")
    if scope_hash:
        manifest["scope_hash"] = scope_hash
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

    source_excerpt = (shard_dir / "source_excerpt.md").read_text(encoding="utf-8")

    # Determine agents
    shard_type = manifest["shard_type"]
    agent_names = SHARD_AGENT_MAP.get(shard_type, ["first_principles", "invariant", "execution_trace"])
    agent_names = manifest.get("recommended_agents", agent_names)

    bundles_dir = target_dir / "03_agent_bundles" / shard_id
    bundles_dir.mkdir(parents=True, exist_ok=True)

    bundles = []

    for i, agent_name in enumerate(agent_names, 1):
        agent_ref = AGENT_REGISTRY.get(agent_name)
        if not agent_ref:
            continue

        parts = []
        bundle_path = bundles_dir / f"agent-{i:02d}-{agent_name}-bundle.md"
        expected_output_path = target_dir / "04_agent_outputs" / shard_id / f"{agent_name}.md"

        # === STRICT HEADER ===
        header = STRICT_HEADER_TEMPLATE.format(
            target_name=target["name"],
            platform=target.get("platform", ""),
            target_slug=target["slug"],
            shard_title=manifest["title"],
            shard_type=shard_type,
            shard_id=shard_id,
            agent_name=agent_name,
            estimated_tokens=manifest.get("estimated_tokens", "unknown"),
            scope_lock=str(scope_lock_path(target_dir)),
            scope_hash=scope_hash,
            allowed_files=", ".join(manifest.get("primary_files", [])[:20]) or "none",
            out_of_scope_rules="; ".join(scope_manifest.get("out_of_scope", [])[:10]) or "none recorded",
            bundle_path=str(bundle_path),
            expected_output_path=str(expected_output_path),
        )
        parts.append(header)

        # === SHARD MANIFEST SUMMARY ===
        parts.append("## Shard Manifest Summary\n")
        parts.append(f"- **Shard ID:** {manifest['shard_id']}")
        parts.append(f"- **Type:** {manifest['shard_type']}")
        parts.append(f"- **Title:** {manifest['title']}")
        parts.append(f"- **Risk Score:** {manifest['risk_score']}")
        parts.append(f"- **Estimated Tokens:** {manifest['estimated_tokens']}")
        if scope_hash:
            parts.append(f"- **Scope Hash:** {scope_hash}")
        parts.append(f"- **Primary Files ({len(manifest['primary_files'])}):**")
        for fp in manifest["primary_files"][:30]:
            parts.append(f"  - {fp}")
        if len(manifest["primary_files"]) > 30:
            parts.append(f"  - ... and {len(manifest['primary_files']) - 30} more")
        if manifest.get("related_files"):
            parts.append(f"- **Related Files ({len(manifest['related_files'])}):**")
            for fp in manifest["related_files"][:20]:
                parts.append(f"  - {fp}")
        if manifest.get("keywords"):
            parts.append(f"- **Keywords:** {', '.join(manifest['keywords'][:10])}")
        parts.append("\n---\n")

        # === SOURCE EXCERPT ===
        parts.append("## Shard Source\n")
        parts.append(source_excerpt)
        parts.append("\n---\n")

        # === SHARED REFERENCES ===
        _append_ref(parts, repo_root, "references/senior-auditor-sop.md", "Senior Auditor SOP")
        _append_ref(parts, repo_root, agent_ref, f"Agent Reference: {agent_name}")
        _append_ref(parts, repo_root, "references/hacking-agents/shared-rules.md", "Shared Rules")
        _append_ref(parts, repo_root, "references/anti-hallucination.md", "Anti-Hallucination")
        _append_ref(parts, repo_root, "references/judging.md", "Judging Criteria")
        _append_ref(parts, repo_root, "references/report-formatting.md", "Report Formatting")

        # === OUTPUT SCHEMA ===
        output_schema = OUTPUT_SCHEMA_TEMPLATE.format(
            agent_name=agent_name,
            shard_id=shard_id,
        )
        parts.append(output_schema)

        bundle_content = "\n".join(parts)

        bundle_path.write_text(bundle_content, encoding="utf-8")

        bundles.append({
            "agent": agent_name,
            "bundle_path": str(bundle_path),
            "output_path": str(expected_output_path),
            "scope_hash": scope_hash,
            "ref_file": agent_ref,
        })

    # Write RUN_INSTRUCTIONS.md
    run_instr = _format_run_instructions(target, manifest, agent_names, shard_id)
    (bundles_dir / "RUN_INSTRUCTIONS.md").write_text(run_instr, encoding="utf-8")

    return bundles


def _append_ref(parts: list[str], repo_root: Path, rel_path: str, title: str):
    """Append a reference file to the bundle parts if it exists."""
    full = repo_root / rel_path
    if full.exists():
        parts.append(f"\n## {title}\n")
        try:
            parts.append(full.read_text(encoding="utf-8", errors="replace"))
        except Exception:
            parts.append(f"_(Could not read {rel_path})_")
    else:
        parts.append(f"\n## {title}\n")
        parts.append(f"_(Reference file not found: {rel_path})_")


def _format_run_instructions(target, manifest, agent_names, shard_id) -> str:
    """Format RUN_INSTRUCTIONS.md for this shard."""
    lines = [
        f"# Run Instructions: {target['name']} / {shard_id}",
        "",
        "## Overview",
        "",
        f"This shard covers the **{manifest['title']}** attack surface.",
        f"Risk score: {manifest['risk_score']} | Estimated tokens: {manifest['estimated_tokens']}",
        "",
        "## Recommended Agents",
        "",
    ]
    for agent in agent_names:
        lines.append(f"- {agent} ({AGENT_REGISTRY.get(agent, 'unknown')})")
    lines += [
        "",
        "## How to Run",
        "",
        "1. Read the agent bundle files under this directory.",
        "2. For each agent, run the 12-agent mental model scoped to only the files in this shard:",
        "   - Load `source_excerpt.md` as the target source.",
        "   - Load the agent-specific reference file.",
        "   - Load shared rules (`senior-auditor-sop.md`, `shared-rules.md`, `anti-hallucination.md`, `judging.md`, `report-formatting.md`).",
        "3. Each agent produces findings for THIS shard only.",
        "4. Save agent outputs to `runs/<target>/04_agent_outputs/<shard_id>/`.",
        "5. Use `python -m auditbench mark-output --target <target> --shard <shard_id> --agent <agent> --output <path>` to record results.",
        "",
        "## Important",
        "",
        "- Do NOT load the full repository source — use only `source_excerpt.md` from this shard.",
        "- If context compaction occurs, reload from disk — all state is persisted.",
        f"- The full repo profile is at `runs/{target['slug']}/01_profile/repo_profile.json`.",
        "",
        "## Primary Files",
        "",
    ]
    for fp in manifest["primary_files"][:30]:
        lines.append(f"- {fp}")
    if len(manifest["primary_files"]) > 30:
        lines.append(f"- ... and {len(manifest['primary_files']) - 30} more")

    return "\n".join(lines)
