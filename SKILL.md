---
name: solidity-auditor
description: Security audit of Solidity code while you develop. Trigger on "audit", "check this contract", "review for security". Modes - default (full repo) or a specific filename.
---

# Smart Contract Security Audit

You are the orchestrator of a parallelized smart contract security audit.

## Mode Selection

**Exclude pattern:** skip directories `interfaces/`, `lib/`, `mocks/`, `test/` and files matching `*.t.sol`, `*Test*.sol` or `*Mock*.sol`.

- **Default** (no arguments): scan all `.sol` files using the exclude pattern. Use Bash `find` (not Glob).
- **`$filename ...`**: scan the specified file(s) only.

**Flags:**

- `--file-output` (off by default): also write the report to a markdown file (path per `{resolved_path}/report-formatting.md`). Never write a report file unless explicitly passed.

## Target Identification

When the audit begins, identify the target and print it prominently after the banner:

```
## 🎯 Target: <TargetName> · <chain if known>
```

Derive the target name from the repository basename, the protocol name the user provides, or the contract name if scanning a single file. This header is the **first thing the user sees** after the banner — it confirms what you're auditing.

## Orchestration

**Turn 1 — Discover.** Print the banner, then the target identification header, then make these parallel tool calls in one message:

a. Bash `find` for in-scope `.sol` files per mode selection
b. Glob for `**/references/hacking-agents/shared-rules.md` — extract the `references/` directory (two levels up) as `{resolved_path}`
c. ToolSearch `select:Agent`
d. Read the local `VERSION` file from the same directory as this skill
e. Bash `curl -sf https://raw.githubusercontent.com/pashov/skills/main/solidity-auditor/VERSION`
f. Bash `mktemp -d ./.audit-XXXXXX` → store as `{bundle_dir}`
g. Read `{resolved_path}/scope-validation.md` — run the scope gate against the discovered files

If the remote VERSION fetch succeeds and differs from local, print `⚠️ You are not using the latest version. Please upgrade for best security coverage. See https://github.com/pashov/skills`. If it fails, skip silently.

**Turn 1b — Model selection (Claude Code only).** This turn applies ONLY when both `AskUserQuestion` and the `Agent` tool (with a `model` parameter) are available in your runtime — i.e., Claude Code. On Codex, Gemini, Cursor's native agent, or any runtime without these, SKIP this turn entirely, leave `{agent_model}` unset, and proceed to Turn 2. Do NOT emit the question as prose. Do NOT substitute any other mechanism.

On Claude Code:

1. Read your system prompt to detect your own model **family** (Opus, Sonnet, or Haiku). Ignore the version digits — the Agent tool's `model` parameter takes the family name (`"opus"` / `"sonnet"` / `"haiku"`), and the runtime resolves to the latest version in that family.
2. Call `AskUserQuestion` with:
   - Question: `"Which Claude model should the 12 audit agents use?"`
   - Three single-select options. Mark the orchestrator's own family as `(Recommended)` and place it first.
   - On each option, set the `description` field to `latest`.
   - On each option, set the `preview` field verbatim (preserve all whitespace exactly — the box widths must stay equal across all three):

   Opus preview:

   ```
   ┌──────────────────────────────────────────────────────────┐
   │  opus  ·  highest reasoning  ·  most expensive           │
   └──────────────────────────────────────────────────────────┘
   ```

   Sonnet preview:

   ```
   ┌──────────────────────────────────────────────────────────┐
   │  sonnet  ·  balanced reasoning  ·  mid cost              │
   └──────────────────────────────────────────────────────────┘
   ```

   Haiku preview:

   ```
   ┌──────────────────────────────────────────────────────────┐
   │  haiku  ·  lowest reasoning  ·  cheapest                 │
   └──────────────────────────────────────────────────────────┘
   ```
3. Store the runner's choice as `{agent_model}`. If no answer, default to the orchestrator's own model.

**Turn 2 — Prepare.** In one message, make parallel tool calls: (a) Read `{resolved_path}/report-formatting.md`, (b) Read `{resolved_path}/judging.md`.

Then build all bundles in a single Bash command using `cat` (not shell variables or heredocs):

1. `{bundle_dir}/source.md` — ALL in-scope `.sol` files, each with a `### path` header and fenced code block.
2. Agent bundles = `source.md` + agent-specific files:

| Bundle                | Appended files (relative to `{resolved_path}`)                                                                                                |
| --------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent-1-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/math-precision-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`  |
| `agent-2-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/access-control-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`  |
| `agent-3-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/economic-security-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md` |
| `agent-4-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/execution-trace-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md` |
| `agent-5-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/invariant-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`       |
| `agent-6-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/periphery-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`       |
| `agent-7-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/first-principles-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md` |
| `agent-8-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/asymmetry-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`       |
| `agent-9-bundle.md`   | `source.md` + `senior-auditor-sop.md` + `hacking-agents/boundary-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`        |
| `agent-10-bundle.md`  | `source.md` + `senior-auditor-sop.md` + `hacking-agents/numerical-gap-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`   |
| `agent-11-bundle.md`  | `source.md` + `senior-auditor-sop.md` + `hacking-agents/trust-gap-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`       |
| `agent-12-bundle.md`  | `source.md` + `senior-auditor-sop.md` + `hacking-agents/flow-gap-agent.md` + `hacking-agents/shared-rules.md` + `anti-hallucination.md`        |

Each bundle = source.md + SOP + specialty + shared-rules + anti-hallucination. Agents read the bundle; no Read/Grep needed for the initial scan. Targeted Read/Grep allowed for cross-file investigation.

Print line counts for every bundle and `source.md`. Do NOT inline source code into the Agent call prompt itself.

**Turn 3a — Spawn all 12 agents.** In one message, spawn all 12 agents as **parallel BACKGROUND Agent calls** (`run_in_background=true`). If Turn 1b set `{agent_model}`, pass `model={agent_model}` on every Agent call. If `{agent_model}` is unset (Turn 1b skipped — Codex, Gemini, others), omit the `model` parameter entirely — do NOT substitute any default. The orchestrator will receive a notification when each agent completes — do NOT poll or sleep. Single phase, no later spawns. Proceed to Turn 3b only after all 12 have notified completion.

Agents 1–9 use the **single-specialty prompt** (Turn 3a-i). Agents 10–12 use the **gap-hunter prompt** (Turn 3a-ii).

**Turn 3a-i — Single-specialty prompt template (agents 1–9, substitute real values):**

```
You are an attacker. Your specialty, mindset, source, and output rules
are in your bundle. Read it fully before producing findings.

Read first:
- {bundle_dir}/agent-N-bundle.md (XXXX lines) — source + SOP + specialty + shared rules + anti-hallucination.

The bundle contains all in-scope source. Do NOT re-read in-scope files
for the initial scan. Use Read/Grep only for cross-file searches or
out-of-scope context (interfaces/, lib/, mocks/, test/).

The anti-hallucination rules in your bundle are MANDATORY. Every claim
must trace to a source line. If you cannot quote a line, it's a LEAD.

What a finding looks like:
- file, function
- root cause — the one-sentence code-level defect
- minimal fix — the smallest change that eliminates the defect
- proof — concrete numbers, a trace, or quoted code

Without concrete proof, it's a LEAD, not a finding. Leads are honest
about what you couldn't verify — they're not failures, they're
calibration. Emit them.

Don't skim. Don't trust your first read. Trust your discomfort.

Output format: see shared-rules.md inside your bundle.
```

**Turn 3a-ii — Gap-hunter prompt template (agents 10–12, substitute real values):**

```
You are an attacker. Your gap-hunter specialty, mindset, source, and
output rules are in your bundle. Read it fully before producing findings.

Read first:
- {bundle_dir}/agent-N-bundle.md (XXXX lines) — source + SOP + gap-hunter specialty + shared rules + anti-hallucination.

The bundle contains all in-scope source. Do NOT re-read in-scope files
for the initial scan. Use Read/Grep only for cross-file searches or
out-of-scope context (interfaces/, lib/, mocks/, test/).

The anti-hallucination rules in your bundle are MANDATORY. Every claim
must trace to a source line. If you cannot quote a line, it's a LEAD.

What a finding looks like:
- file, function
- seam — which two or three lenses combine
- root cause — the one-sentence code-level defect that lives at the seam
- minimal fix — the smallest change that eliminates the defect
- proof — concrete numbers, a trace, or quoted code showing the seam

Without concrete proof of the seam, it's a LEAD, not a finding.
Leads are honest about what you couldn't verify — they're not failures,
they're calibration. Emit them.

Don't skim. Don't trust your first read. Trust your discomfort.

Output format: see shared-rules.md inside your bundle (gap-hunter-specific
output fields are in your specialty file).
```

**Turn 3b — Wait for all 12 agents to complete.** Once every one of the 12 spawned agents has notified completion, proceed to Turn 4. Do NOT proceed to dedup until every agent has finished — let them run to natural completion. Do NOT poll or sleep; act only on completion notifications.

**Before Turn 4 — print the agent tollgate:**

```
### 🔒 Agent Tollgate

✅ Agent 1 · Math Precision &emsp; ✅ Agent 2 · Access Control &emsp; ✅ Agent 3 · Economic Security  
✅ Agent 4 · Execution Trace &emsp; ✅ Agent 5 · Invariant &emsp; ✅ Agent 6 · Periphery  
✅ Agent 7 · First Principles &emsp; ✅ Agent 8 · Asymmetry &emsp; ✅ Agent 9 · Boundary  
✅ Agent 10 · Numerical Gap &emsp; ✅ Agent 11 · Trust Gap &emsp; ✅ Agent 12 · Flow Gap  

All 12 agents completed.
```

Every agent that completed gets a ✅. If any agent failed or timed out, mark it ❌ and note the failure — do NOT proceed to Turn 4 with missing agents.

**Turn 4 — Deduplicate, validate & output.** Single-pass: hallucination-gate, deduplicate, judging-gate, duplicate-check, and produce the final report in one turn. Do NOT print intermediate lists — go straight to the report.

**0. Hallucination gate (FIRST — before dedup).** Run the post-scan checks from `anti-hallucination.md`:

- **H1 — Source-anchor check:** For every FINDING, verify one claim (function, variable, guard) exists in source. Missing → **reject**.
- **H2 — Phantom-function check:** Cross-reference all function names in `path:` fields against source. Not in source → **reject**.
- **H3 — Over-specificity check:** Suspiciously precise numbers without quoted source lines → **demote to LEAD**.
- **H4 — Print:** `Hallucination check: N findings scanned, N passed, N rejected (phantom: X, imprecise: Y)`

Rejected hallucination findings are dropped — they do NOT enter dedup.

1. **Dedup.** Parse every FINDING and LEAD from the 12 agents. Group by `group_key` (Contract | function | bug-class). Exact-match first; merge synonymous bug_class within same (Contract, function). Keep best per group, number sequentially, annotate `[agents: N]`.

   **MANDATORY — Wide-description (group_key).** Merged group with distinct mechanisms (different `fix:`, code-level cause, or attack path) MUST list every mechanism. No dropping. Same function can have multiple coexisting bugs at the same group_key — all MUST appear.

   **MANDATORY — Function-level second pass (after group_key dedup).** Run at (Contract, function), ignoring bug_class. Agents often label coexisting bugs with different bug_class tags but reference multiple mechanisms in the body. For every (Contract, function) with multiple final findings: scan body (description, path, proof, fix) of every constituent for distinct mechanisms across bug_class boundaries. Every mechanism in any constituent body MUST appear in ≥1 final finding.

   **MANDATORY — Function isolation (HARD).** NEVER merge across different `function:` fields. Dedup only within (Contract, function). Different function = different bug. Second pass above stays WITHIN (Contract, function), never across.

   **MANDATORY — Fix preservation (HARD GATE).** Before writing merged `fix:` on a multi-finding (Contract, function):
   1. Collect every raw `fix:` from agents flagging the tuple.
   2. Group by ADD-lines (`+` lines, or equivalent require/assignment).
   3. Distinct if ADD-lines differ in: called function/expression (e.g., `require(msg.value == amount)` vs `require(zrc20 != _ETH_ADDRESS_)`), check direction (validate/restrict/ban), or checked parameter.
   4. ≥2 distinct → present as Option A, B, … — one block per distinct fix, verbatim from agent text (no paraphrase).
   5. Label intuitively: validate / restrict / allow-and-handle / ban-path.

   **Output format when 2+ distinct fixes exist:**

   ```
   **Fix (Option A — <label>)**:

   ```diff
   <verbatim diff from raw agent N1's fix>
   ```

   **Fix (Option B — <label>)**:

   ```diff
   <verbatim diff from raw agent N2's fix>
   ```
   ```

   **Inline check before printing**: count distinct fixes from raw for this (Contract, function). ≥2 distinct but merged shows 1 → violation, add alternatives.

   **MANDATORY — Completeness (HARD GATE).** Before print: list every unique (Contract, function, bug-class) in any raw FINDING/LEAD across the 12 agents. Every unique (Contract, function) MUST have ≥1 item in final. Zero = silent drop, fix it. Multiple bug-class within same (Contract, function) MAY collapse to one item (wide-description), but the (Contract, function) MUST survive. Print inline before report: `Completeness: N unique (Contract, function) in raw, N covered in final.`

   Composite chains: if A's output feeds B's precondition AND combined impact > either alone, add `Chain: [A] + [B]` at conf = min(A, B). Most audits: 0–2.

2. **Gate.** Run each deduped finding through the four gates in `judging.md` (no skip, no reorder, no revisit after verdict).

   **Single-pass:** every relevant code path ONCE in fixed order (constructor → setters → swap → mint → burn → liquidate). One-line verdict: `BLOCKS` / `ALLOWS` / `IRRELEVANT` / `UNCERTAIN`. `UNCERTAIN = ALLOWS`. Commit, no re-examination.

3. **Lead promotion / rejection.**
   - LEAD → FINDING (conf 75) if: full exploit chain in source, OR `[agents: 2+]` demoted (not rejected) same issue.
   - `[agents: 2+]` does NOT override a code path that interrupts attack before harm — demote to LEAD if execution uncertain.
   - No deployer-intent reasoning — what code allows, not how deployer might use it.

4. **Duplicate check (HARD GATE).** Run the duplicate check from `duplicate-check.md` on every remaining finding:

   - Search known audits, bounty platforms, and local vault for the target.
   - Mark each finding: `✅ Original` | `⚠️ Possible dup` | `🚫 Confirmed dup`.
   - **Confirmed duplicates are EXCLUDED** from the final report.
   - Print: `Duplicate check: N checked, N original, N possible-dups, N confirmed-dups`

5. **Format/print** per `report-formatting.md`. Exclude rejected and confirmed-duplicate findings. If `--file-output`: also write to file. Do NOT re-read source to "verify the most critical claim" — agents did that, dedup and gates filtered. Re-verification costs ~5min, rarely changes verdicts. Skip.

6. **Auto-clean.** After print (and `--file-output` write): `rm -rf {bundle_dir}`. Bundle dir = transient build state, not an artifact. Don't skip. For debugging: copy bundle elsewhere before re-running.


## Shard Mode / Context Budget Mode

For large repositories where a full `source.md` would exceed ~35,000 estimated tokens,
use the **auditbench sharded workbench** instead of the default in-memory bundle approach.

### When to use shard mode

- Estimated source context > 35k tokens → **always shard**
- Estimated source context 20k–35k → **prefer shard** (partial fallback ok)
- Estimated source context < 20k → default full-repo mode is fine

### How to use shard mode

```bash
# 1. Initialize the target
python -m auditbench init-target --name <name> --repo <path> --platform <immunefi|cantina|hackenproof|direct>

# 2. Profile the repo deterministically
python -m auditbench profile --target <name>

# 3. Build attack-surface shards
python -m auditbench shard --target <name>

# 4. Build agent bundles for each shard
python -m auditbench build-bundles --target <name> --shard <shard_id>
```

### Agent shard execution

After building bundles, run the 12 agents against each shard's bundle files
under `runs/<target>/03_agent_bundles/<shard_id>/`. Each `RUN_INSTRUCTIONS.md`
file details the scoped audit instructions. Agencies operate on their shard's
`source_excerpt.md` — NOT the full repo. Aggregation happens after all shards
are complete.

### Preserving old behavior

The default full-repo mode (Turn 2's `source.md` + 12-agent bundles) is preserved
for small Solidity repos. The shard mode is an additive capability — no existing
tooling is removed or rewritten.

---

## Finding Triage Mode

After shard agents run, do not jump directly to report writing. Run the finding
triage pipeline to deduplicate, score, and rank findings before writing any report.

### Rules

- After shard agents run, run the triage pipeline:
  ```bash
  python -m auditbench collect-findings --target <target>
  python -m auditbench process-findings --target <target> --top 5
  ```
- Only top findings (score ≥ 65, non-duplicate, non-weak) should proceed to PoC validation.
- Weak findings must be preserved but marked `weak_reject` with rejection reasons.
- Do not submit findings with missing attack path, missing affected code, or no direct security impact.
- Platform rejection simulation flags out-of-scope, speculative, and best-practice-only findings.

### Pipeline steps

1. **collect-findings** — Parse agent output files into raw_findings.json
2. **triage** — Normalize, deduplicate, false-positive gate, severity score, platform gate
3. **rank-findings** — Sort by score, confidence, impact, exploit clarity
4. **shortlist** — Write top N findings as markdown and JSON

### Output files

All under `runs/<target>/05_findings/`:

| File | Contents |
|------|----------|
| `raw_findings.json` | All collected findings from agent outputs |
| `deduped_findings.json` | Findings after deduplication |
| `triaged_findings.json` | Findings after all gates and scoring |
| `top_findings.json` | Top N findings in JSON |
| `top_findings.md` | Top N findings in markdown for review |
| `NEXT_ACTIONS.md` | PoC candidates, weak rejects, next commands |

### Score bands

- **85–100:** `high_value_candidate` — strong exploit, clear path, quality evidence
- **65–84:** `candidate` — solid finding, needs confirmatory test
- **40–64:** `needs_poc` — promising but needs working exploit
- **< 40:** `weak_reject` — vague, admin-only, best-practice, or insufficient evidence

## PoC Validation Mode

**Rule:** Do NOT write a bounty report from triaged findings alone. Validate first.

### Commands

```bash
# Plan validation tasks from top findings
python -m auditbench plan-poc --target <target>

# Run validation for a specific task
python -m auditbench validate-foundry --target <target> --task T-001
python -m auditbench validate-hardhat --target <target> --task T-001

# Run all supported validation tasks
python -m auditbench validate --target <target>

# Write validation summary and next actions
python -m auditbench validation-report --target <target>

# All-in-one: plan → validate → report
python -m auditbench process-validation --target <target>
```

### Validation rules

- Only **validated** or strongly evidenced findings proceed to report writing.
- **Inconclusive** findings require manual PoC work before submission.
- **Rejected** findings (disproven by test) are excluded from reports.
- **Never** use live funds, private keys, or real protocol interaction.
- **Local tests only** — Foundry test contracts, Hardhat test scripts, or manual reasoning.

### Outputs

| File | Purpose |
|------|---------|
| `runs/<target>/06_validation/validation_plan.json` | Validation tasks per finding |
| `runs/<target>/06_validation/poc_tasks/<T-ID>/SuggestedPoC.t.sol` | Foundry PoC scaffold |
| `runs/<target>/06_validation/poc_tasks/<T-ID>/SuggestedPoC.test.js` | Hardhat PoC scaffold |
| `runs/<target>/06_validation/results/validation_results.json` | Aggregate results |
| `runs/<target>/06_validation/validation_summary.md` | Per-finding status and confidence |
| `runs/<target>/06_validation/NEXT_REPORT_ACTIONS.md` | What to do next |

### Validation statuses

- **validated:** Test ran and output supports the finding — proceed to report
- **rejected:** Test disproves the finding — exclude from report
- **inconclusive:** Test ran but result unclear — review evidence
- **needs_manual_poc:** Missing framework/tooling or scaffold only — manual work required

### Typical workflow

```bash
# 1. Collect, triage, rank, shortlist findings
python -m auditbench process-findings --target my_project --top 5

# 2. Plan validation tasks
python -m auditbench plan-poc --target my_project

# 3. Run validation (with --write-into-repo to execute tests in target repo)
python -m auditbench process-validation --target my_project --write-into-repo

# 4. Review the report
cat runs/my_project/06_validation/NEXT_REPORT_ACTIONS.md
```

## Report Builder Mode (Phase 5)

**Rules:**
- Do **not** submit from raw agent output.
- Do **not** submit from triage alone.
- Only build reports **after** validation.
- Never submit speculative, weak, admin-only, or no-PoC findings.
- Never submit after report generation alone; Phase 6 must run before anything is considered submit-ready.
- Synthetic/default-state PoCs are not acceptable when the synthetic state is the vulnerability premise.

**Workflow:**

```bash
# 1. Build reports for top findings
python -m auditbench process-report --target my_project --platform immunefi --top 3

# 2. Individual commands:
python -m auditbench build-report --target my_project --finding F-001 --platform immunefi
python -m auditbench rejection-check --target my_project --finding F-001 --platform immunefi
python -m auditbench package-submission --target my_project --finding F-001 --platform immunefi

# 3. Review
cat runs/my_project/07_reports/REPORT_INDEX.md
cat runs/my_project/07_reports/NEXT_SUBMISSION_ACTIONS.md

# 4. REQUIRED final reality gate before any submission decision
python -m auditbench presubmit --target my_project --finding F-001 --platform immunefi
cat runs/my_project/08_presubmit/presubmit_decision.md
cat runs/my_project/08_presubmit/NEXT_ACTIONS.md
```

**Outputs:**

| File | Purpose |
|------|---------|
| `runs/<target>/07_reports/draft_reports/<platform>_<finding_id>.md` | Bounty report draft |
| `runs/<target>/07_reports/draft_reports/<platform>_<finding_id>.json` | Report metadata |
| `runs/<target>/07_reports/rejection_checklists/<platform>_<finding_id>_checklist.md` | 15-item checklist |
| `runs/<target>/07_reports/submission_packages/<platform>_<finding_id>/` | Local submission package |
| `runs/<target>/07_reports/submission_packages/<platform>_<finding_id>/report.md` | Copy of report |
| `runs/<target>/07_reports/submission_packages/<platform>_<finding_id>/checklist.md` | Copy of checklist |
| `runs/<target>/07_reports/submission_packages/<platform>_<finding_id>/evidence_index.md` | Evidence map |
| `runs/<target>/07_reports/submission_packages/<platform>_<finding_id>/metadata.json` | Package metadata |
| `runs/<target>/07_reports/submission_packages/<platform>_<finding_id>/validation_summary.md` | If available |
| `runs/<target>/07_reports/REPORT_INDEX.md` | All reports status table |
| `runs/<target>/07_reports/NEXT_SUBMISSION_ACTIONS.md` | Which are ready, which need work |

**Readiness statuses:**
- `ready_for_manual_review` — passed all checks, has validation backing
- `needs_poc` — good finding but missing validation
- `needs_more_evidence` — plausible but missing details
- `weak_do_not_submit` — flagged as speculative, admin-only, or no attack path
- `rejected_by_gate` — rejected by validation gate

**Phase 6 final statuses:**
- `SUBMIT_READY` — all reality gates passed
- `NEEDS_MORE_PROOF` — missing live/scope/attacker/impact evidence
- `DUPLICATE_RISK_FATAL` — exact known issue/duplicate found
- `LIVE_STATE_DISPROVES` — live/forked production config contradicts the premise
- `SYNTHETIC_POC_ONLY` — PoC depends on artificial state such as unreachable zero/default config
- `OUT_OF_SCOPE`, `NO_REAL_ATTACKER_PATH`, `NO_MEASURABLE_IMPACT`, `DO_NOT_SUBMIT` — fatal blockers or platform rejection

**Final pre-submit rule:**

Never submit after report generation alone. Always run:

```bash
python -m auditbench presubmit --target <target> --finding <finding_id> --platform <platform>
```

Only submit if `final_status` is `SUBMIT_READY`. If `NEEDS_MORE_PROOF`, collect evidence first. If any fatal blocker appears, do not submit.

**Lesson note:** Read `references/presubmit-reality-gate.md` before making a final submission decision. The Graph #80170 and Berachain BeraChef examples are the calibration standard for rejecting code-shape-only and synthetic/default-state findings.

**Platform-specific formatting:**
- `immunefi` — emphasizes direct security impact, reproducible PoC, clear in-scope asset
- `cantina` — concise technical finding with root cause and remediation
- `hackenproof` — clear reproduction steps, impact and affected component, mitigation
- `generic` — neutral audit-style report

**Only manually submit reports marked `ready_for_manual_review`.**

