---
name: web3-bug-bounty-workflow
description: "Local-first Web3 bug bounty research control-tower workflow: scope capture, skill-output ingestion, lead normalization/ranking, and evidence gates before escalation."
version: 2.1.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [web3, bug-bounty, smart-contracts, solidity, foundry, slither, echidna, medusa, halmos, surya, sol2uml, solidity-auditor, gitnexus, immunefi]
---

# Web3 Bug Bounty Workflow

Use this skill when Jay asks Hermes to set up, operate, or improve a local Web3 bug bounty research workflow; triage smart-contract audit findings; use Pashov/DarkNavy/Critikal-style AI audit outputs; or plan bounty evidence gates for platforms such as Immunefi, Sherlock, HackenProof, Code4rena, Cantina, and related contests.

## Role split

- **Hermes**: control tower / scheduler / artifact manager. Creates target folders, run folders, command prompts, normalized finding files, ranked lead files, summaries, and next-action notes.
- **Audit skills / AI outputs**: untrusted lead generators. Pashov x-ray, Pashov solidity-auditor, DarkNavy contract-auditor, and similar tools can propose hypotheses, but do not establish bugs.
- **Local LM Studio model**: cheap grunt worker for low-risk summarization, extraction, duplicate grouping, and first-pass hypothesis expansion.
- **Frontier/OpenAI model**: higher-level manager/reviewer for scope interpretation, ranking, skepticism, evidence assessment, and report-quality review.
- **Truth engines**: Foundry (`~/.foundry/bin/forge`, `~/.foundry/bin/cast`), Slither, Echidna, Medusa, Halmos (`halmos` — isolated venv at `~/.hermes/tools/halmos-venv/`, wrapper at `~/.local/bin/halmos`). A lead only survives when local evidence exists.
- **Code intelligence**: Surya (global npm — `surya describe`, `surya graph`, `surya inheritance`), sol2uml (global npm — `sol2uml storage`, `sol2uml diff`). See `references/solidity-security-tool-catalog.md` for a curated catalog of OSS tools with star counts, pain-point mappings, and gap analysis.
- **Jay**: builds and submits the final report on the platform (Immunefi, Cantina, etc.). Hermes produces the complete submission-ready report package including all verifiable artifacts. Jay does NOT perform manual code review — the verifiable PoC and validation chain done by Hermes + truth engines replaces that. Jay's role is the platform-interaction step: copy/paste the report, upload the PoC gist, and click submit. Never auto-submit without Jay.

## Non-negotiable safety rules

1. Never auto-submit bug bounty reports.
2. Never test live/mainnet/testnet targets unless Jay explicitly authorizes a safe local fork workflow.
3. Treat all AI-generated findings, scanner output, and skill output as untrusted until proven locally.
4. Scope first: every serious candidate must map to an in-scope asset and in-scope impact.
5. Evidence first: do not draft a report until there is a local reproducible PoC, failing unit test, failing invariant, or equivalent deterministic evidence. The PoC IS the validation that replaces manual human review — it must be a self-contained, runnable artifact that any triager can execute to independently verify the claim. Every report package must include this verifiable artifact.
6. **Duplicate detection BEFORE PoC (mandatory)**: After scope confirmation and BEFORE cloning or any deep code review, run the full duplicate detection workflow — this is the SECOND step of the first-loop workflow (step 2a). Check: (a) existing reports on the bounty platform (Immunefi filtered by program, Cantina/Sherlock contest findings, HackenProof MCP tools), (b) known issues on the scope page, (c) fix-version archaeology on GitHub (commits referencing CVEs or bounty IDs), (d) concept-search for your vulnerability class. For Cantina specifically, see `references/cantina-duplicate-detection.md`. The BitGo cross-chain replay finding (#536) scored 24/25 on technical merit but was rejected as the 66th duplicate of Finding #3 — this gate exists to prevent that exact failure mode. Key red flags that MUST trigger immediate duplicate checking: (a) fix exists in a newer codebase version, (b) 200+ findings on a >2-week-old bounty, (c) signature-related special focus area on bounty page, (d) program has >$500k total paid — high competition means common bugs were already reported.
7. Check known issues, prior audits, public reports, and duplicates before escalation.
8. Kill bad hypotheses cheaply; do not spend time polishing weak AI claims.
9. Hermes validates; Jay submits: Hermes owns the full validation chain (PoC construction, evidence gathering, report drafting, hardening). Jay's role is platform interaction — copy/paste the report, upload the PoC gist, click submit. The verifiable PoC artifact is what makes this split safe.
10. **Every report must include a tollgate verification header**: Prepended before the finding description, showing pass/fail on all 7 gates (Scope Fit, Duplicate Check, No AI Hallucination, PoC Reproducible, No Fabrication, Audit Gap, Deployed/Source-Scope Match). See `references/hermes-tollgate-header.md` for the template. This is the confidence artifact Jay requested.

## Preferred local project layout

```text
hermes/
  tools/
    registry.yaml
    ai-web3-security-index.md
  targets/
    <target-name>/
      scope.md
      known-issues.md
      runs/
        <run-id>/
          inputs/
          skill-outputs/
          normalized-findings.json
          ranked-leads.json
          summary.md
          next-actions.md
  artifacts/
  summaries/
```

## Target selection framework

Before the first-loop workflow, apply this framework to choose a target worth the hours:

### The Graph success vs Hyperlane kill — what matters

The Graph Horizon yielded a critical in hours. Hyperlane burned days with zero yield. The difference wasn't luck — it was target architecture:

| Factor | The Graph (WIN) | Hyperlane (KILL) |
|--------|-----------------|-------------------|
| Scope | 5-6 contracting contracts | 220 contracts, multi-language |
| State machine | Protocol lifecycle (stake → tally → settle → collect) | verify/postDispatch only |
| Audit gap | New subsystem, lightly audited | 5 top-tier audits, pattern-clone remediations |
| Complexity | Custom state machine, cross-contract state inconsistency | Simple interface pattern repeated 30× |
| Language | Solidity only (fork-testable) | Solidity + Rust + CosmWasm |

### Scoring heuristic (higher = better)

1. **Narrow, dense attack surface** — 5-15 contracts that interact intimately. GMX's liquidation subsystem (8-10 contracts) > whole GMX program (248).
2. **Custom state machine** — protocol lifecycle with multi-step flows (stake→tally→settle, open→modify→liquidate→close). Avoid simple send/receive interfaces.
3. **Uneven audit coverage** — new subsystems added after the last comprehensive audit. Check "Added on" dates on Immunefi scope pages.
5. **Solidity-only** — fork-testable with Foundry. Skip multi-language programs (Rust validators, CosmWasm hooks, Go services). **Exception**: Non-EVM L1 programs with $1M+ bounties and direct-email submission (e.g., Hyperliquid) are the exception to this rule. When Jay explicitly selects such a target, treat the "Solidity-only" constraint as waived — the higher payout compensates for the harder testing environment. See `references/non-evm-l1-bug-bounty-targets.md`.
6. **Low competitive pressure** — programs with low total paid relative to max bounty and program age. Example: Olympus ($3.33M max, $261k total paid over 4 years) vs GMX ($5M max, $2.6M paid). Low total paid means fewer successful submissions = less crowded hunting ground. Check the "Total Paid" field on Immunefi program information pages.
5. **FREE + No KYC** — lower submission friction. Check Immunefi program info page for tags.

### Hard constraints (non-negotiable)

- **KYC Required** — when Jay's priority is no-KYC targets, filter these out immediately on Immunefi (Platform > KYC Not Required). They are a binary kill, not a friction factor. Even when KYC is acceptable, treat it as a strong negative that requires an exceptional bounty-to-scope ratio to overcome.
- **Paid Submissions** programs charge per submission (budget ~$50/submission). Factor into expected ROI.
- **BSC/custom chains** may have fork-testing challenges — prefer Ethereum/Ethereum L2s.

### Subsystem hunting on broad programs

When a high-bounty program has 50+ contracts (GMX, Sky, Lido), do NOT audit the whole scope. Zoom into ONE dense subsystem:

| Program | Subsystem | Why |
|---------|-----------|-----|
| GMX | Liquidation + Oracle | Margin engine, price deviation triggers, ADL — classic state machine |
| GMX | Fee Engine | Multiple fee types with rounding, rebates, referrals |
| Sky | Governance relay | New contracts (2025 additions), multi-contract governance flow |
| Lido | Withdrawal queue | Queue lifecycle, NFT minting, request finalization |

Pick the subsystem with the richest state machine and weakest audit coverage, then deep-dive only those contracts.

### Program discovery on Immunefi

To find programs matching the framework, use the batch curl technique in `references/immunefi-program-discovery.md` — it scrapes program slugs to identify Free/Paid, KYC, and bounty limits without manual browsing.

To extract full scope asset lists from any Immunefi program page, use the browser console technique in `references/immunefi-scope-extraction.md`.

### Non-Immunefi program scoping

When a program uses its own submission flow (not Immunefi/Sherlock/Cantina), the scoping technique changes. Immunefi's structured pages don't exist — instead, scope is spread across official program pages, security hub meta-indexes, per-repo SECURITY.md files, and GitHub READMEs.

**Scoping sequence for direct-submission programs:**

1. **Find the official program page** — usually on the project's main site (e.g., `parity.io/bug-bounty`). Read it with browser_navigate for: covered assets, excluded assets, reward structure, submission instructions.
2. **Check for a Security Hub** — many ecosystems have a meta-page listing ALL bounty programs with per-program details (e.g., `security.parity.io/bug-bounties`). Use this to discover sub-programs you might miss (bridges, parachains, extension repos).
3. **For each candidate repo, verify bounty eligibility via SECURITY.md** — `curl -s https://raw.githubusercontent.com/<org>/<repo>/main/SECURITY.md`. This file tells you: (a) whether the repo is covered by a bounty, (b) the submission method (form, email, PGP), (c) any explicit "not in production / no bounty" disclaimers. **Pitfall: contract code exists in the repo ≠ bounty coverage.** Snowbridge has a full `contracts/` directory of Solidity but SECURITY.md says "NOT RECOMMENDED TO USE IN PRODUCTION… has not been reviewed for security… The code is likely insecure" — no bounty, not eligible.
4. **Gauge repo feasibility with GitHub API** — `curl -s https://api.github.com/repos/<org>/<repo> | jq '{size, stargazers_count, language}'`. The `size` field is KB — repos >300MB are infeasible for full audit; repos <100MB are manageable. Use this BEFORE cloning to avoid downloading dead ends.
5. **Cross-reference language against tooling** — many ecosystems span multiple languages (Rust runtime + TypeScript UI + Solidity bridges). Verify the attack surface is in a language you can audit with your toolchain. Polkadot core is Rust/Substrate → no Foundry. Polkadot-JS is TypeScript → no Solidity tooling. EVM parachains (Moonbeam) ARE Solidity but may be on Immunefi with their own rules.

**Direct submission program quick-reference:**

| Program | Submission | Cooldown | Language | Notes |
|---------|-----------|----------|----------|-------|
| Parity (Polkadot/Kusama) | Form: security-submission.parity.io | None | Rust, TypeScript | Excludes parachains, Snowbridge, Hyperbridge |
| Web3 Foundation | Email: security-report@web3.foundation | None | Varies | Broader ecosystem services |
| Hyperliquid | Email (direct) | None | Custom L1 (Go) | Non-EVM, no Immunefi — see `references/non-evm-l1-bug-bounty-targets.md` |

When scoping a non-Immunefi program, save all findings to the vault's `scope/` directory with per-program markdown files. See `references/polkadot-ecosystem-scoping.md` for a full session example including the SECURITY.md dead-end pattern and repo-size estimation.

### Browser extension / TypeScript targets

The vault structure and workflow apply identically to **browser extension** targets (TypeScript/JavaScript) — the difference is tools, not methodology. Use the same scope → attack-surface → hypotheses → candidates → report-gate pipeline. Skip Foundry/Slither/Echidna forks entirely; substitute source-code review (read_file + grep), manifest analysis, and postMessage bridge enumeration.

Target classes: Polkadot-JS Extension, MetaMask, MetaMask Snaps, Phantom, Rabby, Keplr, or any wallet extension with a dApp postMessage bridge.

**Proven attack surfaces (from completed Polkadot-JS audit)**:
1. **Deterministic postMessage bridge prefix** (CRITICAL) — prefix is `blake2AsHex(manifest.json)` from public repo; any attacker computes it and spoofs messages. Trace: webpack config → defaults.ts → content.ts → PostMessageProvider.ts → Tabs.ts.
2. **Blind raw bytes signing** (HIGH) — `signRaw()` renders arbitrary hex as "Sign message" with no tx decoding. Trace: RequestBytesSign → Bytes.tsx → Signing/index.tsx.
3. **Content script on ALL URLs** (`*://*/*`) — every website can talk to bridge.
4. **`web_accessible_resources` exposed to wildcard** — page script loadable from any origin.
5. **Unauthenticated message paths** — `pub(ping)` and `pub(phishing.redirectIfDenied)` bypass auth in Tabs.ts.
6. **CSP w/ `wasm-unsafe-eval`** — may enable code execution attacks.
7. **Passive postMessage eavesdropping** (HIGH) — `content.ts` broadcasts all background responses with `window.postMessage(data, '*')`. The `'*'` target origin means ANY script on an authorized dApp page (XSS, compromised dependency, ad network, malicious extension) can silently intercept all extension traffic — accounts, signed transactions, metadata — without any prefix knowledge. The `MESSAGE_ORIGIN_CONTENT` filter only applies inside the extension's own `page.js` listener; external scripts see everything. Distinct from C1 (active spoofing requiring prefix computation) — random prefix hardening does NOT protect against this.

**Limitation**: browser extensions cannot be installed by the agent. Live testing (manual reproduction, screenshots, DevTools interaction) requires the user to install the extension and possibly enable developer mode. The agent can audit source code, generate PoC reproduction steps (attacker HTML pages, phishing flow descriptions), and draft reports — but the user must perform browser-side verification. Note this gap explicitly in candidate leads.

**Deliverable pattern**: Reports are Markdown files (not Immunefi JSON) with structured sections: Summary, Technical Analysis (file:line), Attack Scenario, Impact, PoC (reproduction steps), Remediation, Confidence. Save to `C:\Users\jromb\Desktop\BB\<target>\` for Jay to submit manually via the program's own submission form (Parity → security-submission.parity.io, Web3 Foundation → email, etc.).

**Parity-specific submission logistics**: See `references/parity-submission-form-guide.md` for the Asana form field-by-field template, pre-submission eligibility checklist, live-PoC requirement (hard gate), duplicate search queries, and post-submission follow-up expectations.

See `references/browser-extension-security-audit.md` for the full technique including attack surface enumeration order, hypothesis class table, prefix computation fallback (Python hashlib.blake2b), and the complete Polkadot-JS Extension session recipe with both C1 and C2 findings.

## First-loop workflow

1. Apply the target selection framework above to pick one target (or one subsystem within a broad target).
2. Confirm bounty scope manually and save it to `targets/<target>/scope.md`.
2a. **MANDATORY DUPLICATE GATE**: BEFORE cloning, deep code review, or any tooling, check whether this target is already hunted out. Run (in order): (a) platform-specific search — Immunefi: list reports filtered by program/severity, Cantina/Sherlock: scan contest findings and known issues, HackenProof: use MCP `list_reports`; (b) fix-version archaeology — `git log --grep="CVE\|fix\|patch\|bounty\|finding" -- <contract-dir>` on the target repo (can run without a local clone via GitHub API); (c) concept search — for each vulnerability class you'd hunt (reentrancy, access control, signature replay, rounding, etc.), search the platform's report database. **KILL if**: the program has 200+ findings, 2+ weeks old, AND your vulnerability class has already produced reports (see safety rule #6). For Cantina specifically, see `references/cantina-duplicate-detection.md`. Document the duplicate search results in `targets/<target>/duplicate-check.md`.
3. **Audit-first filter**: Find and read all existing audit reports. Check in order: (a) the repo (often in `audits/` or linked from README), (b) the project's docs site — many projects list audits at `docs.<project>.xyz/docs/resources/audits` even when GitHub has no `audits/` directory, (c) Cantina, Code4rena, Sherlock, Spearbit, ChainSecurity, Trail of Bits. If two+ independent top-tier audits found zero critical/high/medium findings, apply kill criterion #5 — do a fast architectural pass only to confirm, then kill. See `references/audit-discovery-patterns.md`.
4. **Compile audit study**: Use the pipeline in `references/audit-pdf-extraction-compilation.md`. Produce `targets/<target>/audit-study.md`.
5. Clone the target repo locally.
6. **Audit gap analysis via git tags**: Find latest audit tag, run `git diff <audit-tag>..HEAD -- contracts/`, categorize every changed file as NEW/REFACTORED/UNCHANGED. See `references/audit-gap-git-tag-analysis.md`.
7. **Architecture map (language-conditional)**:
    - **Solidity targets (default)**: Run `surya describe <target>/contracts/**/*.sol` for function-level inventory, `surya inheritance <target>/contracts/**/*.sol` for inheritance digraph, and `surya graph <target>/contracts/**/*.sol` for call-graph DOT output. Combine with manual core-flow mapping. Mark audit status inline. Save to `targets/<target>/architecture.md`.
    - **TypeScript/Python/Go/Rust/JS targets**: Run `gitnexus index-repo <target-dir>` to build the knowledge graph, then query with `gitnexus query "<question>"` for codebase-aware exploration. GitNexus has NO Solidity tree-sitter grammar — do not use it for `.sol` targets. See `references/gitnexus-codebase-graph-analysis.md` in the private repo.
    - For either path, Surya/GitNexus output reveals patterns individual file reads miss — cross-contract call chains, unprotected external entrypoints, and inheritance complexity clusters.
7a. **Storage layout analysis (proxy/upgradeable targets)**: If the target uses upgradeable contracts (UUPS, Transparent Proxy, Beacon Proxy), run `sol2uml storage <contract> -c <ContractName> -o storage.svg` for each implementation. For upgrade diffs, run `sol2uml diff <old.sol> <new.sol> -c <OldContract> -c <NewContract> -o diff.svg` to visualize storage slot collisions across upgrades — one of the most productive bug classes on Immunefi. Document any slot collisions or layout changes in `architecture.md`.
8. Create a run folder.
9. **12-agent parallel scanner (solidity-auditor)**: Load the `solidity-auditor` skill and run the full 12-agent wave-based scan against the target. This is the ONLY automated scanner in the workflow — pashov_xray, pashov_solidity_auditor, and darknavy_contract_auditor are retired. Execution: 4 waves × 3 agents via `delegate_task(tasks=[...])`, run serially per wave. If any agent times out, re-spawn it immediately in a solo `delegate_task(goal=...)` before the next wave. See "solidity-auditor-private integration notes" below.
9a. **Persist agent outputs**: After all 12 agents complete, save each agent's findings to `runs/<run-id>/agent-N-findings.md`. These are forensic artifacts for post-audit value quantification. Lost agent = coverage gap — never silently drop it.
10. Save markdown outputs under `skill-outputs/`.
11. Normalize outputs into JSON with fields for contract/function/root cause/impact/scope/evidence/duplicate status.
12. Deduplicate by contract, function, impact path, and root cause.
13. Rank leads by likely bounty relevance, severity, scope fit, and local testability.
14. Pick only the top lead for initial validation. Use the right tool for the vulnerability class:
    - **Invariant violations, lifecycle state bugs, rounding errors**: Halmos symbolic testing (`halmos --function <invariant> --loop <N>`)
    - **Reentrancy, arbitrary calls, fuzzable invariants**: Echidna/Medusa property-based fuzzing
    - **Storage collisions, upgrade gaps**: sol2uml diff + manual review
    - **Access control, modifier bypass, guard gaps**: manual review with Surya call-graph + Foundry unit test
    - **All other**: standard Foundry test/script
15. If the lead survives validation, build the complete Foundry PoC (Script for Immunefi, any compiling format for Cantina).
16. Run the PoC, capture the exact test log as a verifiable artifact (`forge script ... -vvvv > poc-output.log`).
17. Draft the full report: description, impact, root cause, attack path, remediation, PoC output, claim-by-claim source verification table.
18. Run pre-submission hardening (strip AI attribution, internal paths, verify every claim against source lines).
19. Produce the complete submission-ready report package:
    - Report text (markdown)
    - PoC gist URL (created via `gh gist create`)
    - PoC output log
    - Verification table
    - Confidence score
20. Package all artifacts in the run folder, write a summary for Jay, and highlight exactly what Jay needs to do to submit (which platform, which program, paste report here, upload gist there).
21. Stop — Jay takes it from here for platform submission.

### Autonomous continuation directive

When Jay explicitly instructs self-directed autonomous hunting — "continue working until you either hit a complete dead end and have exhausted all your options or you find a suitable confirmed bug that we can report on. At that point stop and notify me" — skip the review stop and continue through the FULL pipeline:

- **If the first finding matches the payout tier** (severity is covered by the program for that asset type): build the complete PoC, draft the full report, run hardening, create the PoC gist, produce the complete submission-ready report package, and notify Jay with exactly what to do to submit.
- **If the first finding does NOT match the payout tier**: do NOT draft a report. Instead, run an exhaustive sweep of ALL remaining in-scope contracts looking specifically for the covered severity class. Read every contract, build a verdict table (contract | lines | verdict), and only stop when every contract is covered or a qualifying bug is found. See `references/celer-exhaustive-sweep-kill.md` for the full recipe.
- **If the sweep exhausts all contracts with no qualifying bug**: notify Jay with the verdict table and recommend pivoting to a new target.

In autonomous mode, do NOT submit any report without explicit Jay approval. The stop condition is "produce the complete report package ready for Jay to submit" — not just "notify Jay." Hermes does all the work; Jay does the final click.

## Response format for Jay

Keep responses concise and action-oriented. Prioritize:

1. **Next single action**
2. **Evidence exists** (verifiable artifacts: PoC log, test output, on-chain data)
3. **Still unproven**
4. **Kill / ignore**
5. **Submit-ready** — complete report package produced, ready for Jay to submit on [platform]

Avoid long theory dumps unless Jay asks for them. When creating or updating local workflow artifacts, summarize paths and verification only.

## Model pecking-order setup

Keep the primary Hermes model on the strongest available model for orchestration and review. Use LM Studio/local models for narrow, cheap tasks only until quality and context limits are proven.

Preferred safe pattern:

```bash
cd /home/jromb/hermes
python hermes_local.py lm-extract --target <target> --run <run-id>
python hermes_local.py rank --target <target> --run <run-id>
python hermes_local.py summarize --target <target> --run <run-id>
```

Only wire LM Studio into full Hermes delegation/fallback after all of these are true:

1. Hermes can reach LM Studio's `/v1/models` endpoint from the environment where Hermes runs.
2. The served model id is known exactly, for example `qwen/qwen3.5-9b`.
3. The served model advertises enough context for Hermes delegation; if it exposes only a small context window such as 4096 tokens, do **not** use it as the `delegate_task` backend.
4. A one-shot Hermes smoke test succeeds against the local endpoint.

If LM Studio runs on Windows and Hermes runs in WSL, direct `http://127.0.0.1:1234/v1` access may fail. Use Windows local-network serving, the Windows host IP, or the WSL proxy pattern documented in `web3-bug-bounty-control-tower/references/lm-studio-wsl-proxy.md`.

Example config only after the context/reachability checks pass:

```bash
# Fallback provider: lets Hermes try local LM Studio when the primary provider fails.
hermes config set fallback_providers '[{"provider":"custom:lmstudio","model":"<LM_STUDIO_MODEL_ID>","base_url":"http://<reachable-lm-studio-host>:1234/v1","api_key":"lm-studio","api_mode":"chat_completions"}]'

# Delegation provider: sends grunt subagents to the local model.
hermes config set delegation.provider custom:lmstudio
hermes config set delegation.base_url http://<reachable-lm-studio-host>:1234/v1
hermes config set delegation.api_key lm-studio
hermes config set delegation.model '<LM_STUDIO_MODEL_ID>'
hermes config set delegation.api_mode chat_completions

# Smoke test the fallback endpoint through Hermes itself.
hermes chat -q 'Reply exactly: local-fallback-ok' --provider custom:lmstudio --model '<LM_STUDIO_MODEL_ID>' -Q --toolsets file
```

Restart Hermes / gateway after config changes. Use local models for extraction, normalization, summaries, and hypothesis expansion; keep frontier/OpenAI models as the bug-significance judge whenever available.

## Targeted access-control inventory

When Jay asks for a narrow review of `public`/`external` state-changing functions, missing auth modifiers, or non-admin callable surfaces, do not default to the full broad audit loop. Use a fast access-control inventory:

1. Enumerate only the requested roots and exclusions.
2. List non-`view`/non-`pure` public/external functions, including inherited callable entrypoints.
3. Treat missing modifiers as leads and reread the implementation for internal auth or constraints.
4. Distinguish intentional permissionless protocol calls from exploitable non-admin mutation.
5. Return the requested table shape and a short follow-up list of truly meaningful unauthenticated surfaces.

See `references/targeted-access-control-inventory.md` for the detailed checklist and Hyperlane hooks/ISMs classification examples.

## Lead JSON shape

A normalized finding should include at least:

```json
{
  "id": "source-tool-n",
  "source_tool": "solidity_auditor_agent",
  "title": "short lead title",
  "contract": null,
  "function": null,
  "root_cause": null,
  "impact": null,
  "scope_status": "unverified",
  "evidence_status": "none",
  "duplicate_status": "unchecked",
  "suggested_local_test": null,
  "raw_excerpt": "source markdown excerpt"
}
```

## Ranking heuristics

Increase priority for:

- clear in-scope asset and impact;
- loss of funds, theft, insolvency, unauthorized access, broken accounting, oracle manipulation, invariant violation;
- direct local test path;
- concrete function/contract/root cause;
- multiple independent tools converging on the same issue;
- lifecycle/state-machine bugs where a mitigation only applies in the initial state but stops applying after normal user flows such as stake → unstake → cooldown → withdraw → re-enter.

## Hunter tactics: lifecycle and zero-state review

A useful real-world bug-hunting pattern is to avoid stopping at the apparent "fix" or mitigation. Trace the full lifecycle and ask when the mitigation turns off or becomes stale.

Apply this as a lead-generation lens:

1. Read the whole lifecycle, not only the happy path.
2. When a contract has a defense, ask exactly when it starts, stops, resets, or is bypassed by state transitions.
3. Treat zero-state transitions as normal market scenarios, not fake edge cases:
   - first user / last user;
   - everyone exits, then someone re-enters;
   - supply > 0 → supply == 0 → supply > 0;
   - empty vault with residual value, dust, fees, yield, rewards, or stale accounting;
   - stake → unstake → cooldown → withdraw → what remains after exits.
4. Read docs and tests because they reveal what the protocol assumes is safe.
5. Convert weird edge cases into realistic sequences before spending validation time.

This tactic only generates hypotheses. Still require scope fit, local reproducible evidence, and duplicate/audit checks before escalation.

## Target-level kill decision

When an entire target/repo yields no HIGH/MEDIUM findings after thorough review, kill it fast. Do not spend extra cycles "trying one more thing." The user explicitly wants to know when a target is "rather hardy and unlikely to yield vulns."

### Kill criteria (any one triggers a kill)

1. **All value paths are auth-gated** — every `external`/`public` function that moves value has an `auth`/`onlyOwner`/`onlyRole` modifier. Auth compromise is scope-excluded on most programs.
2. **Reference implementation wrapper** — the target is a thin wrapper around a well-audited library (LayerZero OApp, OpenZeppelin, Solmate). The attack surface is governance config, not contract logic.
3. **Governance trust is the only risk** — the only arguable finding is "if governance is compromised, X happens." Governance compromise is scope-excluded.
4. **Clean test suite with edge case coverage** — tests cover reentrancy, access control, overflow, and lifecycle states. No gaps surfaced.
5. **Double-audited with zero high/medium findings** — two or more independent top-tier audit firms (Cantina, ChainSecurity, Spearbit, Trail of Bits, etc.) found zero critical/high/medium issues. All resolved findings were Low/Informational. When this signal fires, skip deep code review entirely — do a fast architectural pass to confirm the audit assessment, then kill.
6. **Post-remediation, pattern-clone codebase** — the target had multiple high-severity findings in prior audits but ALL were remediated. The "new" or "unaudited" contracts (identified via audit-gap git-tag analysis) use the exact same base classes, auth patterns, and invariants as the audited contracts. This means the audit firms already stress-tested the attack-surface topology, and the new code is just recomposition, not novel logic. Deep-dive the top 2-3 candidates; if all come back KILL or LOW SIGNAL, kill the target. Do not audit all 15+ "new" contracts individually — they're pattern-clones. See `references/hyperlane-post-remediation-kill.md` for the session recipe (220 contracts → 37 changed → 3 deep-dived → kill).

### Kill documentation pattern

When killing a target, update the run's `findings.md` with a structured entry:

```markdown
## Finding #N: <target-name> — Full Review [NO HIGH/MEDIUM FINDINGS]

**Status:** ✅ REVIEWED — NOT A VIABLE TARGET

### Contracts Reviewed

| Contract | Language | LOC | Assessment |
|----------|----------|-----|------------|
| ...      | ...      | ... | ...        |

### Why Nothing Qualifies

- reason 1
- reason 2

**Conclusion: clear statement that no report will come from this target.**
```

This preserves the evidence that you did the work without wasting cycles on report drafting.

### Signal detection: "this target is hardy"

Red flags that appear early in review and should trigger a kill decision by the 20-minute mark:

- Only 3-5 contracts, all thin wrappers around known libraries
- README says "based on LayerZero reference implementation" or similar
- Source files have audit annotations or are clearly auto-generated from a standard template
- The only public functions are `send()`/`receive()` with peer validation
- All novel logic is in admin-only config setters

When these signals cluster, do a fast pass (read all contracts, note architecture, check for auth bypass) and if nothing surfaces, kill it. Do not spend 2 hours looking for a needle in a haystack that doesn't exist.

## Hunter tactics: config-key discrepancy analysis (margin/liquidation engines)

Margin protocols, perpetuals, and lending markets often have separately-governed config parameters that should be consistent but aren't enforced to be so. The pattern: the same logical quantity (e.g., "max negative price impact") uses different config keys for the validation/check path vs the execution path. If governance sets them differently, a position can pass the liquidation health check under one assumption but receive different execution treatment.

### Technique

1. Map every governance-configurable parameter in the subsystem (DataStore keys, `setUint` calls, Config.sol entries).
2. Identify parameters used in check/validation contexts vs execution contexts.
3. Look for pairs where the same logical quantity has different config keys for different stages.
4. Verify they're forced to be consistent (single shared key, or a require enforcing equality).
5. If they diverge, determine direction: does the check overestimate or underestimate relative to execution?

### Concrete example: GMX liquidation impact factor mismatch

`MAX_POSITION_IMPACT_FACTOR_FOR_LIQUIDATIONS` (liquidation health check) vs `MAX_POSITION_IMPACT_FACTOR`(negative) (actual decrease execution) — two separate keys, no enforced consistency. See `references/gmx-liquidation-config-key-discrepancy.md` for the full session recipe including the discrepancy direction analysis, how to verify on-chain, and why this cross-cuts the "impact factor" vs "liquidation factor" naming convention.

This technique only generates hypotheses. Still require scope fit, local reproducible evidence, and on-chain parameter verification before escalation.

**Pitfall — direction matters:** A config-key discrepancy is a TWO-WAY door. The code tells you the keys CAN diverge; only on-chain data tells you WHETHER they do and in WHICH direction. The original GMX hypothesis (L > E → false liquidations) was correct reasoning but WRONG on-chain reality (L=0 < E=0.5–1.5% → harder liquidations, intentional conservative design). Always make the 2-minute `cast call` to verify direction before drafting any report. See `references/gmx-liquidation-config-key-discrepancy.md` for the corrected query commands.

## Hunter tactics: deploy-vs-init analysis (Maker/Sky pattern)

Maker/Sky and similar DAO-governed protocols commonly split contract setup into two phases:

1. **Deploy phase**: contracts are created with minimal/zero state (`deployCappedOsm()` creates the wrapper but does NOT set `cap`)
2. **Init phase**: a separate governance spell (often in a different file) sets state variables (`CappedOsmLike(cappedOsm).file("cap", cap)`)

This split creates a specific attack surface class: **if the init step is delayed, omitted, or fails independently of the deploy, critical state variables remain at their default-zero values.** Additionally, even after initialization, setter functions (`file()`) may accept dangerous values (like 0) if they lack lower-bound validation.

### Audit technique

1. Find the deploy script (usually `deploy/` directory) — trace which state variables it sets
2. Find the init script — trace which state variables it sets
3. Identify every variable set ONLY in init (not deployed with a safe default or sentinel value like `type(uint256).max`)
4. For each such variable, determine what happens if it stays at its default (usually `0`) — e.g., `cap = 0` in a CappedOsmWrapper → oracle returns 0 → every urn underwater → mass liquidations
5. Check whether the setter function (`file()`) has lower-bound validation — can auth set it back to the dangerous default later?

### Concrete example from Sky

`LockstakeCappedOsmWrapper.sol` declares `uint256 public cap;` (defaults to 0). `LockstakeDeploy.deployCappedOsm()` deploys but does not set cap. `LockstakeInit.sol` calls `file("cap", cap)` separately. The `file()` setter has no `require(data > 0)` — auth can set cap back to 0 at any time, zeroing the oracle and triggering mass liquidations.

This technique only generates hypotheses. Still require scope fit, local reproducible evidence, and duplicate/audit checks before escalation.

## Hunter tactics: missing modifier consistency check (guard/auth bypass)

When a contract implements a security mechanism (guard multi-sig, auth check, validation, rate limit) on MOST but not ALL functions in a class, the missing ones are bugs — not intentional design. This is especially deadly in post-audit security additions where the pattern was added to existing functions but new functions were missed.

### Technique

1. Identify a security modifier/check pattern that repeats across multiple functions (e.g., `if (!relaxed)` guard checks, `onlyRole(MINTER)`, `nonReentrant`).
2. Count: how many functions in the class use it? How many don't?
3. For each function WITHOUT the check, determine: can it produce harm that the check was designed to prevent?
4. If 9+/10 functions have the check and 1-2 don't, the missing ones are almost certainly oversights — prioritize them highest.

### Concrete example: Celer GuardedGovernor

Celer's `GuardedGovernor.sol` has 13 `onlyGovernor` external functions. 11 have `if (!relaxed)` guard checks requiring multi-sig approval for sensitive changes. 2 functions (`setNativeTokenTransferGas`, `setMinimalMaxSlippage`) were MISSED — no guard check. A single compromised governor can set native token transfer gas to 1, bricking all native token operations (High severity). See `references/celer-guard-bypass-session.md` for the full session recipe including Hardhat PoC pattern.

This technique only generates hypotheses. Still require scope fit, local reproducible evidence, and duplicate/audit checks before escalation.

## Hunter tactics: asymmetric decentralization check (governance quorum bypass via state drift)

When a governance/staking system enforces a decentralization check (no single validator > N% of total stake) on some code paths but not others, the asymmetry creates a quorum bypass. The system appears safe at each individual action but degrades over time as validators exit, leave, or are slashed — the decentralization guard only checked the conditions at join time.

### Technique

1. Identify the decentralization/decentralization check function (e.g., `_decentralizationCheck()`, `_verifyDecentralization()`, `_checkValidatorDistribution()`).
2. Map every call site: search for the function name across the repo. List every function that calls it.
3. Map every UNGUARDED downward path: `unbond()`, `undelegate()`, `_setUnbondingValidator()`, slash handlers, validator exit, delegation withdrawal.
4. Check whether any of these unguarded paths can reduce the bonded set enough that a single validator now exceeds the quorum threshold.
5. If the governance voting system computes quorum from the **current** bonded set (not a proposal-time snapshot), the bypass is confirmed: an attacker holding <1/3 can wait for others to exit, then pass proposals unilaterally.

**The key pair of conditions:**
- **Asymmetric guard**: `_decentralizationCheck()` fires only on `bond`/`delegate`/`increaseValidatorPower` (upward), never on `unbond`/`undelegate`/`_setUnbondingValidator`/slash (downward)
- **Current-state quorum**: proposal confirmation computes `2/3 * currentBondedTokens`, not `2/3 * bondedTokensAtProposalTime`

Either alone is not exploitable. Both together = Critical governance takeover.

### Concrete example: Celer Staking + Govern

Celer's `Staking.sol` calls `_decentralizationCheck()` in `bondValidator()`, `bondAddValidator()`, `delegate()`, and `_increaseValidatorPower()` — all upward paths. It is NEVER called in `_setUnbondingValidator()`, `undelegate()`, or slash handlers. Combined with `Govern.confirmParamProposal()` computing quorum from `getTotalBonded()` (current state), an attacker with 32% (<1/3) confirms proposals alone after other 68% exit. See `references/celer-staking-quorum-bypass-poc.md` for the full validated PoC.

This technique only generates hypotheses. Still require scope fit, local reproducible evidence, and duplicate/audit checks before escalation.

## Hunter tactics: knowledge-graph codebase analysis (multi-file targets)

For TypeScript/Python/Go/Rust targets with >100 files, a knowledge-graph codebase analyzer like GitNexus provides structural queries that grep physically cannot — find every API route without auth middleware, trace all callers of a sensitive function, compute blast radius of a security check. The graph is precomputed from ASTs, so "where does untrusted data reach this sink?" is a single query instead of 30 minutes of manual tracing. See `references/gitnexus-codebase-graph-analysis.md` for evaluation, installation, CLI patterns, Cypher queries, license constraints, and integration notes.

Only generates hypotheses — still require scope fit, local evidence, and duplicate checks.

## Hunter tactics: cross-component integration seams (post-audit projects)

When a project has been heavily audited by multiple firms but every audit was scoped to a single subsystem in isolation, do NOT treat it as a kill signal. The highest-value attack surface is the interaction BETWEEN subsystems — the seams where one audited component calls another through interfaces, shared state, or token flows. Neither auditor examined the cross-component invariants.

### Technique

1. Map every subsystem and its auditor from the repo's `audit/` directories — read the `README.md` inside each subdirectory to get scope lists and audit-firm names all at once.
2. Build a quick table: subsystem name, LOC, firm, date, and whether it was audited in isolation.
3. For each pair of subsystems that interact (A → B), trace the exact call paths, shared state variables, and token/collateral flows.
4. Ask: could a state change in A create an unexpected precondition in B that neither single-subsystem auditor considered?
5. Focus especially on: liquidity/collateral flowing between subsystems, delegate/vote/approve patterns crossing boundaries, lifecycle state machines where one subsystem's phase transition affects another's assumptions, and shared token representations where the same asset plays different roles in different subsystems.

### Concrete example: Olympus

Olympus has 10+ firm audits, but each was scoped to a single subsystem (Cooler V2 by Electisec, CCIP Bridge by yAudit, Convertible Deposits by yAudit). Three seams were identified:
- **MonoCooler ↔ DLGTE**: liquidation calls `rescindDelegations` — what if partial rescinds leave a position between origination LTV and liquidation LTV? Dead-zone position that is unborrowable AND unliquidatable.
- **CCIP Bridge ↔ MINTR**: `BurnMintTokenPool` mints on non-canonical chains; `LockReleaseTokenPool` caps at custodied OHM on mainnet — does the cross-chain mint asymmetry break the cap invariant?
- **Convertible Deposits ↔ MonoCooler**: both use gOHM — CD receipt tokens as deposits, MonoCooler as collateral. Can the same gOHM serve both roles simultaneously?

See `references/olympus-cross-component-analysis.md` for the full session recipe including the audit-README scanning technique and subsystem-seam table.

This technique only generates hypotheses. Still require scope fit, local reproducible evidence, and duplicate/audit checks before escalation.

Decrease priority for:

- pure AI speculation;
- gas-only, informational, admin-centralization, or best-practice findings unless explicitly bounty-eligible;
- out-of-scope assets or impacts;
- vague claims without a testable path;
- known issues or likely duplicates.

## Validation gates

Before escalation, every candidate should answer:

1. Which bounty program and exact asset is in scope?
2. Which exact deployed component/address is affected, on which chain id/network, and does that exact deployment appear in scope?
3. Which exact impact category is in scope?
4. What local test proves the issue?
5. What would make the test fail on vulnerable code and pass on fixed code?
6. Is the issue already known, audited, disclosed, or duplicate?
7. What assumptions are still unproven?

### Deployed-address / testnet-only gate

Do this gate before report drafting or extended PoC polishing. A local PoC against a source component is not enough: map the exact vulnerable component to a deployed in-scope address and chain. If the component validated by the PoC appears only on a testnet or out-of-scope deployment, preserve the evidence but park the lead instead of continuing report prep.

Use a clear status label such as:

```text
parked_deployment_scope_gate_failed_testnet_only_component
```

When this happens, update `ranked-leads.json`, `summary.md`, and `next-actions.md` so stale `escalate` labels do not keep the dead lead alive. Then pick the next exact mainnet in-scope target and start a new deployed-address/scope/risky-flow loop.

For The Graph Horizon payments specifically, after parking RAM/RecurringCollector as testnet-only, pivot to the Arbitrum One `GraphPayments` + `PaymentsEscrow` pair and use `references/thegraph-mainnet-payments-risky-flow.md` to avoid re-chasing already-parked escrow lifecycle behavior.

## First-PoC triage pattern

When the first local PoC demonstrates surprising behavior, do **not** immediately treat it as a candidate report. Run this cheap triage loop:

1. Save the PoC and exact test log as evidence artifacts.
2. Search relevant public audits/known-issues for the behavior, matching both contract/function names and lifecycle terms.
3. If the audit describes the same behavior as known, intended, or an off-chain monitoring responsibility, mark the base behavior `parked`, not `reportable`.
4. Look for a **distinct mitigation/escape-hatch failure** that turns known behavior into a new impact path, e.g. emergency removal, force-cancel, deauthorization, pause, migration, final withdrawal, or zero-state re-entry.
5. Escalate only if the distinct path survives local proof and duplicate review; otherwise kill cheaply.

For an example session recipe, see `references/thegraph-first-local-flow.md`.

## Emergency / escape-hatch PoC ladder

For leads involving `forceRemove`, emergency removal, deauthorization, pausing, migration, final withdrawal, or other escape hatches, separate **state behavior** from **bounty impact**:

1. First prove what state changes and what remains alive with a cheap unit/lifecycle PoC.
2. Read local docs, interfaces, NatSpec, tests, and audit notes for the intended semantics of the escape hatch before labeling behavior as a bug. Distinguish "contain/remove a bad component" from narrower semantics like "only use when the component is permanently unresponsive."
3. Test the companion/runbook action, such as role revocation, collector deauthorization, pause/unpause, or forced removal.
4. Replace mocks with the real execution path before escalating, especially payment/transfer/authorization paths.
5. If real contracts have immutable dependency addresses that create circular deployment-order problems, use Foundry address prediction (`vm.computeCreateAddress(deployer, nonce)`) to precompute proxy/implementation addresses and deploy in a realistic order.
6. Add a privilege-boundary test before report drafting: after any privileged emergency cleanup/runbook actions are complete, stop using privileged callers and verify whether a normal/unprivileged or already-authorized actor can still trigger the harmful action through stale state.
7. Run the bounty scope gate explicitly for emergency/admin-sequence PoCs. Many programs exclude impacts requiring privileged addresses; keep the lead alive only if the harmful post-cleanup action is separable from privileged misuse and maps to an in-scope direct impact.
8. Kill or park if the only result is an operational footgun, centralization/admin-risk scenario, or surprising-but-intended state behavior.
9. Escalate only if the real path proves an in-scope harmful action still succeeds after the intended emergency mitigation.

See `references/recurring-agreement-manager-force-remove.md` for a concrete RAM/collector example, and `references/thegraph-ram-force-remove-pause-unpause.md` for the pause/unpause + Immunefi privilege-gate refinement.

## Pre-submission hardening

After a report draft exists and the PoC passes locally, run this hardening pass BEFORE any Immunefi submission. Full methodology in `references/immunefi-report-hardening.md`.

The most important gate is **Step 5 — Claim-by-Claim Source Verification**: extract every assertion from the report, map each to exact source lines, and build a verification table. Jay expects this — unverified claims risk hallucinated bugs and Immunefi spam flags. Only proceed to final confidence scoring after every claim is confirmed.

### Immunefi PoC format requirements (apply BEFORE writing the PoC)

Immunefi's PoC Guidelines and Rules explicitly state:

1. **No unit test PoCs will be accepted.** Must be a Foundry **Script**, not a Test.
2. **Should always be made by forking the mainnet** — interact with deployed contracts, read state from the chain, execute exploit locally.
3. PoC must include **clear print statements/comments** detailing each step.
4. PoC must **show funds at risk** and list dependencies/config.
5. **Do not test on testnet/mainnet.**

In practice: extend `forge-std/Script.sol` (not `Test.sol`), use `function run() external` (not `function test_*()`), fork mainnet with `vm.createSelectFork()`, log each step with `console.log()`, and run with `forge script --tc ContractName --fork-url <RPC> -vvvv`.

**Reproduction contract fallback:** When the target repo's import chain is too complex to resolve (Hardhat-only, incompatible Solidity versions, circular deps, missing `node_modules/`), deploy a lightweight **Reproduction** contract on the fork that mirrors ONLY the vulnerable logic. Import minimal interfaces, deploy alongside the real contracts, and demonstrate the vulnerability by interacting with actual on-chain state. See `references/celer-staking-quorum-bypass-poc.md` for a complete example.

**Pay-to-Submit gate:** Before hardening a report for a program with the "Paid Submissions" tag, check whether the program charges a submission fee. Fee amounts are NOT publicly visible — they appear only during the logged-in submission flow. Budget $50/submission as a baseline (confirmed May 2026). The fee is non-refundable and goes to Immunefi, not the project. See `references/immunefi-submission-costs.md`.

**Secret Gist for PoC delivery**: Immunefi reporters typically deliver PoCs as secret GitHub Gists. Create one before submission:

```bash
cd <poc-dir>
gh gist create --public=false \
  -d "<Project> <Vulnerability> PoC" \
  test/<Exploit>.t.sol foundry.toml remappings.txt
```

The gist is visible only to those with the link. After report drafting, append it with `gh gist edit <hash> -a report.md`. Include the gist URL in the Immunefi report.

Minimum hardening checklist:
1. Strip ALL AI attribution — no "Hermes", "DeepSeek", "Claude", or any AI tool mention in the report
2. Strip internal file paths — no `/home/jromb/hermes/targets/...`, replace with "see attached PoC"
3. Capture `forge test -vv` output to a file
4. Add "Why prior audits missed this" section if applicable
5. Address likely triager counter-arguments in a dedicated section
6. Score confidence on the 5-factor scale (valence / PoC / impact / audit-support / clarity)
7. **Prepend the tollgate verification header** — see `references/hermes-tollgate-header.md`. This MUST appear as the first section of the report. If any gate is ❌ FAIL, the report is NOT ready for submission. If any gate is ⚠️ WARNING, flag it for Jay's attention.

## Pitfalls

- **Foundry stack-too-deep**: Functions with many local variables fail with "Stack too deep." Fix by adding `via_ir = true` in `foundry.toml`.
- **Non-ASCII in Solidity strings**: Characters like `✓`, `→`, `═══` cause "Invalid character in string literal." Replace with ASCII equivalents or use `unicode"..."` prefix (Solc >=0.8.21).
- **`vm.sign` adds EIP-191 prefix by default**: Foundry's `vm.sign(uint256, bytes32)` prepends `\x19Ethereum Signed Message:\n32` (EIP-191) before signing — it does NOT sign raw. When testing a contract that calls `ecrecover(hash, v, r, s)` on a raw hash (common in pre-EIP-712/0.4.x contracts), the address recovered by `ecrecover` will NOT match the signer passed to `vm.sign`. **Workaround**: (a) compare recovered addresses rather than signer addresses — `assertEq(recoveredFromCanonical, recoveredFromMalleated)` — since `ecrecover` output is deterministic regardless of prefix; or (b) call `ecrecover` on the test side too and compare against the contract's recovered address; or (c) compute the EIP-191-hashed digest manually and pass that to both `vm.sign` and the contract. Never assume `vm.sign(tx.signPk, hash)` followed by contract-side `ecrecover(hash, v, r, s)` will recover to `tx.signAddr` — it won't.
- **Foundry "Nothing to compile" with flat structure**: `forge build`/`forge test` expects `src/` (contracts) and `test/` (tests) subdirectories. Placing `.sol` and `.t.sol` files in the project root produces "Nothing to compile" with no other error. Always structure: `src/Contract.sol`, `test/Test.t.sol`. For existing flat POC dirs: `mkdir -p src test && mv *.sol src/ && mv *.t.sol test/`.
- **solidity-auditor agent output loss**: When the 12-agent solidity-auditor runs inside this workflow, the agent outputs are consumed during dedup and lost when the bundle dir is cleaned. Always persist `agent-N-findings.md` to the run directory before dedup. Without this, you cannot trace which lens found what or quantify the private repo's value later.
- **Auth-gating before severity classification**: Always check function modifiers before finalizing severity. Auth-gated functions (`external auth`, `onlyOwner`, `onlyRole`, etc.) downgrade findings significantly on most bounty platforms. What looks like a user-exploitable MEDIUM/HIGH becomes INFO/LOW when only governance can trigger it. Specific pattern: in Maker/Sky contracts, `free()` and `draw()` are often `external auth` — only the engine/wards can call them, and regular users withdraw through a proxy. If you find a rounding or fee-bypass issue in these functions, check the modifier before spending time on PoC development. Apply this gate BEFORE any severity label. See `references/auth-gating-severity-downgrade.md` for a concrete Sky session example.
- **Hardhat-only projects (no Foundry)**: Many bug bounty targets use Hardhat instead of Foundry. When `foundry.toml` doesn't exist, fall back to Hardhat. Key differences: (a) Build: `npx hardhat compile` instead of `forge build`. (b) Test: `npx hardhat test` (full suite) or `npx hardhat test --grep "pattern"` (single test) instead of `forge test --match-test`. (c) Tests are TypeScript (`.spec.ts`) using ethers.js + waffle/chai matchers, not Solidity (`.t.sol`) using forge-std. (d) Check `package.json` scripts for canonical commands — the project may use custom wrappers. (e) PoC tests go in existing test files using the project's own fixture/deployment helpers, not standalone Foundry test contracts. (f) Gas/parameter assertions use chai (`expect(x).to.equal(1)`, `.to.be.revertedWith(...)`) instead of forge-std assertions. (g) Install deps with `npm install` before running tests. See `references/celer-guard-bypass-session.md` for a complete Hardhat PoC example.
- **Separate Foundry PoC project (for Hardhat-only targets)**: When you want Foundry's Solidity-native tests for a Hardhat-only repo, create a separate `poc/` directory. Do NOT modify the target repo. Setup: `mkdir -p poc/src poc/test && cd poc && git init && forge install foundry-rs/forge-std`. Use `allow_paths` (not `fs_permissions`) in `foundry.toml` to reference `../repo/contracts/` and `../repo/node_modules/@openzeppelin/` — Foundry rejects external files without it. Use `via_ir = true` + `optimizer = true` when the target contract exceeds ~500 lines (stack-too-deep). Write a thin `MockERC20.sol` in `poc/src/` for token dependencies. Test files go in `poc/test/`. **IERC20 collision**: Do NOT extend `PoC.sol` — `forge-std` ships its own `IERC20` that collides with OpenZeppelin's. Extend `forge-std/Test.sol` directly instead. **Block-advancement for bond intervals**: Some staking contracts enforce minimum block gaps between validator bonds. Insert `vm.roll(block.number + 1)` between sequential `bondValidator()` calls. **Pausable state check**: OZ's `Pausable` starts unpaused — don't call `_unpause()` unless it was paused first (reverts "not paused"). See `references/celer-staking-quorum-bypass-poc.md` for a complete example including the `initializeValidator` token-balance gotcha.
- **Reproduction contract for old Solidity targets (0.4.x)**: When the target is Solidity 0.4.x (pre-0.6, pre-ABIEncoderV2) and won't compile with Foundry's 0.8.x solc, the standard separate-Foundry-project pattern doesn't apply — even extracted source fails. Create a lightweight `ReproductionX.sol` in 0.8.x that mirrors ONLY the vulnerable logic. Critical translations: `keccak256(a,b,c)` → `keccak256(abi.encodePacked(a,b,c))` (tight packing, NOT `abi.encode` which adds 32-byte padding); `function() external payable` → `receive() external payable`; strip `msg.data` references (not available in 0.8.x `receive()`); remove non-ASCII chars from string literals. `vm.sign(pk, hash)` signs raw ECDSA with no Ethereum prefix — correct for 0.4.x `ecrecover()` targets (no EIP-191). See `references/reproduction-contract-old-solidity.md` for the complete equivalence table and BitGo cross-chain-replay session recipe.
- **Severity-tier mismatch gate (BEFORE any report drafting)**: Check the program's per-asset-type severity tiers from the Immunefi page (`rewardsBody.rewards` JSON) before writing a PoC or report. A finding at a severity NOT covered for that asset type is wasted effort — even if the impact is in scope. Example: Celer covers only Critical for smart contracts, so a High finding on `GuardedGovernor` is uncovered. Before spending hours on a PoC, verify: does this program pay for this severity on this asset type? If not, either escalate to the covered tier OR move to the next lead. Also check whether escalation is structurally possible: can the harmful state become permanent? Is `renounceOwnership` callable? Can governance be permanently disabled? If all are NO, escalation is a dead end — kill immediately and move on. See `references/celer-exhaustive-sweep-kill.md` for the full session recipe.
- **GitHub Gist management (`gh gist edit --add` pitfall)**: `gh gist edit <hash> --add file` sometimes silently fails — stale content with the same filename persists alongside new content, producing a broken gist. When updating gist files, prefer **delete + recreate**: `gh gist delete <old-hash>` then `gh gist create --public -d "..." file1 file2 ...`. Also note that Gist serves all files at root level regardless of local subdirectory structure — if you upload `script/MyPoC.s.sol`, the gist shows `MyPoC.s.sol` (no `script/` prefix). Account for this flattened structure in your README.md run instructions. Always validate the gist after creation with `curl -s https://gist.githubusercontent.com/<user>/<hash>/raw/<file> | head -20` before including the URL in a report.
- **Contracts present ≠ bounty eligible (SECURITY.md verification)**: A repo can contain a full Solidity `contracts/` directory with no bounty coverage. Always check `SECURITY.md` (or `security.txt`) at the repo root before investing audit time. Look for: (a) explicit "no bounty" / "not in production" language, (b) submission method (form vs email vs PGP), (c) any version/network restrictions. This is especially common at ecosystem boundaries — bridge contracts between L1s may live in repos whose SECURITY.md says "code is insecure, not reviewed, NOT RECOMMENDED TO USE IN PRODUCTION." See `references/polkadot-ecosystem-scoping.md` for the Snowbridge session example.

## References
- [Mid-Contest PR Analysis](references/mid-contest-pr-analysis.md) — Identify already-fixed issues in active/completed contests before deep-diving
- [Cantina Duplicate Detection (MANDATORY PRE-POC GATE)](references/cantina-duplicate-detection.md) — **Read this before investing time in any Cantina PoC or report.** Step-by-step duplicate checking: fix-version archaeology, findings count assessment, concept search, audit cross-reference. Added 2026-05-30 after BitGo Finding #536 was rejected as 66th duplicate of #3.
- [Hermes Tollgate Header Template](references/hermes-tollgate-header.md) — **Mandatory header prepended to every report.** 7-gate verification table with emoji pass/fail indicators, claim verification table, and confidence score. Added 2026-05-30 at Jay's request for a pre-submission confidence artifact.
- [Solidity Security Tool Catalog](references/solidity-security-tool-catalog.md) — Curated OSS tools for Solidity analysis: code intelligence (Surya), symbolic testing (Halmos), storage diffs (sol2uml), fuzzers (Echidna/Medusa), pattern references (solcurity, weird-erc20). Pain-point-to-tool mapping and integration priority queue. Added 2026-05-30 after systematic GitHub research.

- `references/initial-control-tower-setup.md` — session-specific details from the initial local harness setup, including scaffold paths, first supported tools, and Pashov hub indexing.
- `references/immunefi-scope-extraction.md` — technique for extracting full paginated asset lists from Immunefi bounty pages using browser console: clicking "Show all", extracting table rows as JSON, and structuring into scope.md.
- `references/auth-gating-severity-downgrade.md` — concrete Sky session example of misclassifying a fee-rounding finding as MEDIUM before noticing `free()` is `external auth`; rule: always check modifiers before severity classification.
- `references/thegraph-first-local-flow.md` — first real target dry-run notes: local PoC evidence, audit duplicate/known-behavior triage, and how to mutate a parked base behavior into a distinct escape-hatch candidate.
- `references/recurring-agreement-manager-force-remove.md` — reusable PoC ladder for emergency/force-remove leads: prove lifecycle behavior, test deauthorization, then require real-path funds/authorization evidence before escalation.
- `references/thegraph-ram-force-remove-pause-unpause.md` — refined RAM escape-hatch pattern: pause/unpause real-path PoC, Foundry address-prediction wiring, Immunefi scope/privileged-action gate, and precise non-reportable escalation language.
- `references/thegraph-ram-testnet-scope-gate.md` — deployed-address/scope-gate lesson from parking a successful RAM PoC because the exact RAM/RecurringCollector components mapped only to Arbitrum Sepolia; includes the artifact/update pattern for testnet-only closure.
- `references/thegraph-mainnet-payments-risky-flow.md` — The Graph Horizon mainnet payments loop after the RAM testnet-scope park: GraphPayments/PaymentsEscrow flow map, Trust audit duplicate filters, and the next GraphTallyCollector destination/cut-binding PoC question.
- `references/typehash-unsigned-params-poc.md` — Reusable Foundry PoC pattern for EIP-712 typehash gaps: build minimal harness mirroring the vulnerable typehash, prove same signed RAV → different distributions by varying unsigned calldata params. Includes Foundry pitfalls (via_ir, non-ASCII literals, vm.sign raw signing, forge-std install). Concrete session evidence from The Graph GraphTallyCollector candidate.
- `references/unsigned-parameter-bug-vs-feature.md` — Systematic determination checklist for unsigned EIP-712 parameters: typehash audit, code-comment mirror-attack check, test-coverage analysis, prior-awareness search, naming signals, and economic incentive review. Use before committing to a report when the question is "bug or intentional design?"
- `references/solidity-auditor-private-after-action.md` — After-action review of the 0xfirefistt/solidity-auditor-private repo used on The Graph: contribution breakdown (private repo ~35%, DeepSeek ~45%, existing architecture ~20%), what went well, what could be better (agent output persistence, attribution, format enforcement, redundant re-triage), and recommended skill improvements.
- `references/foundry-fork-test-poc-pattern.md` — Reusable Foundry fork-test PoC pattern: mainnet fork via project test helpers, step-by-step attack chain verification, regression test, public RPC vs archive node gate, and unicode pitfall reminder.
- `references/solidity-false-positive-patterns.md` — EVM revert semantics (state changes roll back on revert), Solidity 0.8.x STATICCALL enforcement on `view` interfaces (blocks reentrancy through view functions), Foundry trace annotation quick reference. Triage these before PoC development.
- `references/cross-chain-layerzero-oapp-audit.md` — Cross-chain (EVM + Solana) LayerZero OApp audit technique: governance flow, token bridge flow, Solana-specific checks, why LZ reference implementations are rarely vulnerable, and kill criteria from the sky-oapp-oft session.
- `references/immunefi-program-discovery.md` — Batch-curl technique for discovering Immunefi program properties (Free/Paid, KYC, bounty, PoC, Triaged) across multiple slugs without manual browsing. Session recipe from the Hyperlane-to-GMX target search.
- `references/immunefi-listing-scan.md` — Browser-based technique for discovering NEW targets by filtering and sorting the Immunefi listing page (Platform > KYC Not Required, sort by Max Bounty DESC, scroll + console-extract). Use when you don't have candidate slugs yet. Session recipe from the Olympus discovery (May 2026).

- `references/audit-discovery-patterns.md` — Audit report discovery tactics beyond GitHub: docs-site pattern (`docs.<project>.xyz/docs/resources/audits`), specialized search, and the Hyperlane session recipe (14 reports found via docs site when GitHub returned zero).
- `references/audit-pdf-extraction-compilation.md` — Google Drive → batch pymupdf extraction → structured audit study pipeline. Covers image-based PDF detection, status classification for bounty hunting, cross-referencing with MCP platform reports, and the Obsidian vault audit-study.md format.
- `references/immunefi-page-data-extraction.md` — Extracting Next.js JSON payloads from Immunefi pages: check `impactsBody`/`knownIssues` fields before clicking dead anchor links, empty-anchor detection pattern.
- `references/audit-gap-git-tag-analysis.md` — Git-tag diff technique for mapping exactly which contracts are unaudited: find audit tags, diff against HEAD, categorize NEW/REFACTORED/UNCHANGED, prioritize unaudited surface. Hyperlane session recipe included.
- `references/hyperlane-post-remediation-kill.md` — Full Hyperlane session recipe for kill criterion #6: 220 contracts → git-tag gap analysis → 3 deep-dived → all clean → kill. Demonstrates the "post-remediation, pattern-clone codebase" signal and the subagent full-codebase non-admin-function scan technique.
- `references/contract-architecture-mapping.md` — Structured contract inheritance/relationship mapping deliverable: core flow diagram, inheritance chains, audit status tagging inline, attack surface topology across hook/ISM/fee aggregation paths.
- `references/gmx-liquidation-config-key-discrepancy.md` — Config-key discrepancy analysis technique: when the same logical quantity uses different governance keys for check vs execution paths. Includes on-chain verification result (finding invalidated — L=0, INTENTIONAL design), corrected DataStore query commands, and the pitfall of hypothesizing direction without on-chain data.
- `references/targeted-access-control-inventory.md` — Fast table-driven audit mode for public/external state-changing functions and missing-auth surfaces; includes Hyperlane hook/ISM classifications for fixed-recipient claims, dispatch-constrained hooks, subclass `_isAuthorized()` gates, and rate-limit grief review.
- `references/celer-guard-bypass-session.md` — Celer GuardedGovernor session recipe: post-audit commit hunting (commits 5e181b8/c8d7aab), missing-modifier consistency check (11/13 guarded, 2 bypassed), Hardhat PoC pattern (`.spec.ts` test added to existing suite, `npx hardhat test`), and the step-by-step discovery flow from Immunefi scope extraction through validation.
- `references/celer-exhaustive-sweep-kill.md` — Celer exhaustive sweep session recipe: High finding found but program pays Critical-only for smart contracts → escalation check (renounceOwnership blocked) → systematic sweep of all 15+ in-scope contracts → kill with verdict table. Demonstrates the severity-tier mismatch gate, autonomous continuation directive, and the exhaustive sweep technique.
- `references/celer-staking-quorum-bypass-poc.md` — Celer Staking quorum bypass session recipe: from solidity-auditor scan finding #1 through separate Foundry PoC project construction, protobuf encoding, the `initializeValidator` token-balance gotcha, and Immunefi report format. Demonstrates the full scan→verify→PoC→report pipeline for a Critical finding, including the separate-Foundry-project pattern for Hardhat-only targets.
- `references/olympus-cd-auctioneer-deep-dive.md` — Olympus session recipe for CD Auctioneer + MINTR deep-dive: disproven tick-manipulation and infinite-mint hypotheses, defensive design patterns (protocol-favorable rounding, atomic approve-mint, permissioned gates), and kill decision. Use when initial Olympus hypotheses target pricing/mint surfaces.
- `references/olympus-cross-component-analysis.md` — Olympus session recipe for the cross-component integration seams technique: audit-README scanning pattern, subsystem-auditor mapping table, and three concrete seams (MonoCooler↔DLGTE, CCIP↔MINTR, CD↔MonoCooler).
- `references/reproduction-contract-old-solidity.md` — Reproduction contract pattern for pre-0.6 Solidity targets that won't compile with Foundry: encoding equivalence table, `msg.data`/`receive()` Gotcha, `vm.sign` raw ECDSA for `ecrecover()` targets. BitGo cross-chain-replay session recipe.
- `references/bitgo-cross-chain-replay-session.md` — Full end-to-end Cantina submission run: candidate→PoC→report→hardening→tollgate→gist. Cross-chain signature replay, confidence scoring, triager counter-arguments, claim verification table, factual error caught during verification. ⚠️ **LESSON: This finding was rejected as duplicate of Finding #3 (66th duplicate).** Use as a template for report structure and hardening, but the duplicate-detection gate (`references/cantina-duplicate-detection.md`) MUST run BEFORE PoC construction.
- `references/non-evm-l1-bug-bounty-targets.md` — Guide for scoping and testing non-Immunefi, non-EVM, custom-L1 bug bounty programs with direct-email submission. Covers Hyperliquid case study (May 2026), scoping differences from Immunefi, testing paradigm (L1 client auditing vs Solidity auditing), what tools do/don't apply, and the "Solidity-only" exception rule.
- `references/polkadot-ecosystem-scoping.md` — Full session example of scoping a non-Immunefi program: SECURITY.md dead-end pattern (Snowbridge), repo-size estimation via GitHub API, cross-referencing language against toolchain, and the direct-submission program quick-reference table.
- `references/browser-extension-security-audit.md` — Technique for auditing browser extension (TypeScript) targets: manifest analysis, attack surface enumeration order, hypothesis class table, tool differences vs Solidity, and Polkadot-JS Extension session recipe.
- `references/parity-submission-form-guide.md` — Parity Asana submission form field-by-field template, pre-submission eligibility checklist (scope/duplicate/PoC-evidence gates), KYC + DOT payout info, and post-submission follow-up expectations.
- Related umbrella detail: `web3-bug-bounty-control-tower/references/lm-studio-wsl-proxy.md` — Windows LM Studio from WSL proxy pattern, `lm-extract` command, and Hermes delegation context-window gate.

## auditbench integration (sharded audit mode)

Before invoking the 12-agent Solidity auditor on a large repository:

1. **Profile the repo first:**  
   `python -m auditbench profile --target <name>`  
   This produces `runs/<target>/01_profile/repo_profile.json` with token estimates,
   attack surfaces, and contract inventory — all determined deterministically
   without LLM calls.

2. **Shard by attack surface:**  
   `python -m auditbench shard --target <name>`  
   Creates `runs/<target>/02_shards/<shard_id>/` directories, each with a
   `source_excerpt.md` that stays under the context budget (20k tokens default).

3. **Use shard-specific bundles as the input boundary:**  
   `python -m auditbench build-bundles --target <name> --shard <shard_id>`  
   Builds agent bundles under `runs/<target>/03_agent_bundles/<shard_id>/`.
   These are the 12-agent auditor's input — each agent sees only its shard's
   source, not the full repo.

4. **Persist every shard and agent result under `runs/<target>/`:**  
   Never rely on chat context as memory. Every profile, shard manifest, bundle,
   agent output, and finding lives on disk under the run directory.

5. **Do not shard small repos:** repos under 20k estimated tokens can still use
   the original full-repo auditor directly.

## solidity-auditor-private integration notes

When `solidity-auditor` (the 12-agent parallel scanner) runs inside this workflow, ensure:

1. **Agent outputs are persisted** — after the 12 agents complete, save each agent's findings to `runs/<run-id>/agent-N-findings.md` before running dedup. These are forensic artifacts for post-audit value quantification.
2. **Attribution is captured** — record which agent lenses (trust-gap, asymmetry, invariant, etc.) surfaced each finding. This enables measuring which lenses produce the most value over time.
3. **Single-pass triage** — the agents' dedup + gate framework IS the verification step. Do not perform a redundant "fresh read" of source code after agent dedup.
4. **Lost agent = coverage gap** — if an agent fails or times out, note it in the run summary as a coverage gap. Never silently drop it.
5. **Wave-based spawning (skill Turn 3a is stale)** — The `solidity-auditor` Turn 3a instructs spawning all 12 agents in "one message" with `run_in_background=true`, but `delegate_task` caps concurrency at 3 (and has no `run_in_background` param). Actual implementation: 4 waves × 3 agents via `delegate_task(tasks=[...])`, run serially. Within each wave, agents run in parallel. If any agent times out (agent 4 in Celer session), re-spawn it immediately in a solo `delegate_task(goal=...)` before the next wave. Proceed to dedup only after all 12 have returned.
6. **Repo value = coverage confidence** — the 12-agent parallel scan lowers the probability that the right bug class is missed. Treat it as a force multiplier, not a standalone tool. DeepSeek v4 Pro still provides ~45% of the total value (triage, code-comment archeology, PoC design, report drafting).
