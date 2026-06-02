"""Build security shards from repo profile data."""

import json
import re
from pathlib import Path

from auditbench.config import DEFAULT_SHARD_BUDGET, estimate_tokens
from auditbench.dashboard.scope import load_scope_manifest
from auditbench.sharding.context_budget import is_within_budget, hard_limit_check
from auditbench.sharding.shard_ranker import rank_shards


SHARD_TYPES = [
    "oracle_pricing",
    "deposit_withdraw",
    "liquidation",
    "governance_admin",
    "upgradeability_storage",
    "bridge_cross_chain",
    "token_accounting",
    "rewards_fees",
    "access_control",
    "external_calls",
    "signatures_permits",
    "general_core",
]

# Keywords that associate with each shard type.
SHARD_KEYWORDS = {
    "oracle_pricing": ["oracle", "price", "feed", "aggregator", "chainlink", "sequencer"],
    "deposit_withdraw": ["deposit", "withdraw", "redeem", "supply", "repay", "vault"],
    "liquidation": ["liquidate", "liquidation", "debt", "collateral", "health_factor", "liquidity"],
    "governance_admin": ["governance", "governor", "proposal", "vote", "veto", "timelock",
                         "owner", "ownership", "onlyowner", "admin", "guardian", "pauser"],
    "upgradeability_storage": ["upgrade", "proxy", "implementation", "transparent", "uups",
                               "beacon", "delegatecall", "storage", "slot", "initialize"],
    "bridge_cross_chain": ["bridge", "cross_chain", "crosschain", "wormhole", "layerzero",
                           "axelar", "ccip", "message", "relay"],
    "token_accounting": ["mint", "burn", "transfer", "balance", "supply", "erc20",
                         "erc721", "erc1155", "nft"],
    "rewards_fees": ["reward", "fee", "incentive", "yield", "apy", "apr", "staking",
                     "claim", "distribute"],
    "access_control": ["role", "access", "permission", "auth", "guard", "allow", "restrict",
                       "modifier", "require"],
    "external_calls": ["call", "delegatecall", "staticcall", "extcall", "transfer", "send",
                       "interact", "external", "interface"],
    "signatures_permits": ["permit", "signature", "eip712", "eip2612", "nonce", "sign",
                           "verify", "recover", "ecdsa", "typed data"],
    "general_core": [],  # catches everything else
}


def build_shards(repo_path: Path, profile: dict, target_dir: Path, budget: int | None = None) -> list[dict]:
    """Build security shards from the repo profile.

    Args:
        repo_path: Path to the repository.
        profile: repo_profile.json content (dict).
        target_dir: runs/<target>/ directory.
        budget: Max token budget per shard (default from config).

    Returns:
        List of shard manifest dicts.
    """
    repo_path = Path(repo_path)
    target_dir = Path(target_dir)
    budget = budget or DEFAULT_SHARD_BUDGET
    scope_manifest = load_scope_manifest(target_dir) or {}
    scope_hash = scope_manifest.get("scope_hash", "")

    shards_dir = target_dir / "02_shards"
    shards_dir.mkdir(parents=True, exist_ok=True)

    contract_files = profile.get("contract_files", [])
    keyword_hits = profile.get("keyword_hits", {})

    # Map files by keyword category.
    cat_files: dict[str, set[str]] = {}
    for cat, files in keyword_hits.items():
        cat_files[cat] = set(files)

    all_files_set = set(contract_files)
    assigned_files: set[str] = set()
    shards = []

    for idx, shard_type in enumerate(SHARD_TYPES):
        kws = SHARD_KEYWORDS.get(shard_type, [])
        primary_files: set[str] = set()

        if shard_type == "general_core":
            primary_files = all_files_set - assigned_files
        else:
            for kw in kws:
                for fp in contract_files:
                    if kw in fp.lower():
                        primary_files.add(fp)
            # Also pull from keyword hits
            for cat in keyword_hits:
                if cat in shard_type or any(kw in cat for kw in kws):
                    for hit_cat, files in keyword_hits.items():
                        if hit_cat == cat:
                            primary_files.update(files)

        if not primary_files:
            continue

        primary_files = sorted(primary_files - assigned_files)
        if not primary_files:
            continue

        # Build source excerpt
        source_lines = []
        total_chars = 0
        omitted = []
        included_files = []

        for fp_str in primary_files:
            fp = repo_path / fp_str
            if not fp.exists():
                continue
            try:
                text = fp.read_text(errors="replace")
            except Exception:
                continue

            if total_chars + len(text) > budget * 4:
                omitted.append(fp_str)
                continue

            source_lines.append(f"## {fp_str}\n\n```solidity\n{text}\n```\n")
            total_chars += len(text)
            included_files.append(fp_str)
            assigned_files.add(fp_str)

        if not included_files:
            continue

        source_excerpt = "\n".join(source_lines)
        shard_id = f"shard-{idx + 1:03d}-{shard_type}"

        # Related files — imports that are in-scope.
        related = _find_related(repo_path, included_files, contract_files, assigned_files)

        manifest = {
            "shard_id": shard_id,
            "shard_type": shard_type,
            "title": shard_type.replace("_", " ").title(),
            "risk_score": 0,
            "reason": "",
            "primary_files": included_files,
            "related_files": related,
            "keywords": kws,
            "recommended_agents": _agents_for_shard(shard_type),
            "estimated_tokens": estimate_tokens(source_excerpt),
            "omitted_files": omitted,
            "status": "created",
            "scope_hash": scope_hash,
        }

        # Write shard
        shard_dir = shards_dir / shard_id
        shard_dir.mkdir(parents=True, exist_ok=True)
        (shard_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
        (shard_dir / "source_excerpt.md").write_text(source_excerpt, encoding="utf-8")

        # Write shard.md summary
        shard_md = _format_shard_md(manifest)
        (shard_dir / "shard.md").write_text(shard_md, encoding="utf-8")

        shards.append(manifest)

    # Rank shards
    shards = rank_shards(shards)

    # Update shard IDs after ranking
    for i, shard in enumerate(shards):
        old_id = shard["shard_id"]
        new_id = f"shard-{i + 1:03d}-{shard['shard_type']}"
        if old_id != new_id:
            shard_dir = shards_dir / old_id
            new_dir = shards_dir / new_id
            shard_dir.rename(new_dir)
            shard["shard_id"] = new_id
            (new_dir / "manifest.json").write_text(json.dumps(shard, indent=2) + "\n", encoding="utf-8")

    # Update target status
    target_json_path = target_dir / "target.json"
    target = json.loads(target_json_path.read_text(encoding="utf-8"))
    target["status"] = "sharded"
    target_json_path.write_text(json.dumps(target, indent=2) + "\n", encoding="utf-8")

    return shards


def _find_related(repo_path, primary_files, all_files, assigned):
    """Find related in-scope files referenced by imports."""
    related = []
    import_re = re.compile(r'import\s+(?:\{[^}]+\}\s+from\s+)?["\']([^"\']+)["\']')
    for fp_str in primary_files:
        fp = repo_path / fp_str
        if not fp.exists():
            continue
        try:
            text = fp.read_text(errors="replace")
        except Exception:
            continue
        for m in import_re.finditer(text):
            imp = m.group(1)
            # Resolve relative imports
            resolved = (fp.parent / imp).resolve()
            try:
                rel = resolved.relative_to(repo_path)
                rel_str = str(rel)
                if rel_str in all_files and rel_str not in primary_files and rel_str not in assigned:
                    related.append(rel_str)
            except ValueError:
                pass
    return sorted(set(related))


def _agents_for_shard(shard_type: str) -> list[str]:
    """Return recommended agents for a shard type."""
    mapping = {
        "oracle_pricing": ["math_precision", "economic_security", "invariant", "numerical_gap", "boundary", "trust_gap"],
        "deposit_withdraw": ["math_precision", "invariant", "economic_security", "execution_trace", "flow_gap", "numerical_gap"],
        "liquidation": ["math_precision", "economic_security", "invariant", "execution_trace", "boundary", "flow_gap"],
        "governance_admin": ["access_control", "trust_gap", "asymmetry", "execution_trace", "first_principles", "boundary"],
        "upgradeability_storage": ["access_control", "boundary", "trust_gap", "flow_gap", "first_principles", "invariant"],
        "bridge_cross_chain": ["boundary", "trust_gap", "execution_trace", "economic_security", "asymmetry", "flow_gap"],
        "token_accounting": ["math_precision", "invariant", "economic_security", "numerical_gap", "execution_trace", "flow_gap"],
        "rewards_fees": ["math_precision", "numerical_gap", "invariant", "economic_security", "flow_gap"],
        "access_control": ["access_control", "trust_gap", "asymmetry", "boundary", "execution_trace"],
        "external_calls": ["boundary", "periphery", "execution_trace", "flow_gap", "trust_gap"],
        "signatures_permits": ["access_control", "trust_gap", "boundary", "asymmetry", "execution_trace"],
        "general_core": ["first_principles", "invariant", "execution_trace", "boundary", "flow_gap", "economic_security"],
    }
    return mapping.get(shard_type, ["first_principles", "invariant", "execution_trace"])


def _format_shard_md(manifest: dict) -> str:
    """Format a shard markdown summary."""
    lines = [
        f"# Shard: {manifest['title']}",
        "",
        f"**Shard ID:** {manifest['shard_id']}",
        f"**Type:** {manifest['shard_type']}",
        f"**Risk Score:** {manifest['risk_score']}",
        f"**Estimated Tokens:** {manifest['estimated_tokens']}",
        "",
        "## Primary Files",
        "",
    ]
    for fp in manifest["primary_files"]:
        lines.append(f"- {fp}")
    lines.append("")
    lines.append("## Recommended Agents")
    lines.append("")
    for agent in manifest["recommended_agents"]:
        lines.append(f"- {agent}")
    if manifest.get("omitted_files"):
        lines.append("")
        lines.append("## Omitted (Over Budget)")
        lines.append("")
        for fp in manifest["omitted_files"]:
            lines.append(f"- {fp}")
    return "\n".join(lines)
