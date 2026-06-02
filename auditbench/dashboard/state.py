"""Durable run state for AuditBench Mission Control."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

from auditbench.dashboard.events import record_event, utc_now
from auditbench.dashboard.scope import load_scope_manifest, scope_lock_path, verify_scope
from auditbench.findings.collect import _extract_json_blocks


STATUSES = {"pending", "running", "completed", "failed", "blocked", "skipped"}


def run_state_path(target_dir: Path) -> Path:
    return Path(target_dir) / "run_state.json"


def agent_runs_dir(target_dir: Path) -> Path:
    path = Path(target_dir) / "agent_runs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def agent_run_path(target_dir: Path, shard_id: str, agent: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]+", "_", f"{shard_id}_{agent}")
    return agent_runs_dir(target_dir) / f"{safe}.json"


def load_run_state(target_dir: Path) -> dict[str, Any]:
    path = run_state_path(target_dir)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return rebuild_state(target_dir, write=False)


def write_run_state(target_dir: Path, state: dict[str, Any]) -> dict[str, Any]:
    state["updated_at"] = utc_now()
    run_state_path(target_dir).write_text(
        json.dumps(state, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return state


def rebuild_state(target_dir: Path, write: bool = True) -> dict[str, Any]:
    target_dir = Path(target_dir)
    target = _read_json(target_dir / "target.json", {})
    scope = load_scope_manifest(target_dir)
    profile = _read_json(target_dir / "01_profile" / "repo_profile.json", {})
    shards = _load_shards(target_dir)
    agents = _load_agent_runs(target_dir)
    findings = _read_json(target_dir / "05_findings" / "triaged_findings.json", {})
    validation = _read_json(target_dir / "06_validation" / "results" / "validation_results.json", {})
    presubmit = _read_json(target_dir / "08_presubmit" / "presubmit_decision.json", {})
    report_index = (target_dir / "07_reports" / "REPORT_INDEX.md").exists()

    state = {
        "target": target.get("name", target_dir.name),
        "slug": target.get("slug", target_dir.name),
        "platform": target.get("platform", ""),
        "target_url": target.get("bounty_url", ""),
        "selected_repo": target.get("repo", ""),
        "scope_hash": scope.get("scope_hash", "") if scope else "",
        "current_phase": _current_phase(scope, profile, shards, agents, findings, validation, report_index, presubmit),
        "created_at": target.get("created_at", utc_now()),
        "updated_at": utc_now(),
        "scope": {
            "status": _scope_status(target_dir),
            "path": _rel(target_dir, scope_lock_path(target_dir)),
            "scope_hash": scope.get("scope_hash", "") if scope else "",
        },
        "profile": {
            "status": "completed" if profile else "pending",
            "language": profile.get("language", ""),
            "framework": profile.get("build_system", profile.get("framework", "")),
            "files": profile.get("total_source_files", 0),
            "contracts": len(profile.get("contract_names", [])),
        },
        "shards": shards,
        "agents": agents,
        "findings": {
            "status": "completed" if findings else "pending",
            "total": findings.get("total", 0),
            "candidates": findings.get("candidates", 0),
            "weak_rejects": findings.get("weak_rejects", 0),
            "duplicates": findings.get("duplicates", 0),
        },
        "validation": {
            "status": "completed" if validation else "pending",
            "validated": validation.get("validated", 0),
            "rejected": validation.get("rejected", 0),
            "needs_manual_poc": validation.get("needs_manual_poc", 0),
        },
        "reports": {
            "status": "completed" if report_index else "pending",
        },
        "presubmit": {
            "status": "completed" if presubmit else "pending",
            "final_status": presubmit.get("final_status", ""),
            "submit_ready": presubmit.get("submit_ready", False),
        },
    }
    state["next_recommended_actions"] = next_actions_for_state(state)
    if write:
        write_run_state(target_dir, state)
    return state


def next_actions_for_state(state: dict[str, Any]) -> list[str]:
    target = state.get("slug") or state.get("target") or "<target>"
    if state.get("scope", {}).get("status") != "completed":
        return [f"python -m auditbench lock-scope --target {target}"]
    if state.get("profile", {}).get("status") != "completed":
        return [f"python -m auditbench profile --target {target}"]
    if not state.get("shards"):
        return [f"python -m auditbench shard --target {target}"]
    if not state.get("agents"):
        return [f"python -m auditbench build-bundles --target {target} --all"]
    agent_counts = count_agent_statuses(state)
    if agent_counts.get("running", 0):
        return ["Finish running agents and record outputs with agent-finish."]
    if agent_counts.get("pending", 0):
        return ["Run pending agent bundles, then record outputs with agent-finish."]
    if state.get("findings", {}).get("status") != "completed":
        return [f"python -m auditbench process-findings --target {target}"]
    if state.get("validation", {}).get("status") != "completed":
        return [f"python -m auditbench process-validation --target {target}"]
    if state.get("reports", {}).get("status") != "completed":
        return [f"python -m auditbench process-report --target {target} --platform {state.get('platform', 'generic')}"]
    if state.get("presubmit", {}).get("status") != "completed":
        return ["Run presubmit for each report finding before any submission."]
    return ["Audit run is complete. Review artifacts manually."]


def count_agent_statuses(state: dict[str, Any]) -> dict[str, int]:
    counts = {status: 0 for status in STATUSES}
    for agent in state.get("agents", []):
        status = agent.get("status", "pending")
        counts[status] = counts.get(status, 0) + 1
    return counts


def start_agent_run(target_dir: Path, shard_id: str, agent: str) -> dict[str, Any]:
    target_dir = Path(target_dir)
    manifest = _shard_manifest(target_dir, shard_id)
    scope = load_scope_manifest(target_dir) or {}
    bundle = _find_bundle(target_dir, shard_id, agent)
    output = target_dir / "04_agent_outputs" / shard_id / f"{agent}.md"
    run = {
        "target": target_dir.name,
        "shard_id": shard_id,
        "shard_type": manifest.get("shard_type", ""),
        "agent": agent,
        "status": "running",
        "started_at": utc_now(),
        "completed_at": "",
        "bundle_path": str(bundle) if bundle else "",
        "output_path": str(output),
        "scope_hash": scope.get("scope_hash", ""),
        "findings_count": 0,
        "error": "",
        "notes": "",
    }
    _write_agent_run(target_dir, shard_id, agent, run)
    record_event(target_dir, "agent_started", target=target_dir.name, shard=shard_id, agent=agent)
    rebuild_state(target_dir)
    return run


def finish_agent_run(target_dir: Path, shard_id: str, agent: str, output_path: str) -> dict[str, Any]:
    target_dir = Path(target_dir)
    dst_dir = target_dir / "04_agent_outputs" / shard_id
    dst_dir.mkdir(parents=True, exist_ok=True)
    src = Path(output_path)
    if not src.exists():
        raise FileNotFoundError(f"Output file not found: {output_path}")
    dst = dst_dir / f"{agent}.md"
    if src.resolve() != dst.resolve():
        shutil.copy2(src, dst)
    existing = _read_json(agent_run_path(target_dir, shard_id, agent), {})
    if not existing:
        existing = start_agent_run(target_dir, shard_id, agent)
    existing.update({
        "status": "completed",
        "completed_at": utc_now(),
        "output_path": str(dst),
        "findings_count": count_findings_in_output(dst),
        "error": "",
    })
    _write_agent_run(target_dir, shard_id, agent, existing)
    record_event(
        target_dir,
        "agent_completed",
        target=target_dir.name,
        shard=shard_id,
        agent=agent,
        output=str(dst),
        findings_count=existing["findings_count"],
    )
    rebuild_state(target_dir)
    return existing


def count_findings_in_output(path: Path) -> int:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return 0
    total = 0
    for block in _extract_json_blocks(text):
        if isinstance(block, dict):
            findings = block.get("findings", [])
            if isinstance(findings, list):
                total += len(findings)
        elif isinstance(block, list):
            total += len([x for x in block if isinstance(x, dict)])
    return total


def status_text(target_dir: Path) -> str:
    state = rebuild_state(target_dir)
    counts = count_agent_statuses(state)
    lines = [
        f"Target: {state['target']}",
        f"Platform: {state.get('platform', '')}",
        f"Scope: {state['scope']['status']} {state['scope'].get('scope_hash', '')[:12]}",
        f"Current phase: {state['current_phase']}",
        f"Profile: {state['profile']['status']} files={state['profile'].get('files', 0)} contracts={state['profile'].get('contracts', 0)}",
        f"Shards: {len(state.get('shards', []))}",
        "Agents: " + ", ".join(f"{k}={v}" for k, v in sorted(counts.items()) if v),
        f"Findings: total={state['findings'].get('total', 0)} candidates={state['findings'].get('candidates', 0)} weak={state['findings'].get('weak_rejects', 0)}",
        f"Validation: {state['validation']['status']} validated={state['validation'].get('validated', 0)}",
        f"Reports: {state['reports']['status']}",
        f"Pre-submit: {state['presubmit']['status']} {state['presubmit'].get('final_status', '')}",
        "Next action:",
    ]
    lines.extend(f"  - {a}" for a in state.get("next_recommended_actions", []))
    return "\n".join(lines)


def _write_agent_run(target_dir: Path, shard_id: str, agent: str, run: dict[str, Any]) -> None:
    agent_run_path(target_dir, shard_id, agent).write_text(
        json.dumps(run, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _read_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _load_shards(target_dir: Path) -> list[dict[str, Any]]:
    shards: list[dict[str, Any]] = []
    for path in sorted((target_dir / "02_shards").glob("*/manifest.json")):
        data = _read_json(path, {})
        shards.append({
            "shard_id": data.get("shard_id", path.parent.name),
            "shard_type": data.get("shard_type", ""),
            "title": data.get("title", ""),
            "status": data.get("status", "created"),
            "risk_score": data.get("risk_score", 0),
            "estimated_tokens": data.get("estimated_tokens", 0),
            "primary_files": data.get("primary_files", []),
            "scope_hash": data.get("scope_hash", ""),
        })
    return shards


def _load_agent_runs(target_dir: Path) -> list[dict[str, Any]]:
    runs = [_read_json(path, {}) for path in sorted(agent_runs_dir(target_dir).glob("*.json"))]
    existing_keys = {(r.get("shard_id"), r.get("agent")) for r in runs}
    for bundle in sorted((target_dir / "03_agent_bundles").glob("*/agent-*-bundle.md")):
        shard_id = bundle.parent.name
        name = bundle.stem
        agent = name.split("-", 3)[-1].replace("-bundle", "")
        if (shard_id, agent) not in existing_keys:
            runs.append({
                "target": target_dir.name,
                "shard_id": shard_id,
                "shard_type": _shard_manifest(target_dir, shard_id).get("shard_type", ""),
                "agent": agent,
                "status": "pending",
                "started_at": "",
                "completed_at": "",
                "bundle_path": str(bundle),
                "output_path": str(target_dir / "04_agent_outputs" / shard_id / f"{agent}.md"),
                "scope_hash": (load_scope_manifest(target_dir) or {}).get("scope_hash", ""),
                "findings_count": 0,
                "error": "",
                "notes": "",
            })
    return runs


def _current_phase(scope, profile, shards, agents, findings, validation, report_index, presubmit) -> str:
    if not scope:
        return "scope_lock"
    if not profile:
        return "profile"
    if not shards:
        return "sharding"
    if not agents or any(a.get("status") in {"pending", "running"} for a in agents):
        return "agent_teams"
    if not findings:
        return "findings"
    if not validation:
        return "poc_validation"
    if not report_index:
        return "report_builder"
    if not presubmit:
        return "pre_submit"
    return "complete"


def _scope_status(target_dir: Path) -> str:
    result = verify_scope(target_dir)
    if result["status"] == "missing":
        return "pending"
    if result["status"] == "failed":
        return "failed"
    return "completed"


def _shard_manifest(target_dir: Path, shard_id: str) -> dict[str, Any]:
    return _read_json(target_dir / "02_shards" / shard_id / "manifest.json", {})


def _find_bundle(target_dir: Path, shard_id: str, agent: str) -> Path | None:
    for path in (target_dir / "03_agent_bundles" / shard_id).glob(f"*{agent}*bundle.md"):
        return path
    return None


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()

