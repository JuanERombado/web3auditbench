"""Rank shards by risk for priority ordering."""

RISK_WEIGHTS = {
    "bridge_cross_chain": 10,
    "oracle_pricing": 9,
    "liquidation": 9,
    "upgradeability_storage": 9,
    "deposit_withdraw": 8,
    "governance_admin": 8,
    "signatures_permits": 7,
    "access_control": 7,
    "token_accounting": 7,
    "rewards_fees": 6,
    "external_calls": 6,
    "general_core": 5,
}


def rank_shards(shards: list[dict]) -> list[dict]:
    """Assign risk scores to shards and sort by priority."""
    for shard in shards:
        risk_score = RISK_WEIGHTS.get(shard["shard_type"], 5)
        # Bonus for more primary files
        risk_score += min(len(shard.get("primary_files", [])) // 3, 3)
        shard["risk_score"] = risk_score
        shard["reason"] = (
            f"Attack surface '{shard['shard_type']}' with "
            f"{len(shard.get('primary_files', []))} primary files"
        )
    return sorted(shards, key=lambda s: s["risk_score"], reverse=True)
