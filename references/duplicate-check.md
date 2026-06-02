# Duplicate Check

**When to run:** Turn 4 (Dedup) — before finalizing findings, after the hallucination gate.

The orchestrator MUST run a duplicate check before presenting findings as new. This is a hard gate — skipping it means risking submission of a known vulnerability as original work.

## Why this matters

> **BitGo, May 2026.** Finding #536 was rejected as a duplicate of #3 — the 66th duplicate of the same vulnerability. The fix (V4) reintroduced the V2 bug, which had already been reported and fixed. The lesson: **always check for prior reports before submitting, even when you think you've found something new.**

## Step 1 — Known audit search

For the target contract(s), search for prior public audits:

1. **Code4rena / Sherlock / Cantina contests** — search contest history for the protocol.
2. **Solo audits** — search for published audit reports (Spearbit, Trail of Bits, OpenZeppelin, Pashov, etc.).
3. **Bug bounty platforms** — search Immunefi, HackenProof, Cantina for existing reports on the same contracts.
4. **Local vault** — check `BugBountyVault/01-Targets/<target>/` for prior findings and notes.

## Step 2 — Per-finding duplicate check

For each deduped finding, ask:

| Question | Check |
|----------|-------|
| Is this the same root cause as a known public finding? | Search finding title + bug class against known audits |
| Is the fix pattern identical to a previously reported fix? | Compare `fix:` field against known fixes for the same contract |
| Does the exploit path match a prior report's path? | Cross-reference `path:` field against bounty platform reports |

## Step 3 — Marking

For each finding, mark one of:

- `✅ Original` — no known duplicate found
- `⚠️ Possible dup` — shares characteristics with a known finding but mechanism differs; flag for manual review
- `🚫 Confirmed dup` — same root cause + same fix as a known finding; **do not submit as new**

## Step 4 — Duplicate report

Before printing the final report, include:

```
Duplicate check: N findings checked, N original, N possible-dups, N confirmed-dups
```

Confirmed duplicates are EXCLUDED from the final report output. Possible duplicates are INCLUDED but marked with `⚠️ Possible dup of: <reference>`.

---

## Bug bounty platform specifics

### Immunefi
- Reports CANNOT be edited after submission (body/title locked permanently per Zendesk article 7789428643217).
- You get ONE chance to get it right. Pre-submission validation is critical.
- Severity changes are possible when status is "Reported" or "Needs more info" (platform-side); after escalation, project agreement is required.

### HackenProof
- 5-minute edit window after submission.
- CVSS-based severity. 95% USDC on Base payouts.
- Check MCP tools: `list_reports` for existing findings on the same program.

### Cantina
- Check known contests and live bounties for the target.
- Duplicate detection: same root cause in the same contract = dup, regardless of severity angle.
