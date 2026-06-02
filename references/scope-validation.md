# Scope Validation

**When to run:** Turn 1 (Discover) — before agent spawn, after identifying in-scope files.

## Step 1 — Identify the target

Extract the target name. Priority order:

1. If the user provided a project/repo name, use that.
2. If scanning a local directory, use the directory basename (e.g., `thegraph-contracts` → "The Graph").
3. If the user named a deployed protocol, use that name verbatim.

Print the resolved target name in the banner header so the user sees what you're auditing at a glance.

## Step 2 — Source vs deployment check

If the target has a known deployed address:

- List the chain(s) and deployed address(es).
- Warn when source code does not match a verified deployment.
- If source does NOT match any deployed address: flag `⚠️ Source-deployment mismatch` — findings may not apply to live instances.

If no deployment is known (e.g., local dev, unaudited repo): mark as `🏗️ Pre-deployment / local review`.

## Step 3 — Bug bounty scope gate (when applicable)

If the user is running this audit against a bug bounty target:

1. Load the target's scope document from the local vault (`BugBountyVault/01-Targets/<target>/`).
2. Cross-reference every in-scope `.sol` file against the program's asset list.
3. Mark each file: `✅ in-scope` or `⚠️ not in program scope`.
4. If any file is NOT in program scope, warn the user before spending agent time on it.

## Step 4 — Known audits

Check whether the target has been publicly audited:

- Search Immunefi, HackenProof, Cantina for existing reports on the same contracts.
- Check the local vault for prior audit findings.
- Flag any known-audit contracts: `📋 Prior audit exists — cross-reference findings before submitting.`

## Output

After scope validation, print:

```
## Target: <name> · <chain if known> · <# files in scope>

| File | In Scope | Deployed Match | Prior Audit |
|------|----------|----------------|-------------|
| ContractA.sol | ✅ | ✅ | 📋 Code4rena 2024-03 |
| ContractB.sol | ✅ | ⚠️ mismatch | — |
| ContractC.sol | ⚠️ not in program | — | — |

Pre-audit gate: <PASS / BLOCKED — reason>
```

**Gate rule:** `BLOCKED` only when zero files pass the scope gate. Partial scope is a warning, not a block — proceed with in-scope files only.
