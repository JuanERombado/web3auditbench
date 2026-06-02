"""Tests for orchestration / plan command."""

import json
import tempfile
from pathlib import Path

from auditbench.orchestration.solidity_orchestrator import plan


def test_plan_small_repo_legacy():
    """Small repo under 35k tokens → legacy mode."""
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp) / "runs" / "test-small"
        target_dir.mkdir(parents=True)

        # target.json
        (target_dir / "target.json").write_text(json.dumps({
            "name": "test-small",
            "slug": "test-small",
            "repo": "/tmp/fake",
            "platform": "direct",
        }))

        # profile
        (target_dir / "01_profile").mkdir()
        (target_dir / "01_profile" / "repo_profile.json").write_text(json.dumps({
            "language": "solidity",
            "estimated_tokens": 5000,
            "total_source_files": 5,
            "probable_attack_surfaces": ["deposit_withdraw"],
        }))

        result = plan(target_dir)

        assert result["mode"] == "legacy_full_repo"
        assert "small repo" in result["reason"].lower()
        assert result["estimated_tokens"] == 5000
        assert result["shard_count"] == 0
        # Verify written to disk
        assert (target_dir / "orchestration_plan.json").exists()


def test_plan_large_repo_shard():
    """Large repo > 35k tokens → shard mode."""
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp) / "runs" / "test-large"
        target_dir.mkdir(parents=True)

        (target_dir / "target.json").write_text(json.dumps({
            "name": "test-large",
            "slug": "test-large",
            "repo": "/tmp/fake",
            "platform": "direct",
        }))

        (target_dir / "01_profile").mkdir()
        (target_dir / "01_profile" / "repo_profile.json").write_text(json.dumps({
            "language": "solidity",
            "estimated_tokens": 50000,
            "total_source_files": 80,
            "probable_attack_surfaces": ["oracle", "deposit", "liquidation", "governance"],
        }))

        result = plan(target_dir)

        assert result["mode"] == "shard_mode"
        assert "hard budget" in result["reason"].lower()
        assert result["estimated_tokens"] == 50000


def test_plan_many_files_shard():
    """> 20 files forces shard mode even under token budget."""
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp) / "runs" / "test-manyfiles"
        target_dir.mkdir(parents=True)

        (target_dir / "target.json").write_text(json.dumps({
            "name": "test-manyfiles",
            "slug": "test-manyfiles",
            "repo": "/tmp/fake",
            "platform": "direct",
        }))

        (target_dir / "01_profile").mkdir()
        (target_dir / "01_profile" / "repo_profile.json").write_text(json.dumps({
            "language": "solidity",
            "estimated_tokens": 15000,
            "total_source_files": 45,
            "probable_attack_surfaces": ["general_core"],
        }))

        result = plan(target_dir)

        assert result["mode"] == "shard_mode"
        assert "large repo" in result["reason"].lower()


def test_plan_force_mode():
    """--mode flag overrides auto-detection."""
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp) / "runs" / "test-force"
        target_dir.mkdir(parents=True)

        (target_dir / "target.json").write_text(json.dumps({
            "name": "test-force",
            "slug": "test-force",
            "repo": "/tmp/fake",
            "platform": "direct",
        }))

        (target_dir / "01_profile").mkdir()
        (target_dir / "01_profile" / "repo_profile.json").write_text(json.dumps({
            "language": "solidity",
            "estimated_tokens": 5000,
            "total_source_files": 5,
            "probable_attack_surfaces": ["deposit_withdraw"],
        }))

        result = plan(target_dir, force_mode="shard")
        assert result["mode"] == "shard_mode"
        assert "forced" in result["reason"].lower()


def test_plan_with_shards_populates_paths():
    """When shards exist, the plan includes them."""
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp) / "runs" / "test-withshards"
        target_dir.mkdir(parents=True)

        (target_dir / "target.json").write_text(json.dumps({
            "name": "test-withshards",
            "slug": "test-withshards",
            "repo": "/tmp/fake",
            "platform": "direct",
        }))

        (target_dir / "01_profile").mkdir()
        (target_dir / "01_profile" / "repo_profile.json").write_text(json.dumps({
            "language": "solidity",
            "estimated_tokens": 50000,
            "total_source_files": 60,
            "probable_attack_surfaces": ["oracle_pricing", "deposit_withdraw", "access_control", "liquidation"],
        }))

        # Create mock shards
        shard_dir = target_dir / "02_shards" / "shard-001-oracle_pricing"
        shard_dir.mkdir(parents=True)
        (shard_dir / "manifest.json").write_text(json.dumps({
            "shard_id": "shard-001-oracle_pricing",
            "shard_type": "oracle_pricing",
            "title": "Oracle Pricing",
            "risk_score": 9,
            "estimated_tokens": 5000,
            "primary_files": ["Oracle.sol"],
        }))

        result = plan(target_dir)

        assert result["mode"] == "shard_mode"
        assert result["shard_count"] == 1
        assert len(result["selected_shards"]) == 1
        assert result["selected_shards"][0]["shard_id"] == "shard-001-oracle_pricing"
        # Agent paths should be populated (even if bundles don't exist yet)
        assert len(result["agent_bundle_paths"]) > 0
        assert result["agent_bundle_paths"][0]["status"] == "pending"


def test_plan_missing_profile_raises():
    """Error if profile hasn't been run yet."""
    with tempfile.TemporaryDirectory() as tmp:
        target_dir = Path(tmp) / "runs" / "test-noprofile"
        target_dir.mkdir(parents=True)

        (target_dir / "target.json").write_text(json.dumps({
            "name": "test-noprofile",
            "slug": "test-noprofile",
            "repo": "/tmp/fake",
            "platform": "direct",
        }))

        try:
            plan(target_dir)
            assert False, "Should have raised"
        except FileNotFoundError:
            pass  # expected
