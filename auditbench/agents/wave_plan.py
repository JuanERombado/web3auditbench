"""Plan agent execution waves for parallel processing within context limits."""

from dataclasses import dataclass, field


@dataclass
class Wave:
    wave_number: int
    agent_names: list[str]
    shard_id: str


def plan_waves(agent_names: list[str], shard_id: str, max_per_wave: int = 3) -> list[Wave]:
    """Split agents into waves for parallel execution.

    Args:
        agent_names: Names of agents to run.
        shard_id: Shard identifier.
        max_per_wave: Maximum agents per wave (Hermes delegation limit is 3).

    Returns:
        List of Wave dataclasses.
    """
    waves = []
    for i in range(0, len(agent_names), max_per_wave):
        wave = Wave(
            wave_number=len(waves) + 1,
            agent_names=agent_names[i:i + max_per_wave],
            shard_id=shard_id,
        )
        waves.append(wave)
    return waves


def format_wave_instructions(waves: list[Wave], target_name: str) -> str:
    """Format human-readable wave execution instructions."""
    lines = [
        f"# Agent Wave Execution Plan: {target_name}",
        "",
        f"Total agents: {sum(len(w.agent_names) for w in waves)}",
        f"Total waves: {len(waves)}",
        f"Max per wave: 3 (Hermes delegate_task concurrency cap)",
        "",
    ]
    for wave in waves:
        lines.append(f"## Wave {wave.wave_number}: {wave.shard_id}")
        lines.append("")
        for agent in wave.agent_names:
            lines.append(f"- {agent}")
        lines.append("")

    lines += [
        "## Execution Notes",
        "",
        "- Run waves sequentially. Within each wave, spawn agents in parallel.",
        "- Save each agent's output to `runs/<target>/04_agent_outputs/<shard_id>/agent-<name>.md`.",
        "- If an agent times out, re-spawn it immediately in a solo delegate_task before the next wave.",
        "- Proceed to dedup only after all agents have returned.",
    ]
    return "\n".join(lines)
