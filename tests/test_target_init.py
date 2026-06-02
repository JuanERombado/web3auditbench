"""Tests for target initialization."""

import json
import tempfile
import unittest
from pathlib import Path

from auditbench.intake.target_init import init_target


class TestTargetInit(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.runs_dir = Path(self.tmp.name) / "runs"

    def tearDown(self):
        self.tmp.cleanup()

    def test_creates_folder_structure(self):
        result = init_target(
            name="Test Project",
            repo="/tmp/fake-repo",
            platform="immunefi",
            runs_dir=self.runs_dir,
        )
        target_dir = Path(result["target_dir"])
        self.assertTrue(target_dir.exists())
        self.assertTrue((target_dir / "target.json").exists())

        expected_dirs = [
            "00_scope", "01_profile", "02_shards", "03_agent_bundles",
            "04_agent_outputs", "05_findings", "06_validation",
            "07_reports", "08_lessons",
        ]
        for d in expected_dirs:
            self.assertTrue(
                (target_dir / d).exists(),
                f"Missing directory: {d}"
            )

    def test_slugifies_name(self):
        result = init_target(
            name="Aave V3 Protocol!!!",
            repo="/tmp/fake",
            platform="cantina",
            runs_dir=self.runs_dir,
        )
        self.assertEqual(result["target"]["slug"], "aave-v3-protocol")
        self.assertIn("aave-v3-protocol", result["target_dir"])

    def test_writes_target_json(self):
        result = init_target(
            name="Demo",
            repo="/tmp/demo",
            platform="direct",
            runs_dir=self.runs_dir,
        )
        tj = Path(result["target_json"])
        data = json.loads(tj.read_text())
        self.assertEqual(data["name"], "Demo")
        self.assertEqual(data["platform"], "direct")
        self.assertEqual(data["status"], "initialized")

    def test_rejects_duplicate(self):
        init_target(name="Dup", repo="/tmp/x", platform="direct", runs_dir=self.runs_dir)
        with self.assertRaises(FileExistsError):
            init_target(name="Dup", repo="/tmp/x", platform="direct", runs_dir=self.runs_dir)

    def test_force_overwrites(self):
        init_target(name="Force", repo="/tmp/x", platform="direct", runs_dir=self.runs_dir)
        result = init_target(name="Force", repo="/tmp/x", platform="direct", runs_dir=self.runs_dir, force=True)
        self.assertEqual(result["target"]["status"], "initialized")

    def test_rejects_invalid_platform(self):
        with self.assertRaises(ValueError):
            init_target(name="Bad", repo="/tmp/x", platform="invalid_platform", runs_dir=self.runs_dir)


if __name__ == "__main__":
    unittest.main()
