# Solidity Auditor (JR v3)

A security agent with a simple mission — findings in minutes, not weeks.

> **Fork of** [`0xfirefistt/solidity-auditor-private`](https://github.com/0xfirefistt/solidity-auditor-private)  
> **Status:** Private — not for public distribution.  
> **Purpose:** JR workflow improvements on top of the multi-agent audit pipeline.

Built for:

- **Solidity devs** who want a security check before every commit
- **Security researchers** looking for fast wins before a manual review
- **Just about anyone** who wants an extra pair of eyes.

Not a substitute for a formal audit — but the check you should never skip.

## Demo

_Portrayed below: finding multiple high-confidence vulnerabilities in a codebase_

![Running solidity-auditor in terminal](../static/skill_pag.gif)

## Usage

```bash
# Scan the full repo (default)
/solidity-auditor

# Review specific file(s)
/solidity-auditor src/Vault.sol
/solidity-auditor src/Vault.sol src/Router.sol

# Write report to a markdown file (terminal-only by default)
/solidity-auditor --file-output

# Persist all intermediate agent outputs for replay and iteration
/solidity-auditor --log-output
```

## Web3 Audit Workbench Mode

### The problem

The 12-agent Solidity auditor builds bundles by inlining **all** in-scope source
into every agent bundle. For repos over ~35k estimated tokens this blows past
the context window:

- DeepSeek v4 Pro: 128k context but performance degrades with packing
- All 12 agents get the same full `source.md` — no attack-surface focus
- State is lost on context compaction — no disk persistence by default

### The fix

`auditbench` is a Python package that profiles repos, builds attack-surface
shards, and creates per-shard agent bundles using the existing 12 hacking-agent
references — all on disk, no API keys, no heavy deps.

```bash
# Step 1 — Initialize a target
python -m auditbench init-target --name aave-v3 --repo ~/repos/aave-v3 --platform immunefi

# Step 2 — Profile the repo (deterministic, no LLM)
python -m auditbench profile --target aave-v3

# Step 3 — Build security shards by attack surface
python -m auditbench shard --target aave-v3

# Step 4 — Build agent bundles for a shard
python -m auditbench build-bundles --target aave-v3 --shard shard-001-oracle_pricing
```

### Output structure

```
runs/<target>/
  target.json
  00_scope/
  01_profile/          repo_profile.json
  02_shards/           <shard_id>/
    manifest.json      shard.md      source_excerpt.md
  03_agent_bundles/    <shard_id>/
    agent-1-bundle.md  ...  agent-12-bundle.md
    RUN_INSTRUCTIONS.md
  04_agent_outputs/
  05_findings/
  06_validation/
  07_reports/
  08_presubmit/
  08_lessons/
```

### How it preserves the original Solidity auditor

- **No files deleted or rewritten.** The original SKILL.md orchestrator, all 12
  hacking-agent references, senior-auditor-sop.md, judging.md, anti-hallucination.md,
  scope-validation.md, and duplicate-check.md are untouched.
- **Additive only.** Shard-mode bundles include the same reference files the
  original bundles do — just with scoped source instead of full `source.md`.
- **Small-repo fallback.** Repos under ~20k tokens still use the original
  full-repo auditor directly.

### Adapters (future)

Phase 1 ships with full Solidity/Foundry/Hardhat support. Stubs exist for:

Rust (Substrate), Solana (Anchor), Move (Aptos/Sui), Cairo (StarkNet),
TypeScript, Go, and Python.

## Phase 3: Finding Triage and Ranking

After shard agents produce output, the triage pipeline runs a 4-step pipeline to
separate strong bounty candidates from AI noise:

### Pipeline

```bash
python -m auditbench process-findings --target demo --top 5
```

Or run steps individually:

```bash
python -m auditbench collect-findings --target demo
python -m auditbench triage --target demo
python -m auditbench rank-findings --target demo
python -m auditbench shortlist --target demo --top 5
```

### What it does

| Step | Command | Description |
|------|---------|-------------|
| Collect | `collect-findings` | Parse agent output files into `raw_findings.json`. Preserves shard/agent metadata, extracts JSON blocks robustly, never crashes on malformed output. |
| Triage | `triage` | **Deduplication** — groups same-bug findings by title/files/function overlap. **False-positive gate** — rejects admin-only (no unprivileged amplifier), best-practice-only, missing-attack-path, speculative-language findings. **Severity scoring** — re-scores 0–100 based on impact, evidence, confidence, attack path completeness. **Platform rejection simulator** — flags out-of-scope, known-issue, no-PoC risks. |
| Rank | `rank-findings` | Sorts by score, confidence, exploit clarity, and financial impact. Weak rejects and duplicates pushed to bottom. |
| Shortlist | `shortlist` | Writes top 5 findings as `top_findings.json` and `top_findings.md`. Also writes `NEXT_ACTIONS.md` with PoC candidates and next commands. |

### Score bands

- **85–100:** `high_value_candidate` — strong, clear exploit path, quality evidence
- **65–84:** `candidate` — solid finding, needs confirmatory validation
- **40–64:** `needs_poc` — promising, needs working exploit to confirm
- **< 40:** `weak_reject` — vague, admin-only, best-practice, or no evidence

### Rejection rules

Findings are rejected (marked `weak_reject`) if they:
- Lack affected files or functions
- Lack an attack path
- Are admin-only with no unprivileged amplifier (race, oracle, frontrun, griefing, etc.)
- Are best-practice advice only
- Have no clear security impact
- Are "maybe/could/might/seems/appears" without concrete evidence

Weak findings are preserved in `triaged_findings.json` with rejection reasons — never deleted.

## Phase 4: PoC Validation

After triage produces a shortlist of top findings, Phase 4 validates them with local
tests before any bounty report is written. This catches false positives and strengthens
real findings with concrete evidence.

### Why validate before reporting?

- LLMs hallucinate exploit paths and phantom functions
- Bounty triage teams reject findings without PoC evidence
- Local testing costs nothing but can save a rejected report
- Foundry and Hardhat tests are reproducible and reviewable

### Workflow

```bash
# 1. Triage findings first
python -m auditbench process-findings --target demo --top 5

# 2. Plan validation tasks
python -m auditbench plan-poc --target demo

# 3. Run all validation steps
python -m auditbench process-validation --target demo

# 4. Review results
python -m auditbench validation-report --target demo
```

### Framework support

| Framework | Detection | PoC type |
|-----------|-----------|----------|
| Foundry | `foundry.toml` or `forge-std` imports in profile | `foundry_test` → Solidity test contract |
| Hardhat | `hardhat.config.*` in repo | `hardhat_test` → JavaScript/Mocha test |
| Generic/none | No framework detected | `manual_poc_needed` — review and test manually |

### Scaffold behavior

- Generates a suggested PoC test with TODO markers and contract hints
- Does NOT modify the target repo unless `--write-into-repo` is passed
- Does NOT require forge/npm to be installed — gracefully falls back to manual mode
- Includes Arrange/Act/Assert comments and attack-path guidance

### Validation statuses

- **validated:** Test executed successfully, output supports the finding → proceed to report
- **rejected:** Test disproves the finding → exclude from report
- **inconclusive:** Test ran but result is unclear → review evidence manually
- **needs_manual_poc:** No framework available or scaffold-only mode → manual work required

### Output artifacts

```
runs/<target>/06_validation/
├── validation_plan.json          # Per-finding task assignments
├── poc_tasks/<T-ID>/
│   ├── SuggestedPoC.t.sol        # Foundry scaffold
│   └── SuggestedPoC.test.js      # Hardhat scaffold
├── results/
│   ├── validation_results.json   # Aggregate results
│   └── <T-ID>/result.json        # Per-task result
├── validation_summary.md         # Human-readable report
└── NEXT_REPORT_ACTIONS.md        # Exact next commands for Hermes
```

## Phase 5: Report Builder and Submission Packages

After PoC validation confirms or rejects findings, Phase 5 builds bounty-submission-ready reports, runs a 15-item rejection checklist, and creates local submission packages — **without ever submitting to a bounty platform.**

### Philosophy

**Never submit raw agent output.** Reports are only built after triage AND validation. Every report faces a rejection checklist that catches speculative claims, admin-only actions, best-practice advice, and missing PoCs before a human reviews it.

### Commands

```bash
# All-in-one: build, check, package for top 3 findings
python -m auditbench process-report --target demo --platform immunefi --top 3

# Individual steps:
python -m auditbench build-report --target demo --finding F-001 --platform immunefi
python -m auditbench rejection-check --target demo --finding F-001 --platform immunefi
python -m auditbench package-submission --target demo --finding F-001 --platform immunefi
```

### Supported platforms

| Platform | Module | Emphasis |
|----------|--------|----------|
| Immunefi | `immunefi.py` | Direct security impact, reproducible PoC, clear in-scope asset |
| Cantina | `cantina.py` | Concise technical finding, root cause + remediation |
| HackenProof | `hackenproof.py` | Clear reproduction steps, impact, affected component, mitigation |
| Generic | `generic.py` | Neutral audit-style report |

### Rejection checklist (15 items)

Covers: scope check, affected asset, attacker control, realistic attack path, direct impact, PoC presence, best-practice vs vulnerability, admin-only detection, duplicate risk, severity justification, assumption clarity, reproduction steps, and platform rejection risk.

**Decisions:**
- `READY_FOR_MANUAL_REVIEW` — passed all checks, has validation backing
- `NEEDS_MORE_EVIDENCE` — plausible but missing details
- `NEEDS_POC` — good finding, no validation
- `DO_NOT_SUBMIT` — fatal rejection reason

### Readiness logic

| Status | Condition |
|--------|-----------|
| `ready_for_manual_review` | Validated + attack path + impact + no fatal rejection |
| `needs_poc` | Good finding, missing/inconclusive validation |
| `needs_more_evidence` | Plausible but missing details/evidence |
| `weak_do_not_submit` | Speculative, admin-only, no attack path, no direct impact |
| `rejected_by_gate` | Rejected by Phase 3 platform gate or Phase 4 validation gate |

### Output artifacts

```
runs/<target>/07_reports/
├── REPORT_INDEX.md                # All reports — status table + detail
├── NEXT_SUBMISSION_ACTIONS.md     # Which are ready, which need work
├── draft_reports/
│   ├── immunefi_F-001.md          # Markdown draft report
│   └── immunefi_F-001.json        # ReportDraft metadata
├── rejection_checklists/
│   └── immunefi_F-001_checklist.md # 15-item checklist with decision
└── submission_packages/
    └── immunefi_F-001/
        ├── report.md              # Copy of report
        ├── checklist.md           # Copy of checklist
        ├── evidence_index.md      # Evidence file map
        ├── metadata.json          # Package metadata
        └── validation_summary.md  # If available
```

### Important rules

- **Only** submit reports marked `ready_for_manual_review`.
- **Never** submit speculative, weak, admin-only, or no-PoC findings.
- **Always** manually review every report before submission.
- This phase creates **local files only** — it does NOT interact with bounty platforms.

## Phase 6: Pre-Submit Reality Gate

Phase 6 is the final hard gate after finding triage, PoC validation, and report generation. It exists because The Graph #80170 taught the core lesson: a code-shape issue, passing local PoC, or synthetic/default-state PoC is not enough. A finding is not submit-ready until production reality supports the premise.

The Berachain BeraChef F2 example is the canonical failure mode: the local PoC passed only because `vm.store` forced critical params to zero, while live mainnet values were nonzero (`commissionChangeDelay = 16382`, `rewardAllocationInactivityBlockSpan = 302400`, `maxWeightPerVault = 3000`, `rewardAllocationBlockDelay = 450`). If live state disproves the zero-state premise, the decision must be `LIVE_STATE_DISPROVES` or `SYNTHETIC_POC_ONLY`, not submit-ready.

### Commands

```bash
# Run all available gates and write the final decision
python -m auditbench presubmit --target demo --finding F-001 --platform immunefi

# Optional read-only RPC checks via runs/<target>/08_presubmit/live_checks.json
python -m auditbench presubmit-live-state --target demo --finding F-001 --rpc "$RPC_URL"

# Individual gates
python -m auditbench presubmit-scope --target demo --finding F-001
python -m auditbench presubmit-poc --target demo --finding F-001
python -m auditbench presubmit-duplicate --target demo --finding F-001
python -m auditbench presubmit-report --target demo --finding F-001
```

### What Phase 6 proves

A finding cannot be `SUBMIT_READY` unless all required checks pass:

1. affected file/contract/address is explicitly or plausibly in scope
2. a real attacker role can trigger the vulnerable path
3. exploit uses canonical production functions and normal protocol flow
4. read-only live/forked state supports critical config premises
5. PoC does not depend on dangerous synthetic state
6. impact is measurable as direct loss, theft, over-mint, freeze, unauthorized privilege, or another accepted platform impact
7. duplicate/known-issue sweep finds no fatal exact match
8. platform rules support the claimed severity and impact

### PoC realism rule

`vm.store` is not automatically banned. It is allowed for setup convenience only when it does not create the vulnerability premise. It is dangerous when it forces false-live config, changes state only an admin can change without a production path, simulates unreachable zero/default values, or bypasses canonical initialization. If the exploit depends on that artificial state, the decision is `SYNTHETIC_POC_ONLY`.

### Decision statuses

- `SUBMIT_READY`
- `NEEDS_MORE_PROOF`
- `DO_NOT_SUBMIT`
- `DUPLICATE_RISK_FATAL`
- `LIVE_STATE_DISPROVES`
- `SYNTHETIC_POC_ONLY`
- `OUT_OF_SCOPE`
- `NO_REAL_ATTACKER_PATH`
- `NO_MEASURABLE_IMPACT`

### Output artifacts

```
runs/<target>/08_presubmit/
├── presubmit_input.json
├── scope_gate.json
├── live_state_checks.json
├── attacker_path.md
├── fork_poc_gate.json
├── duplicate_sweep.md
├── platform_gate.json
├── presubmit_decision.md
├── presubmit_decision.json
└── NEXT_ACTIONS.md
```

Passing Phase 5 report generation is no longer enough. Always run Phase 6, and only treat `SUBMIT_READY` as ready.

## Tips

- **Target hot contracts.** Rather than scanning an entire repo, point the tool at the 2-5 contracts you're actively changing. Smaller scope means denser context for each agent and higher-signal findings.
- **Run more than once.** LLM output is non-deterministic — each run can surface different vulnerabilities. Two or three passes over the same code often catch things a single pass misses.

---

## Changelog

### v6 — Phase 6: Pre-Submit Reality Gate (2026-06-02)

**New package:** `auditbench/presubmit/` — scope, live-state, attacker-path, fork-PoC realism, duplicate, platform, and final decision gates.

**New CLI commands:**
- `presubmit` — run all gates and write the final decision
- `presubmit-scope` — verify claimed assets against scope docs
- `presubmit-live-state` — run read-only live/fork config checks
- `presubmit-poc` — classify PoC cheatcodes and synthetic-state risk
- `presubmit-duplicate` — sweep local notes/artifacts for known issues
- `presubmit-report` — regenerate final Phase 6 decision artifacts

**Rule added:** Report generation is not enough. Always run Phase 6 and only treat `SUBMIT_READY` as ready. Synthetic/default-state PoCs are rejected when the synthetic state is the vulnerability premise.

### v5 — Phase 5: Report Builder + Submission Packages (2026-06-01)

**New package:** `auditbench/reporting/` — 7 modules

- `models.py` — `ReportDraft` dataclass with 5 readiness statuses
- `report_builder.py` — builds structured draft reports from findings + validation + target metadata
- `immunefi.py` / `cantina.py` / `hackenproof.py` / `generic.py` — platform-specific report formatters
- `rejection_checklist.py` — 15-item submission readiness checklist with decision output
- `submission_package.py` — local submission package builder (never submits to platforms)

**New CLI commands:**
- `build-report` — build a single draft bounty report
- `rejection-check` — run the 15-item rejection checklist
- `package-submission` — create a local submission package
- `process-report` — all-in-one: build + check + package for top N findings

**SKILL.md:** Added "Report Builder Mode" section with rules, workflow, outputs table, readiness statuses, and platform templates.

**README.md:** Full Phase 5 documentation with philosophy, commands, platform table, checklist items, readiness logic, and output artifacts.

**Rules enforced:** Reports only built after triage + validation. Never submit speculative/no-PoC/admin-only findings. Local files only — no platform interaction.

### v4 — Workflow Hardening (2026-05-30)

**New reference files:**

- `references/scope-validation.md` — Pre-audit scope gate. Identifies the target by name, checks source-deployment match, cross-references bug bounty scope documents, flags prior-audit contracts. Prints a scope table before agent spawn.
- `references/anti-hallucination.md` — Agent-level rules (R1–R5) requiring verifiable-only claims, quoted proofs, and impossible-code detection. Orchestrator post-scan gate (H1–H4) that rejects phantom-function findings and over-specific fabrications before they reach dedup.
- `references/duplicate-check.md` — Pre-submission duplicate detection. Encodes the BitGo lesson: always check prior reports before submitting. Searches known audits, bounty platforms (Immunefi, HackenProof, Cantina), and local vault. Marks findings as original / possible-dup / confirmed-dup.

**SKILL.md changes:**

- **Target identification header** (`## 🎯 Target: <name>`) — printed immediately after the banner so the user knows what's being audited at a glance.
- **Turn 1 — Scope gate** (new item g) — reads and runs `scope-validation.md` on discovered files. Prints a scope table with in-scope / deployed-match / prior-audit columns.
- **Turn 2 — Anti-hallucination bundled** — `anti-hallucination.md` appended to all 12 agent bundles so every agent self-polices against fabrication during source review.
- **Turn 3b — Agent tollgate** — emoji checkmark grid confirming all 12 agents completed before dedup. Missed agents are ❌ and block Turn 4.
- **Turn 4 — Hallucination gate** (new step 0) — post-scan source-anchor check, phantom-function scan, and over-specificity rejection run BEFORE dedup.
- **Turn 4 — Duplicate check** (new step 4) — hard gate after judging, before print. Confirmed duplicates excluded from final report.
- **Prompt templates updated** — agent spawn prompts now reference anti-hallucination rules as MANDATORY.

### v3 — Upstream sync

Synced to latest upstream (12-agent fanout, 45 bullet dedup rules, fix preservation gates, completeness checks).

### v2 — Production cleanup

Initial stabilization pass.

### v1 — Initial fork

Base skill from `0xfirefistt/solidity-auditor-private`.
