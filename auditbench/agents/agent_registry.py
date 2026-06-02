"""Agent registry — maps agent names to reference files."""

AGENT_REGISTRY = {
    "math_precision": "references/hacking-agents/math-precision-agent.md",
    "access_control": "references/hacking-agents/access-control-agent.md",
    "economic_security": "references/hacking-agents/economic-security-agent.md",
    "execution_trace": "references/hacking-agents/execution-trace-agent.md",
    "invariant": "references/hacking-agents/invariant-agent.md",
    "periphery": "references/hacking-agents/periphery-agent.md",
    "first_principles": "references/hacking-agents/first-principles-agent.md",
    "asymmetry": "references/hacking-agents/asymmetry-agent.md",
    "boundary": "references/hacking-agents/boundary-agent.md",
    "numerical_gap": "references/hacking-agents/numerical-gap-agent.md",
    "trust_gap": "references/hacking-agents/trust-gap-agent.md",
    "flow_gap": "references/hacking-agents/flow-gap-agent.md",
}

BUNDLE_REFERENCES = [
    "references/senior-auditor-sop.md",
    "references/hacking-agents/shared-rules.md",
    "references/anti-hallucination.md",
    "references/judging.md",
    "references/report-formatting.md",
]

SHARD_AGENT_MAP = {
    "oracle_pricing": ["math_precision", "economic_security", "invariant", "numerical_gap", "boundary", "trust_gap"],
    "deposit_withdraw": ["math_precision", "invariant", "economic_security", "execution_trace", "flow_gap", "numerical_gap"],
    "liquidation": ["math_precision", "economic_security", "invariant", "execution_trace", "boundary", "flow_gap"],
    "governance_admin": ["access_control", "trust_gap", "asymmetry", "execution_trace", "first_principles", "boundary"],
    "upgradeability_storage": ["access_control", "boundary", "trust_gap", "flow_gap", "first_principles", "invariant"],
    "bridge_cross_chain": ["boundary", "trust_gap", "execution_trace", "economic_security", "asymmetry", "flow_gap"],
    "token_accounting": ["math_precision", "invariant", "economic_security", "numerical_gap", "execution_trace", "flow_gap"],
    "rewards_fees": ["math_precision", "numerical_gap", "invariant", "economic_security", "flow_gap"],
    "access_control": ["access_control", "trust_gap", "asymmetry", "boundary", "execution_trace"],
    "external_calls": ["boundary", "periphery", "execution_trace", "flow_gap", "trust_gap"],
    "signatures_permits": ["access_control", "trust_gap", "boundary", "asymmetry", "execution_trace"],
    "general_core": ["first_principles", "invariant", "execution_trace", "boundary", "flow_gap", "economic_security"],
}
