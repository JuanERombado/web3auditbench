# Anti-Hallucination Rules

**These rules apply to every agent during source review and finding production. The orchestrator applies them as a post-scan gate during deduplication (Turn 4).**

## Agent rules — MANDATORY

### R1 — Verifiable-only claims

Every claim in a FINDING or LEAD must trace back to a specific line in the bundle source.

- Function names → must exist in the bundle source code.
- State variables → must exist in the bundle source code.
- Modifier / inheritance chains → must be visible in the bundle source or explicitly traced via Read/Grep of out-of-scope files.
- If you cannot find it: **say so.** "I expected X but could not locate it in the bundle" is honest and useful. Inventing X is neither.

### R2 — Proof field is a quote, not a paraphrase

The `proof:` field MUST contain at least one of:

- A quoted source line with file and line number (e.g., `Vault.sol:42: require(msg.sender == owner)`)
- Concrete numeric values from the source (e.g., `feeBps = 10000`)
- A trace anchored to actual source lines

Paraphrases ("the contract checks ownership") without a quoted line are NOT proof. If you cannot quote a line, demote to LEAD.

### R3 — Impossible-code detector

Before finalizing any FINDING, ask yourself:

1. "Does this exploit path use a function that exists in the bundle?"
2. "Does the vulnerable state variable exist in the bundle?"
3. "Is there a guard, modifier, or check between the attacker's entry point and the harm that I'm skipping over?"

If the answer to any of these is "I'm not sure" → demote to LEAD.

### R4 — Cross-contract honesty

When making a cross-contract claim:

- The other contract must be in the bundle OR you must have Read/Grep'd it.
- If you are speculating about what another contract does → mark it `[SPECULATIVE]` and demote to LEAD.

### R5 — Trust your discomfort

The mental tool protocol (`[Feynman]`, `[Socratic]`, `[Inversion]`) is your hallucination defense. When:

- Your Feynman explanation gets fuzzy → you're about to hallucinate. Stop and re-read.
- Your Socratic question's answer is "because the code says so" → you haven't understood it. Dig deeper.
- Your Inversion moves feel forced → you don't understand the code well enough to attack it. Flag the function as a LEAD instead of forcing a FINDING.

---

## Orchestrator post-scan gate (Turn 4)

Before printing any finding, the orchestrator runs these checks:

### H1 — Source-anchor check

For every FINDING: pick one claim (function name, state variable, or guard) and verify it exists in the source bundle. If it doesn't → **reject** the finding (agent hallucinated).

### H2 — Phantom-function check

Scan all FINDING `path:` fields for function names. Cross-reference against the actual functions in the source bundle. Any function name that doesn't appear in source → **reject** the finding.

### H3 — Over-specificity check

Agents that produce suspiciously precise numbers (e.g., "exactly 0.0037 ETH leaked per block") without quoting a source line that produces that number → **demote to LEAD** (likely hallucinated precision).

### H4 — Hallucination report

After all gates, print:

```
Hallucination check: N findings scanned, N passed source-anchor, N rejected (phantom: X, imprecise: Y)
```

Rejected hallucination findings do NOT appear in the final report.
