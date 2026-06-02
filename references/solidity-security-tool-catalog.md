# Solidity Security Tool Catalog

Curated catalog of OSS tools for Solidity bug bounty hunting. Updated 2026-05-30 after systematic GitHub research. Maps each tool to specific pain points, star count (popularity signal), and gap analysis.

## Code Intelligence & Graph Analysis

| Tool | Stars | Lang | What it does | Gap |
|------|-------|------|-------------|-----|
| [GitNexus](https://github.com/abhigyanpatwari/GitNexus) | — | TS | Knowledge-graph code analysis: `context`, `impact`, hybrid search, Cypher queries. Works on TS/Python/Go/Rust/JS | **No Solidity support** — no tree-sitter grammar for .sol |
| [Surya](https://github.com/ConsensysDiligence/surya) | 1,171 | JS | Solidity contract explorer: `surya describe`, `surya graph` (call graphs), `surya inheritance`, `surya parse` | Generates static DOT/HTML, not semantic-searchable. Covers ~60% of GitNexus's Solidity gap |
| [Slither](https://github.com/crytic/slither) | 6,275 | Python | Static analyzer + call-graph/data-dependency printers: `slither . --print call-graph`, `--print inheritance-graph` | Raw output; not queryable like GitNexus. Already in our workflow |

## Fuzzing & Invariant Testing

| Tool | Stars | Lang | What it does | Gap |
|------|-------|------|-------------|-----|
| [Halmos](https://github.com/a16z/halmos) | 1,009 | Python | Symbolic testing **inside Foundry** — `$ halmos` proves invariants with zero separate tool setup. No Haskell config | Requires careful invariant writing. Best for small, dense contracts |
| [Echidna](https://github.com/crytic/echidna) | 3,140 | Haskell | Coverage-guided fuzzer for EVM smart contracts | Haskell-based, separate config. Already in our workflow |
| [Medusa](https://github.com/crytic/medusa) | 476 | Go | Parallelized, coverage-guided, mutational Solidity fuzzer (newer, faster Echidna alternative) | Newer, fewer community properties available |
| [crytic/properties](https://github.com/crytic/properties) | 367 | Solidity | Pre-built Echidna security properties for ERC20, ERC721, access control, and common patterns | Generic, not protocol-specific. Good starting point for auto-generation |
| [crytic/building-secure-contracts](https://github.com/crytic/building-secure-contracts) | 2,468 | Solidity | Security patterns with Echidna property examples and training material | Reference/educational, not a drop-in test suite |

## Storage Layout & Upgrade Safety

| Tool | Stars | Lang | What it does | Gap |
|------|-------|------|-------------|-----|
| [sol2uml](https://github.com/naddison36/sol2uml) | 1,303 | TS | Full contract visualization: storage layout generation, storage diff between versions, UML diagrams | Visual tool; manual invocation needed. Well-polished |
| [OpenZeppelin Upgrades](https://github.com/OpenZeppelin/openzeppelin-upgrades) | 657 | TS | Hardhat/Foundry plugin for upgrade safety validation — detects storage collisions | Only OZ-managed proxy patterns; not all proxy flavors |

## Static Analysis & Detection

| Tool | Stars | Lang | What it does | Gap |
|------|-------|------|-------------|-----|
| [Aderyn](https://github.com/Cyfrin/aderyn) | 774 | Rust | Rust-based Solidity static analyzer with **MCP server support** (can plug into Hermes) | Fewer detectors than Slither; MCP integration not yet wired |
| [sol2uml](https://github.com/naddison36/sol2uml) | 1,303 | TS | Also generates contract storage diffs — dual use | See above |

## Vulnerability & Pattern References

| Tool | Stars | What it does | Use case |
|------|-------|-------------|----------|
| [solcurity](https://github.com/transmissions11/solcurity) | 2,174 | Opinionated Solidity security + code quality standard (checklist format) | Pre-audit checklist; reference during manual review |
| [not-so-smart-contracts](https://github.com/crytic/not-so-smart-contracts) | 2,233 | Catalogued Solidity vulnerability examples with explanations | Learning; pattern recognition training |
| [weird-erc20](https://github.com/d-xo/weird-erc20) | 1,689 | ERC20 edge case catalog (fee-on-transfer, rebasing, etc.) | ERC20 integration testing; edge case enumeration |
| [smart-contract-auditing-heuristics](https://github.com/OpenCoreCH/smart-contract-auditing-heuristics) | 618 | Manual auditing heuristics organized by vulnerability class | Second-pass review checklist; cross-reference against scanner output |
| [smart-contract-best-practices](https://github.com/Consensys/smart-contract-best-practices) | 22 | Consensys smart contract security best practices guide | Reference; canonical resource |

## Upgrade Safety & Deploy Verification

| Tool | Stars | Lang | What it does |
|------|-------|------|-------------|
| [openzeppelin-foundry-upgrades](https://github.com/OpenZeppelin/openzeppelin-foundry-upgrades) | 253 | Solidity | Foundry-native library for deploying and managing upgradeable contracts |
| [foundry-template](https://github.com/PaulRBerg/foundry-template) | 639 | Solidity | Canonical Foundry project template with best-practice config |

## Pain Point → Tool Mapping

| Pain Point | Primary Tool | Backup/Complementary |
|-----------|-------------|---------------------|
| Solidity code intelligence (GitNexus gap) | Surya + Slither printers | Manual call-graph tracing |
| Automated fuzz/invariant testing | Halmos (symbolic) | crytic/properties + Echidna/Medusa |
| Storage layout / upgrade safety | sol2uml (storage diff) | OZ Upgrades plugin |
| Static analysis coverage | Slither (primary) | Aderyn (MCP-capable backup) |
| Vulnerability pattern recognition | solcurity + not-so-smart-contracts | auditing-heuristics |
| ERC20 edge cases | weird-erc20 | Manual enumeration from spec |

## Priority Queue for Workflow Integration

1. **Halmos** — Highest impact. Symbolic testing in Foundry with zero separate tool setup. Enable Halmos-based invariant testing in the workflow.
2. **sol2uml** — Low effort, immediate value. `npm install -g sol2uml` and add storage-diff step for proxy/upgradeable targets.
3. **Surya** — Low effort, fills GitNexus's Solidity gap. `npm install -g surya` and add `surya describe` to architecture phase.
4. **crytic/properties + building-secure-contracts** — Reference library for auto-generating protocol-specific invariants. Not a direct tool; knowledge base.
5. **Custom builds** (not OSS): audit-to-code differ, executable Foundry invariant template library per protocol class.
