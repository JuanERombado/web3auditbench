"""Mission Control tests for scope, state, events, and dashboard."""

import json
from pathlib import Path

from auditbench.agents.bundle_builder import build_bundles
from auditbench.dashboard.events import read_events, record_event
from auditbench.dashboard.html import render_dashboard
from auditbench.dashboard.scope import compute_scope_hash, create_scope_lock, verify_scope
from auditbench.dashboard.state import (
    finish_agent_run,
    rebuild_state,
    start_agent_run,
    status_text,
)


def make_target(tmp_path: Path) -> Path:
    tdir = tmp_path / "runs" / "demo"
    for sub in [
        "00_scope",
        "01_profile",
        "02_shards",
        "03_agent_bundles",
        "04_agent_outputs",
        "05_findings",
        "06_validation",
        "07_reports",
        "08_presubmit",
        "agent_runs",
        "dashboard",
    ]:
        (tdir / sub).mkdir(parents=True, exist_ok=True)
    (tdir / "target.json").write_text(json.dumps({
        "name": "Demo Target",
        "slug": "demo",
        "repo": str(tmp_path / "repo"),
        "platform": "immunefi",
        "bounty_url": "https://example.com/bounty/demo",
        "created_at": "2026-06-02T00:00:00Z",
        "status": "initialized",
    }))
    (tdir / "00_scope" / "scope.md").write_text(
        "\n".join([
            "# Scope",
            "In scope: contracts/Vault.sol",
            "https://github.com/example/demo",
            "0x1234567890123456789012345678901234567890",
            "## Out of Scope",
            "- test contracts",
            "## Prohibited Testing",
            "- no mainnet writes",
        ])
    )
    return tdir


def add_shard(tdir: Path) -> str:
    shard_id = "shard-001-oracle_pricing"
    sdir = tdir / "02_shards" / shard_id
    sdir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "shard_id": shard_id,
        "shard_type": "oracle_pricing",
        "title": "Oracle Pricing",
        "risk_score": 8,
        "estimated_tokens": 100,
        "primary_files": ["contracts/Vault.sol"],
        "related_files": [],
        "keywords": ["oracle"],
        "recommended_agents": ["math_precision"],
        "status": "created",
    }
    (sdir / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (sdir / "source_excerpt.md").write_text("## contracts/Vault.sol\n\n```solidity\ncontract Vault {}\n```")
    return shard_id


def test_lock_scope_creates_artifacts_and_hash_is_deterministic(tmp_path):
    tdir = make_target(tmp_path)
    manifest = create_scope_lock(tdir)

    assert (tdir / "00_scope" / "SCOPE_LOCK.md").exists()
    assert (tdir / "00_scope" / "scope_manifest.json").exists()
    assert manifest["scope_hash"] == compute_scope_hash(manifest)

    repeat = dict(manifest)
    repeat["created_at"] = "2099-01-01T00:00:00Z"
    repeat["scope_hash"] = "ignored"
    assert compute_scope_hash(manifest) == compute_scope_hash(repeat)


def test_bundle_builder_includes_scope_hash_and_commands(tmp_path):
    tdir = make_target(tmp_path)
    scope = create_scope_lock(tdir)
    shard_id = add_shard(tdir)

    bundles = build_bundles(tdir, shard_id)
    bundle_path = Path(bundles[0]["bundle_path"])
    text = bundle_path.read_text(encoding="utf-8")

    assert scope["scope_hash"] in text
    assert "Expected Output Path" in text
    assert "agent-start" in text
    assert "agent-finish" in text


def test_agent_start_finish_and_events(tmp_path):
    tdir = make_target(tmp_path)
    scope = create_scope_lock(tdir)
    shard_id = add_shard(tdir)
    output = tmp_path / "agent.md"
    output.write_text('```json\n{"findings":[{"title":"x"}]}\n```')

    running = start_agent_run(tdir, shard_id, "math_precision")
    completed = finish_agent_run(tdir, shard_id, "math_precision", str(output))
    events = read_events(tdir)

    assert running["status"] == "running"
    assert completed["status"] == "completed"
    assert completed["scope_hash"] == scope["scope_hash"]
    assert completed["findings_count"] == 1
    assert any(e["type"] == "agent_started" for e in events)
    assert any(e["type"] == "agent_completed" for e in events)


def test_event_ledger_appends_json_lines(tmp_path):
    tdir = make_target(tmp_path)
    record_event(tdir, "custom_event", target="demo")
    events = read_events(tdir)
    assert events[-1]["type"] == "custom_event"
    assert events[-1]["target"] == "demo"


def test_status_and_dashboard_show_tree_data(tmp_path):
    tdir = make_target(tmp_path)
    create_scope_lock(tdir)
    shard_id = add_shard(tdir)
    start_agent_run(tdir, shard_id, "math_precision")

    status = status_text(tdir)
    html = render_dashboard(tdir)

    assert "Demo Target" in status
    assert "Agents:" in status
    assert "Demo Target" in html
    assert shard_id in html
    assert "math_precision" in html
    assert "running" in html


def test_verify_scope_detects_missing_and_mismatch(tmp_path):
    tdir = make_target(tmp_path)
    assert verify_scope(tdir)["status"] == "missing"
    create_scope_lock(tdir)
    shard_id = add_shard(tdir)
    bad_manifest = json.loads((tdir / "02_shards" / shard_id / "manifest.json").read_text())
    bad_manifest["scope_hash"] = "0" * 64
    (tdir / "02_shards" / shard_id / "manifest.json").write_text(json.dumps(bad_manifest))

    result = verify_scope(tdir)
    assert result["status"] == "failed"
    assert result["mismatches"]


def test_rebuild_state_reconstructs_basic_status(tmp_path):
    tdir = make_target(tmp_path)
    create_scope_lock(tdir)
    add_shard(tdir)
    state = rebuild_state(tdir)

    assert (tdir / "run_state.json").exists()
    assert state["scope"]["status"] == "completed"
    assert len(state["shards"]) == 1
    assert state["current_phase"] in {"agent_teams", "profile"}

