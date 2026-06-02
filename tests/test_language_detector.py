"""Tests for language detection."""

import tempfile
import unittest
from pathlib import Path

from auditbench.profiling.language_detector import detect_language


class TestLanguageDetector(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _touch(self, *paths):
        for p in paths:
            fp = self.repo / p
            fp.parent.mkdir(parents=True, exist_ok=True)
            fp.write_text("")

    def test_foundry(self):
        self._touch("foundry.toml")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "solidity")
        self.assertEqual(result["framework"], "foundry")
        self.assertEqual(result["confidence"], "high")

    def test_hardhat(self):
        self._touch("hardhat.config.ts")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "solidity")
        self.assertEqual(result["framework"], "hardhat")
        self.assertEqual(result["confidence"], "high")

    def test_solidity_generic(self):
        self._touch("src/Token.sol")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "solidity")
        self.assertEqual(result["framework"], "generic")

    def test_rust(self):
        self._touch("Cargo.toml")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "rust")
        self.assertIsNone(result["framework"])

    def test_solana_anchor(self):
        self._touch("Cargo.toml", "Anchor.toml")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "rust")
        self.assertEqual(result["framework"], "solana_anchor")

    def test_move(self):
        self._touch("Move.toml")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "move")

    def test_cairo(self):
        self._touch("Scarb.toml")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "cairo")

    def test_typescript(self):
        self._touch("package.json", "tsconfig.json")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "typescript")

    def test_go(self):
        self._touch("go.mod")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "go")

    def test_python(self):
        self._touch("pyproject.toml")
        result = detect_language(self.repo)
        self.assertEqual(result["language"], "python")

    def test_none(self):
        result = detect_language(self.repo)
        self.assertEqual(result["confidence"], "none")

    def test_foundry_wins_over_hardhat(self):
        self._touch("foundry.toml", "hardhat.config.ts", "src/Token.sol")
        result = detect_language(self.repo)
        self.assertEqual(result["framework"], "foundry")
        self.assertEqual(result["confidence"], "high")


if __name__ == "__main__":
    unittest.main()
