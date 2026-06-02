# Bug Bounty Tool Setup (verified on Hermes WSL — May 2026)

This documents the exact install paths, version pinning gotchas, and verified commands for the OSS toolchain.

## Installed Tools

### Foundry (forge, cast, anvil)
- **Version:** 1.7.1
- **Install:** `foundryup`
- **Path:** `~/.foundry/bin/forge`, `~/.foundry/bin/cast`, `~/.foundry/bin/anvil`
- **Verified:** `forge --version` → 1.7.1

### Surya (code intelligence — call graphs, inheritance, function inventory)
- **Version:** 0.4.13
- **Install:** `npm install -g surya` (global npm)
- **Verified commands:**
  - `surya describe contracts/**/*.sol` — function-level inventory
  - `surya inheritance contracts/**/*.sol` — inheritance digraph (DOT)
  - `surya graph contracts/**/*.sol` — call-graph (DOT)

### sol2uml (storage layout, deployment diffs)
- **Version:** 2.5.26
- **Install:** `npm install -g sol2uml`
- **Location:** `~/.hermes/node/lib/node_modules/sol2uml`
- **Verified commands:**
  - `sol2uml storage contracts/Contract.sol -c ContractName -o storage.svg`
  - `sol2uml diff old.sol new.sol -c OldContract -c NewContract -o diff.svg`
- **Key pitfall:** Multi-contract diffs use separate `-c` flags, NOT comma-separated: `-c ContractA -c ContractB`

### Halmos (symbolic testing — invariants, lifecycle state bugs, rounding)
- **Version:** 0.3.3
- **Install:** `pip install halmos` into isolated venv
- **Venv path:** `/home/jromb/.hermes/tools/halmos-venv/`
- **Wrapper:** `/home/jromb/.hermes/tools/halmos` → symlinked to `~/.local/bin/halmos`
- **Verified:** `halmos --version` → 0.3.3
- **Key pitfall — rich version conflict:** Halmos requires `rich<14.1.0,>=14.0.0`. Hermes agent pins `rich==14.3.3`. MUST use isolated venv + wrapper script. Direct pip install in Hermes venv will downgrade rich and break Hermes.
- **Verified command:** `halmos --function <invariant> --loop <N>`

### GitNexus (knowledge-graph for TypeScript/Python/Go/Rust targets)
- **Version:** 1.6.5 (latest at install time)
- **Install:** `npm install -g gitnexus`
- **License:** PolyForm Noncommercial 1.0.0 (free for noncommercial use)
- **NOT applicable to Solidity** — tree-sitter grammar missing for Solidity. Use for TypeScript/JS/Python/Go/Rust targets only.

## Priority Queue for Solidity Targets

1. **Halmos** — symbolic invariant testing (catch logic errors other tools miss)
2. **sol2uml** — storage layout diffs (critical for upgradeable/proxy targets)
3. **Surya** — architecture mapping (first-pass code intelligence before deep review)

## Order of Operations (enforced in skill v2.1.0)

1. Scope confirmation → scope.md
2. **DUPLICATE CHECK (mandatory gate)** — before cloning or any deep work
3. Audit study
4. Clone repo
5. Audit gap git-tag analysis
6. Architecture map with Surya
7. Storage layout with sol2uml (if upgradeable)
8. AI skill runs (pashov, darknavy, solidity-auditor)
9. Validation with Halmos/Echidna/Foundry (class-appropriate tool)
10. PoC, report, hardening, tollgate
