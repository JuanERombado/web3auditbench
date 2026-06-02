"""Tests for shard builder."""

import json
import tempfile
import unittest
from pathlib import Path

from auditbench.profiling.solidity_profiler import profile_solidity
from auditbench.sharding.shard_builder import build_shards


class TestShardBuilder(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_sol(self, path: str, content: str):
        fp = self.repo / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content)

    def test_creates_at_least_one_shard(self):
        self._write_sol("src/Vault.sol", """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract Vault {
    mapping(address => uint256) public deposits;
    address public owner;
    modifier onlyOwner() { require(msg.sender == owner); _; }
    function deposit() external payable {
        deposits[msg.sender] += msg.value;
    }
    function withdraw(uint256 amount) external {
        require(deposits[msg.sender] >= amount);
        deposits[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }
}
""")
        profile = profile_solidity(self.repo)

        out_dir = self.repo / "runs" / "demo"
        out_dir.mkdir(parents=True)
        for sub in ["00_scope", "01_profile", "02_shards"]:
            (out_dir / sub).mkdir(parents=True, exist_ok=True)

        # Write target.json (needed by build_shards for status update)
        import json, time
        (out_dir / "target.json").write_text(json.dumps({
            "name": "demo",
            "slug": "demo",
            "repo": str(self.repo),
            "platform": "direct",
            "created_at": "2025-01-01T00:00:00Z",
            "status": "profiled",
        }))

        shards = build_shards(self.repo, profile, out_dir)
        self.assertGreaterEqual(len(shards), 1)

        shard = shards[0]
        for key in ("shard_id", "shard_type", "primary_files", "recommended_agents", "estimated_tokens"):
            self.assertIn(key, shard)

        shard_dir = out_dir / "02_shards" / shard["shard_id"]
        self.assertTrue(shard_dir.exists())
        self.assertTrue((shard_dir / "manifest.json").exists())
        self.assertTrue((shard_dir / "shard.md").exists())
        self.assertTrue((shard_dir / "source_excerpt.md").exists())

        manifest = json.loads((shard_dir / "manifest.json").read_text())
        self.assertEqual(manifest["shard_id"], shard["shard_id"])

    def test_empty_repo_no_shards(self):
        profile = profile_solidity(self.repo)
        out_dir = self.repo / "runs" / "empty"
        out_dir.mkdir(parents=True)
        (out_dir / "target.json").write_text(json.dumps({
            "name": "empty", "slug": "empty", "repo": str(self.repo),
            "platform": "direct", "created_at": "2025-01-01T00:00:00Z", "status": "profiled",
        }))
        shards = build_shards(self.repo, profile, out_dir)
        self.assertEqual(len(shards), 0)


if __name__ == "__main__":
    unittest.main()
