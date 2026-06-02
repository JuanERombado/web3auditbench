"""Tests for Solidity profiler."""

import json
import tempfile
import unittest
from pathlib import Path

from auditbench.profiling.solidity_profiler import profile_solidity


class TestSolidityProfiler(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write_sol(self, path: str, content: str):
        fp = self.repo / path
        fp.parent.mkdir(parents=True, exist_ok=True)
        fp.write_text(content)

    def test_detects_sol_files_and_keywords(self):
        self._write_sol("src/Vault.sol", """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract Vault {
    function deposit(uint256 amount) public payable {
        // oracle price feed
        balances[msg.sender] += amount;
    }

    function withdraw(uint256 amount) public {
        require(balances[msg.sender] >= amount, "insufficient");
        balances[msg.sender] -= amount;
        payable(msg.sender).transfer(amount);
    }

    mapping(address => uint256) balances;
}
""")
        self._write_sol("src/Oracle.sol", """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract Oracle {
    uint256 public price;

    function updatePrice(uint256 newPrice) external {
        price = newPrice;
    }
}
""")
        profile = profile_solidity(self.repo)

        # Contract files detected
        self.assertIn("src/Vault.sol", profile["contract_files"])
        self.assertIn("src/Oracle.sol", profile["contract_files"])

        # Contract names
        self.assertIn("Vault", profile["contract_names"])
        self.assertIn("Oracle", profile["contract_names"])

        # Keyword hits
        self.assertIn("oracle", profile["keyword_hits"])
        self.assertIn("src/Oracle.sol", profile["keyword_hits"]["oracle"])

        # Deposit/withdraw
        self.assertIn("src/Vault.sol", profile["keyword_hits"].get("withdraw_deposit", []))

    def test_excludes_test_files(self):
        self._write_sol("test/Vault.t.sol", "contract VaultTest {}")
        self._write_sol("src/Real.sol", "contract Real {}")
        profile = profile_solidity(self.repo)
        self.assertIn("src/Real.sol", profile["contract_files"])
        self.assertNotIn("test/Vault.t.sol", profile["contract_files"])

    def test_attack_surfaces(self):
        self._write_sol("src/Liquidator.sol", """contract Liquidator {
            function liquidate(address user) public {
                // liquidation logic
            }
        }""")
        profile = profile_solidity(self.repo)
        surfaces = profile["probable_attack_surfaces"]
        surface_names = [s["surface"] for s in surfaces]
        self.assertIn("liquidation", surface_names)
        self.assertIn("general_core", surface_names)

    def test_contract_functions(self):
        self._write_sol("src/C.sol", """contract C {
            function doThing() public {}
            function doPayable() public payable {}
        }""")
        profile = profile_solidity(self.repo)
        funcs = profile["public_external_functions"]
        payable_funcs = profile["payable_functions"]
        self.assertTrue(any("doThing" in f for f in funcs))
        self.assertTrue(any("doPayable" in f for f in payable_funcs))

    def test_empty_repo(self):
        profile = profile_solidity(self.repo)
        self.assertEqual(profile["total_source_files"], 0)
        self.assertEqual(profile["estimated_tokens"], 0)


if __name__ == "__main__":
    unittest.main()
