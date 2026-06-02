# Pre-Submit Reality Gate

Phase 6 is the final reality check before any bounty report is treated as submit-ready. It exists to stop code-shape findings, synthetic/default-state PoCs, and platform-rule mismatches from reaching a submission workflow.

## The Graph #80170 lesson

The Graph #80170 was rejected because the report did not prove a real production vulnerability. The calibration rule is:

- a code-shape issue is not enough
- a passing local PoC is not enough
- a synthetic/default-state PoC is not enough

Before submission, prove all of:

1. a real authorized attacker role
2. a canonical production path
3. live or forked production config supports the vulnerability premise
4. measurable victim/security impact
5. no fatal known-issue or duplicate risk
6. platform rules support the claimed severity

If any of those fail, the finding is not submit-ready.

## Berachain BeraChef example

The BeraChef uninitialized-params idea is not submit-ready because live mainnet values disprove the zero-state premise:

- `commissionChangeDelay = 16382`
- `rewardAllocationInactivityBlockSpan = 302400`
- `maxWeightPerVault = 3000`
- `rewardAllocationBlockDelay = 450`

The local PoC passed only because it used `vm.store` to force storage to zero. That is not acceptable when the zero-state is the vulnerability premise and is not reachable in production. The correct Phase 6 result is `LIVE_STATE_DISPROVES` or `SYNTHETIC_POC_ONLY`, not `SUBMIT_READY`.

## Acceptable vs dangerous artificial PoC state

`vm.store` and other cheatcodes are not automatically banned. Classify why they are used.

Acceptable setup convenience:

- creating users or actors
- minting local test tokens
- giving an account a local balance with `deal`/`vm.deal`
- `prank`/`startPrank` to model a real actor
- local mocks for dependencies that are unavailable in the test harness
- time/block movement (`warp`, `roll`) when the protocol path permits it

Dangerous vulnerability-premise dependency:

- forcing vulnerable config that is false live
- writing state only an admin/owner/governance can change without proving that path
- simulating default/zero values that cannot exist live
- bypassing canonical initialization
- manually zeroing storage to create the exploit condition

If the exploit only works because of dangerous artificial state, mark `SYNTHETIC_POC_ONLY`.

## Live-state proof requirement

Critical config/state values must be proven with read-only evidence:

- `eth_call` against a live or forked RPC endpoint
- deterministic fork test assertions
- documented deployment/config files that match the live target

Phase 6 live checks live in:

```json
{
  "checks": [
    {
      "name": "Critical config value",
      "address": "0x...",
      "abi": "function configValue() view returns (uint256)",
      "selector": "0x...",
      "expected": "0",
      "operator": "equals"
    }
  ]
}
```

Write this to `runs/<target>/08_presubmit/live_checks.json`, then run:

```bash
python -m auditbench presubmit-live-state --target <target> --finding <finding_id> --rpc "$RPC_URL"
```

Supported operators: `equals`, `not_equals`, `gt`, `gte`, `lt`, `lte`, `nonzero`, `zero`.

If live state contradicts the finding premise, mark `LIVE_STATE_DISPROVES`.

## Attacker-path proof requirement

A valid pre-submit finding must identify a real actor and canonical production function path:

- unprivileged user, borrower, trader, validator, staker, keeper, relayer, searcher, or other realistic actor
- normal production functions and expected protocol flow
- no owner/admin/governance-only path unless the platform explicitly accepts that model
- no bypassed initialization or manually patched impossible state

If the only actor is owner/admin/governance and no accepted unprivileged amplifier exists, mark `NO_REAL_ATTACKER_PATH`.

## Platform rule fit

For Immunefi, be strict:

- reject theoretical issues
- reject design concerns without exploitability
- reject synthetic-only PoCs
- reject findings disproved by live config
- reject no-impact griefing and no real victim impact
- reject when there is no real authorized attacker path

For Cantina, respect explicit scope requirements and PoC requirements for Critical/High claims. Raw LLM output without validation is not enough.

## Final command

Always run:

```bash
python -m auditbench presubmit --target <target> --finding <finding_id> --platform <platform>
```

Only `SUBMIT_READY` passes the final gate. `NEEDS_MORE_PROOF` means collect evidence first. Any fatal blocker means do not submit.
