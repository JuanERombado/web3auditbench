"""Orchestration layer — decides legacy vs shard mode for Solidity targets."""

import json
from pathlib import Path
from datetime import datetime, timezone

from auditbench.config import HARD_SHARD_BUDGET, estimate_tokens
from auditbench.agents.agent_registry import SHARD_AGENT_MAP


LARGE_FILE_THRESHOLD = 20        # more than this many .sol files → prefer shard mode
HIGH_RISK_THRESHOLD = 3          # more than this many attack surfaces → prefer shard mode


def plan(target_dir: Path, force_mode: str | None = None) -> dict:
    """Decide whether to use legacy full-repo or shard mode.

    Args:
        target_dir: runs/<target>/ directory.
        force_mode: 'shard' or 'legacy' to override the decision.

    Returns:
        Orchestration plan dict, also written to disk.
    """
    target_dir = Path(target_dir)

    # Load target
    target_path = target_dir / "target.json"
    if not target_path.exists():
        raise FileNotFoundError(f"target.json not found: {target_path}")
    target = json.loads(target_path.read_text())

    # Load profile
    profile_path = target_dir / "01_profile" / "repo_profile.json"
    if not profile_path.exists():
        raise FileNotFoundError(f"repo_profile.json not found. Run 'profile' first: {profile_path}")
    profile = json.loads(profile_path.read_text())

    language = profile.get("language", "unknown")
    est_tokens = profile.get("estimated_tokens", 0)
    file_count = profile.get("total_source_files", 0)
    attack_surfaces = profile.get("probable_attack_surfaces", [])
    high_risk_count = len(attack_surfaces)

    # Decision rules
    reasons = []

    if est_tokens > HARD_SHARD_BUDGET:
        reasons.append(f"estimated tokens ({est_tokens}) > hard budget ({HARD_SHARD_BUDGET})")
        decision = "shard_mode"
    elif file_count > LARGE_FILE_THRESHOLD:
        reasons.append(f"large repo: {file_count} source files > {LARGE_FILE_THRESHOLD}")
        decision = "shard_mode"
    elif high_risk_count > HIGH_RISK_THRESHOLD:
        reasons.append(f"multiple attack surfaces: {high_risk_count} > {HIGH_RISK_THRESHOLD}")
        decision = "shard_mode"
    else:
        reasons.append(f"small repo: {est_tokens} tokens, {file_count} files")
        decision = "legacy_full_repo"

    # Override
    if force_mode:
        decision = "shard_mode" if force_mode == "shard" else "legacy_full_repo"
        reasons.append(f"forced to {decision} via --mode")

    # Load shards if they exist
    selected_shards = []
    skipped_shards = []
    shard_count = 0
    agent_bundle_paths = []

    if decision == "shard_mode":
        shards_dir = target_dir / "02_shards"
        if shards_dir.exists():
            for shard_dir in sorted(shards_dir.iterdir()):
                if not shard_dir.is_dir():
                    continue
                manifest_path = shard_dir / "manifest.json"
                if not manifest_path.exists():
                    continue
                manifest = json.loads(manifest_path.read_text())
                shard_count += 1
                selected_shards.append({
                    "shard_id": manifest["shard_id"],
                    "shard_type": manifest["shard_type"],
                    "risk_score": manifest["risk_score"],
                    "estimated_tokens": manifest["estimated_tokens"],
                })

        # Build agent bundle paths (predictive — actual bundles may not exist yet)
        for shard_info in selected_shards:
            shard_type = shard_info["shard_type"]
            agents = SHARD_AGENT_MAP.get(shard_type, [])
            bundle_dir = target_dir / "03_agent_bundles" / shard_info["shard_id"]
            for i, agent in enumerate(agents, 1):
                bundle_path = bundle_dir / f"agent-{i:02d}-{agent}-bundle.md"
                exists = "exists" if bundle_path.exists() else "pending"
                agent_bundle_paths.append({
                    "shard_id": shard_info["shard_id"],
                    "agent": agent,
                    "path": str(bundle_path),
                    "status": exists,
                })

    plan_data = {
        "target": target.get("name", target_dir.name),
        "slug": target.get("slug", ""),
        "mode": decision,
        "reason": "; ".join(reasons),
        "estimated_tokens": est_tokens,
        "file_count": file_count,
        "language": language,
        "shard_count": shard_count,
        "selected_shards": selected_shards,
        "skipped_shards": skipped_shards,
        "agent_bundle_paths": agent_bundle_paths,
        "next_steps": _build_next_steps(decision, shard_count),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }

    # Write to disk
    plan_path = target_dir / "orchestration_plan.json"
    plan_path.write_text(json.dumps(plan_data, indent=2), encoding="utf-8")

    return plan_data


def _build_next_steps(mode: str, shard_count: int) -> list[str]:
    if mode == "legacy_full_repo":
        return [
            "Repo is small enough for legacy full-repo mode.",
            "Run the existing 12-agent Solidity auditor normally.",
            "All source will be included in a single source.md.",
        ]
    if shard_count == 0:
        return [
            "Shard mode selected but no shards exist yet.",
            "Run: python -m auditbench shard --target <name>",
            "Then: python -m auditbench build-bundles --target <name> --all",
        ]
    return [
        f"Shard mode selected — {shard_count} shard(s) ready.",
        "Run: python -m auditbench build-bundles --target <name> --all",
        "Then load each agent bundle from 03_agent_bundles/<shard_id>/ and run the 12-agent model.",
        "Save outputs to 04_agent_outputs/<shard_id>/<agent_name>.md",
    ]
