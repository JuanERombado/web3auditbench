"""auditbench CLI — invoke via `python -m auditbench <command>`."""

import argparse
import json
import sys
import shutil
from pathlib import Path

from auditbench.intake.target_init import init_target
from auditbench.profiling.repo_profiler import profile_repo
from auditbench.sharding.shard_builder import build_shards
from auditbench.orchestration.solidity_orchestrator import plan as orchestration_plan
from auditbench.findings.collect import collect_findings
from auditbench.triage.models import NormalizedFinding
from auditbench.triage.dedupe import deduplicate_findings
from auditbench.triage.false_positive_gate import gate_false_positives
from auditbench.triage.severity_scorer import score_findings
from auditbench.triage.platform_gate import simulate_platform_rejection
from auditbench.triage.ranker import rank_findings as rank_findings_fn
from auditbench.triage.shortlist import write_shortlist
from auditbench.validation.poc_plan import plan_poc
from auditbench.validation.foundry_runner import run_foundry_validation
from auditbench.validation.hardhat_runner import run_hardhat_validation
from auditbench.validation.validation_gate import run_validation
from auditbench.validation.validation_report import write_validation_summary
from auditbench.validation.models import ValidationTask
from auditbench.reporting.report_builder import build_report
from auditbench.reporting.models import ReportDraft
from auditbench.reporting.rejection_checklist import build_checklist, write_checklist_report
from auditbench.reporting.submission_package import create_submission_package
from auditbench.presubmit.decision_report import run_presubmit
from auditbench.presubmit.models import PresubmitFindingInput
from auditbench.presubmit.scope_gate import run_scope_gate
from auditbench.presubmit.live_state_gate import run_live_state_gate
from auditbench.presubmit.fork_poc_gate import run_fork_poc_gate
from auditbench.presubmit.duplicate_gate import run_duplicate_gate
from auditbench.presubmit.platform_gate import run_platform_gate
from auditbench.dashboard.events import record_event
from auditbench.dashboard.scope import create_scope_lock, require_scope_lock, verify_scope
from auditbench.dashboard.state import (
    finish_agent_run,
    rebuild_state,
    start_agent_run,
    status_text,
)


def main():
    parser = argparse.ArgumentParser(
        prog="auditbench",
        description="Web3 Audit Workbench — shard-based security auditing",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # init-target
    p_init = sub.add_parser("init-target", help="Initialize a target run folder")
    p_init.add_argument("--name", required=True, help="Target name")
    p_init.add_argument("--repo", required=True, help="Path or URL to the repository")
    p_init.add_argument("--platform", required=True,
                        choices=["immunefi", "cantina", "hackenproof", "direct"],
                        help="Bounty platform or direct")
    p_init.add_argument("--force", action="store_true", help="Overwrite existing target")
    p_init.add_argument("--bounty-url", default="", help="Bug bounty target URL")

    # profile
    p_prof = sub.add_parser("profile", help="Profile a target repository")
    p_prof.add_argument("--target", required=True, help="Target name/slug")

    # shard
    p_shard = sub.add_parser("shard", help="Build security shards for a target")
    p_shard.add_argument("--target", required=True, help="Target name/slug")
    p_shard.add_argument("--budget", type=int, help="Max token budget per shard")

    # build-bundles (single shard or --all)
    p_bundle = sub.add_parser("build-bundles", help="Build agent bundles for a shard (or all shards)")
    p_bundle.add_argument("--target", required=True, help="Target name/slug")
    p_bundle.add_argument("--shard", help="Shard ID (omit with --all)")
    p_bundle.add_argument("--all", dest="all_shards", action="store_true",
                          help="Build bundles for all shards")
    p_bundle.add_argument("--allow-unlocked-scope", action="store_true",
                          help="Build bundles without a scope lock")

    # Mission Control
    p_lock = sub.add_parser("lock-scope", help="Create SCOPE_LOCK.md and scope_manifest.json")
    p_lock.add_argument("--target", required=True, help="Target name/slug")

    p_vscope = sub.add_parser("verify-scope", help="Verify scope hash across artifacts")
    p_vscope.add_argument("--target", required=True, help="Target name/slug")

    p_status = sub.add_parser("status", help="Print Mission Control status")
    p_status.add_argument("--target", required=True, help="Target name/slug")

    p_next = sub.add_parser("next-action", help="Print recommended next action")
    p_next.add_argument("--target", required=True, help="Target name/slug")

    p_rebuild = sub.add_parser("rebuild-state", help="Reconstruct run_state.json from artifacts")
    p_rebuild.add_argument("--target", required=True, help="Target name/slug")

    p_dash = sub.add_parser("dashboard", help="Serve local Mission Control dashboard")
    p_dash.add_argument("--target", required=True, help="Target name/slug")
    p_dash.add_argument("--host", default="127.0.0.1", help="Bind host")
    p_dash.add_argument("--port", type=int, default=8765, help="Bind port")

    p_astart = sub.add_parser("agent-start", help="Mark an agent run as started")
    p_astart.add_argument("--target", required=True)
    p_astart.add_argument("--shard", required=True)
    p_astart.add_argument("--agent", required=True)

    p_afinish = sub.add_parser("agent-finish", help="Record agent output and mark complete")
    p_afinish.add_argument("--target", required=True)
    p_afinish.add_argument("--shard", required=True)
    p_afinish.add_argument("--agent", required=True)
    p_afinish.add_argument("--output", required=True)

    # plan
    p_plan = sub.add_parser("plan", help="Generate orchestration plan (legacy vs shard mode)")
    p_plan.add_argument("--target", required=True, help="Target name/slug")
    p_plan.add_argument("--mode", choices=["shard", "legacy"],
                        help="Force shard or legacy mode")

    # list-bundles
    p_list = sub.add_parser("list-bundles", help="List all agent bundles for a target")
    p_list.add_argument("--target", required=True, help="Target name/slug")

    # mark-output
    p_mark = sub.add_parser("mark-output", help="Record agent output for a shard")
    p_mark.add_argument("--target", required=True, help="Target name/slug")
    p_mark.add_argument("--shard", required=True, help="Shard ID")
    p_mark.add_argument("--agent", required=True, help="Agent name (e.g. math_precision)")
    p_mark.add_argument("--output", required=True, help="Path to agent output file to copy")

    # Phase 3 — Finding triage
    p_collect = sub.add_parser("collect-findings", help="Collect agent outputs into normalized JSON")
    p_collect.add_argument("--target", required=True, help="Target name/slug")

    p_triage = sub.add_parser("triage", help="Run finding triage (normalize, dedupe, gate, score, platform gate)")
    p_triage.add_argument("--target", required=True, help="Target name/slug")

    p_rank = sub.add_parser("rank-findings", help="Rank triaged findings")
    p_rank.add_argument("--target", required=True, help="Target name/slug")

    p_shortlist = sub.add_parser("shortlist", help="Write top findings shortlist")
    p_shortlist.add_argument("--target", required=True, help="Target name/slug")
    p_shortlist.add_argument("--top", type=int, default=5, help="Number of top findings (default: 5)")

    p_process = sub.add_parser("process-findings", help="Run all Phase 3 steps: collect, triage, rank, shortlist")
    p_process.add_argument("--target", required=True, help="Target name/slug")
    p_process.add_argument("--top", type=int, default=5, help="Number of top findings (default: 5)")

    # Phase 4 — PoC Validation
    p_planpoc = sub.add_parser("plan-poc", help="Create PoC validation tasks from top findings")
    p_planpoc.add_argument("--target", required=True, help="Target name/slug")

    p_vfoundry = sub.add_parser("validate-foundry", help="Run Foundry PoC test for a task")
    p_vfoundry.add_argument("--target", required=True, help="Target name/slug")
    p_vfoundry.add_argument("--task", required=True, help="Task ID (e.g. T-001)")
    p_vfoundry.add_argument("--write-into-repo", action="store_true",
                            help="Copy scaffold into target repo and run forge test")

    p_vhardhat = sub.add_parser("validate-hardhat", help="Run Hardhat PoC test for a task")
    p_vhardhat.add_argument("--target", required=True, help="Target name/slug")
    p_vhardhat.add_argument("--task", required=True, help="Task ID (e.g. T-001)")
    p_vhardhat.add_argument("--write-into-repo", action="store_true",
                            help="Copy scaffold into target repo and run npx hardhat test")

    p_validate = sub.add_parser("validate", help="Run all supported validation tasks")
    p_validate.add_argument("--target", required=True, help="Target name/slug")
    p_validate.add_argument("--write-into-repo", action="store_true",
                            help="Also write scaffolds into repo and run tests")

    p_vreport = sub.add_parser("validation-report", help="Write validation summary and next actions")
    p_vreport.add_argument("--target", required=True, help="Target name/slug")

    p_process_val = sub.add_parser("process-validation",
                                   help="Run all Phase 4 steps: plan-poc, validate, validation-report")
    p_process_val.add_argument("--target", required=True, help="Target name/slug")
    p_process_val.add_argument("--write-into-repo", action="store_true",
                               help="Also write scaffolds into repo and run tests")

    # Phase 5 — Report Builder & Submission Packages
    p_breport = sub.add_parser("build-report", help="Build a draft bounty report for a finding")
    p_breport.add_argument("--target", required=True, help="Target name/slug")
    p_breport.add_argument("--finding", required=True, help="Finding ID (e.g. F-001)")
    p_breport.add_argument("--platform", required=True,
                           choices=["immunefi", "cantina", "hackenproof", "generic"],
                           help="Bounty platform to format for")

    p_rcheck = sub.add_parser("rejection-check", help="Run the rejection checklist on a draft report")
    p_rcheck.add_argument("--target", required=True, help="Target name/slug")
    p_rcheck.add_argument("--finding", required=True, help="Finding ID (e.g. F-001)")
    p_rcheck.add_argument("--platform", required=True,
                          choices=["immunefi", "cantina", "hackenproof", "generic"],
                          help="Bounty platform")

    p_package = sub.add_parser("package-submission", help="Create a local submission package")
    p_package.add_argument("--target", required=True, help="Target name/slug")
    p_package.add_argument("--finding", required=True, help="Finding ID (e.g. F-001)")
    p_package.add_argument("--platform", required=True,
                           choices=["immunefi", "cantina", "hackenproof", "generic"],
                           help="Bounty platform")

    p_process_rpt = sub.add_parser("process-report",
                                    help="Run all Phase 5 steps: build, check, package for top N findings")
    p_process_rpt.add_argument("--target", required=True, help="Target name/slug")
    p_process_rpt.add_argument("--platform", required=True,
                               choices=["immunefi", "cantina", "hackenproof", "generic"],
                               help="Bounty platform")
    p_process_rpt.add_argument("--top", type=int, default=3, help="Process top N findings (default: 3)")

    # Phase 6 — Pre-Submit Reality Gate
    p_presubmit = sub.add_parser("presubmit", help="Run all Phase 6 pre-submit reality gates")
    p_presubmit.add_argument("--target", required=True, help="Target name/slug")
    p_presubmit.add_argument("--finding", required=True, help="Finding ID (e.g. F-001)")
    p_presubmit.add_argument("--platform", required=True,
                             choices=["immunefi", "cantina", "hackenproof", "generic"],
                             help="Bounty platform")
    p_presubmit.add_argument("--rpc", default="", help="Optional read-only RPC URL for live-state checks")

    p_pscope = sub.add_parser("presubmit-scope", help="Run Phase 6 scope gate")
    p_pscope.add_argument("--target", required=True, help="Target name/slug")
    p_pscope.add_argument("--finding", required=True, help="Finding ID")

    p_plive = sub.add_parser("presubmit-live-state", help="Run Phase 6 live-state gate")
    p_plive.add_argument("--target", required=True, help="Target name/slug")
    p_plive.add_argument("--finding", required=True, help="Finding ID")
    p_plive.add_argument("--rpc", default="", help="Optional read-only RPC URL")

    p_ppoc = sub.add_parser("presubmit-poc", help="Run Phase 6 fork/local PoC realism gate")
    p_ppoc.add_argument("--target", required=True, help="Target name/slug")
    p_ppoc.add_argument("--finding", required=True, help="Finding ID")

    p_pdup = sub.add_parser("presubmit-duplicate", help="Run Phase 6 duplicate/known-issue sweep")
    p_pdup.add_argument("--target", required=True, help="Target name/slug")
    p_pdup.add_argument("--finding", required=True, help="Finding ID")

    p_preport = sub.add_parser("presubmit-report", help="Regenerate Phase 6 final decision report")
    p_preport.add_argument("--target", required=True, help="Target name/slug")
    p_preport.add_argument("--finding", required=True, help="Finding ID")

    args = parser.parse_args()

    try:
        if args.command == "init-target":
            _init_cmd(args)
        elif args.command == "profile":
            _profile_cmd(args.target)
        elif args.command == "shard":
            _shard_cmd(args.target, args.budget)
        elif args.command == "build-bundles":
            _build_bundles_cmd(args)
        elif args.command == "lock-scope":
            _lock_scope_cmd(args.target)
        elif args.command == "verify-scope":
            _verify_scope_cmd(args.target)
        elif args.command == "status":
            _status_cmd(args.target)
        elif args.command == "next-action":
            _next_action_cmd(args.target)
        elif args.command == "rebuild-state":
            _rebuild_state_cmd(args.target)
        elif args.command == "dashboard":
            _dashboard_cmd(args.target, args.host, args.port)
        elif args.command == "agent-start":
            _agent_start_cmd(args.target, args.shard, args.agent)
        elif args.command == "agent-finish":
            _agent_finish_cmd(args.target, args.shard, args.agent, args.output)
        elif args.command == "plan":
            _plan_cmd(args.target, args.mode)
        elif args.command == "list-bundles":
            _list_bundles_cmd(args.target)
        elif args.command == "mark-output":
            _mark_output_cmd(args.target, args.shard, args.agent, args.output)
        elif args.command == "collect-findings":
            _collect_findings_cmd(args.target)
        elif args.command == "triage":
            _triage_cmd(args.target)
        elif args.command == "rank-findings":
            _rank_cmd(args.target)
        elif args.command == "shortlist":
            _shortlist_cmd(args.target, args.top)
        elif args.command == "process-findings":
            _process_findings_cmd(args.target, args.top)
        elif args.command == "plan-poc":
            _plan_poc_cmd(args.target)
        elif args.command == "validate-foundry":
            _validate_foundry_cmd(args.target, args.task, args.write_into_repo)
        elif args.command == "validate-hardhat":
            _validate_hardhat_cmd(args.target, args.task, args.write_into_repo)
        elif args.command == "validate":
            _validate_cmd(args.target, args.write_into_repo)
        elif args.command == "validation-report":
            _validation_report_cmd(args.target)
        elif args.command == "process-validation":
            _process_validation_cmd(args.target, args.write_into_repo)
        elif args.command == "build-report":
            _build_report_cmd(args.target, args.finding, args.platform)
        elif args.command == "rejection-check":
            _rejection_check_cmd(args.target, args.finding, args.platform)
        elif args.command == "package-submission":
            _package_submission_cmd(args.target, args.finding, args.platform)
        elif args.command == "process-report":
            _process_report_cmd(args.target, args.platform, args.top)
        elif args.command == "presubmit":
            _presubmit_cmd(args.target, args.finding, args.platform, args.rpc)
        elif args.command == "presubmit-scope":
            _presubmit_scope_cmd(args.target, args.finding)
        elif args.command == "presubmit-live-state":
            _presubmit_live_state_cmd(args.target, args.finding, args.rpc)
        elif args.command == "presubmit-poc":
            _presubmit_poc_cmd(args.target, args.finding)
        elif args.command == "presubmit-duplicate":
            _presubmit_duplicate_cmd(args.target, args.finding)
        elif args.command == "presubmit-report":
            _presubmit_report_cmd(args.target, args.finding)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def _resolve_target(target_name: str) -> Path:
    """Resolve a target name/slug to its runs/<slug>/ directory."""
    from auditbench.intake.target_init import slugify
    from auditbench.config import DEFAULT_RUNS_DIR
    slug = slugify(target_name)
    target_dir = DEFAULT_RUNS_DIR / slug
    if not target_dir.exists():
        target_dir = Path(target_name)
    if not target_dir.exists() or not (target_dir / "target.json").exists():
        raise FileNotFoundError(
            f"Target '{target_name}' not found. Run 'init-target' first."
        )
    return target_dir


def _init_cmd(args):
    result = init_target(
        name=args.name,
        repo=args.repo,
        platform=args.platform,
        force=args.force,
        bounty_url=args.bounty_url,
    )
    target_dir = Path(result["target_dir"])
    record_event(target_dir, "target_initialized", target=result["target"]["slug"])
    rebuild_state(target_dir)
    print(f"Target initialized: {result['target_dir']}")
    print(json.dumps(result["target"], indent=2))


def _lock_scope_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    manifest = create_scope_lock(target_dir)
    record_event(
        target_dir,
        "scope_locked",
        target=target_dir.name,
        scope_hash=manifest["scope_hash"],
    )
    rebuild_state(target_dir)
    print(f"Scope locked: {target_dir / '00_scope' / 'SCOPE_LOCK.md'}")
    print(f"Scope manifest: {target_dir / '00_scope' / 'scope_manifest.json'}")
    print(f"Scope hash: {manifest['scope_hash']}")


def _verify_scope_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    result = verify_scope(target_dir)
    record_event(target_dir, "scope_verified", target=target_dir.name, status=result["status"])
    rebuild_state(target_dir)
    print(f"Scope status: {result['status']}")
    if result.get("scope_hash"):
        print(f"Scope hash: {result['scope_hash']}")
    if result.get("mismatches"):
        print("Mismatches:")
        for item in result["mismatches"]:
            print(f"  - {item['path']}: {item['scope_hash']}")
    if result.get("missing_hash"):
        print("Missing scope hash:")
        for path in result["missing_hash"]:
            print(f"  - {path}")


def _status_cmd(target_name: str):
    print(status_text(_resolve_target(target_name)))


def _next_action_cmd(target_name: str):
    state = rebuild_state(_resolve_target(target_name))
    for action in state.get("next_recommended_actions", []):
        print(action)


def _rebuild_state_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    state = rebuild_state(target_dir)
    record_event(target_dir, "state_rebuilt", target=target_dir.name, current_phase=state["current_phase"])
    print(f"State rebuilt: {target_dir / 'run_state.json'}")
    print(f"Current phase: {state['current_phase']}")


def _dashboard_cmd(target_name: str, host: str, port: int):
    from auditbench.dashboard.server import serve_dashboard
    serve_dashboard(_resolve_target(target_name), host, port)


def _agent_start_cmd(target_name: str, shard_id: str, agent_name: str):
    run = start_agent_run(_resolve_target(target_name), shard_id, agent_name)
    print(f"Agent started: {run['shard_id']} / {run['agent']}")
    print(f"Run state: {run['status']}")


def _agent_finish_cmd(target_name: str, shard_id: str, agent_name: str, output_path: str):
    run = finish_agent_run(_resolve_target(target_name), shard_id, agent_name, output_path)
    print(f"Agent completed: {run['shard_id']} / {run['agent']}")
    print(f"Output: {run['output_path']}")
    print(f"Findings: {run['findings_count']}")


def _profile_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    target = json.loads((target_dir / "target.json").read_text())
    repo_path = Path(target["repo"])
    if not repo_path.exists():
        raise FileNotFoundError(f"Repository path does not exist: {repo_path}")
    profile = profile_repo(target_dir, repo_path)
    record_event(
        target_dir,
        "profile_completed",
        target=target_dir.name,
        files=profile.get("total_source_files", 0),
        contracts=len(profile.get("contract_names", [])),
    )
    rebuild_state(target_dir)
    profile_path = target_dir / "01_profile" / "repo_profile.json"
    print(f"Profile written: {profile_path}")
    print(f"  Language: {profile.get('language')}")
    print(f"  Build system: {profile.get('build_system', 'N/A')}")
    print(f"  Source files: {profile.get('total_source_files', 0)}")
    print(f"  Estimated tokens: {profile.get('estimated_tokens', 0)}")
    attack_count = len(profile.get("probable_attack_surfaces", []))
    print(f"  Probable attack surfaces: {attack_count}")


def _shard_cmd(target_name: str, budget: int | None = None):
    target_dir = _resolve_target(target_name)
    target = json.loads((target_dir / "target.json").read_text())
    profile_path = target_dir / "01_profile" / "repo_profile.json"
    if not profile_path.exists():
        raise FileNotFoundError("Profile not found. Run 'profile' first.")
    profile = json.loads(profile_path.read_text())
    repo_path = Path(target["repo"])
    shards = build_shards(repo_path, profile, target_dir, budget)
    for shard in shards:
        record_event(
            target_dir,
            "shard_created",
            target=target_dir.name,
            shard=shard["shard_id"],
            shard_type=shard.get("shard_type", ""),
        )
    rebuild_state(target_dir)
    print(f"Built {len(shards)} shards:")
    for s in shards:
        print(f"  {s['shard_id']}: {s['title']} "
              f"({len(s['primary_files'])} files, "
              f"risk={s['risk_score']}, "
              f"tokens={s['estimated_tokens']})")


def _build_bundles_cmd(args):
    target_dir = _resolve_target(args.target)
    if args.all_shards:
        _build_all_bundles(target_dir, args.allow_unlocked_scope)
    elif args.shard:
        _build_one_bundle(target_dir, args.shard, args.allow_unlocked_scope)
    else:
        print("Error: provide --shard <id> or --all", file=sys.stderr)
        sys.exit(1)


def _build_one_bundle(target_dir: Path, shard_id: str, allow_unlocked_scope: bool = False):
    from auditbench.agents.bundle_builder import build_bundles
    bundles = build_bundles(
        target_dir,
        shard_id,
        allow_unlocked_scope=allow_unlocked_scope,
    )
    record_event(target_dir, "bundles_built", target=target_dir.name, shard=shard_id, count=len(bundles))
    rebuild_state(target_dir)
    print(f"Built {len(bundles)} agent bundles for shard '{shard_id}':")
    for b in bundles:
        print(f"  {b['bundle_path']}")
    run_instr = target_dir / "03_agent_bundles" / shard_id / "RUN_INSTRUCTIONS.md"
    print(f"  {run_instr}")


def _build_all_bundles(target_dir: Path, allow_unlocked_scope: bool = False):
    from auditbench.agents.bundle_builder import build_bundles
    shards_dir = target_dir / "02_shards"
    if not shards_dir.exists():
        raise FileNotFoundError("No shards found. Run 'shard' first.")
    total = 0
    for shard_dir in sorted(shards_dir.iterdir()):
        if not shard_dir.is_dir():
            continue
        manifest_path = shard_dir / "manifest.json"
        if not manifest_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text())
        shard_id = manifest["shard_id"]
        bundles = build_bundles(
            target_dir,
            shard_id,
            allow_unlocked_scope=allow_unlocked_scope,
        )
        count = len(bundles)
        total += count
        record_event(target_dir, "bundles_built", target=target_dir.name, shard=shard_id, count=count)
        print(f"  {shard_id}: {count} bundles ({manifest.get('shard_type', '?')})")
    print()
    print(f"Built {total} total agent bundles across all shards.")
    rebuild_state(target_dir)


def _plan_cmd(target_name: str, force_mode: str | None = None):
    target_dir = _resolve_target(target_name)
    plan_data = orchestration_plan(target_dir, force_mode)
    plan_path = target_dir / "orchestration_plan.json"
    print(f"Plan written: {plan_path}")
    print(f"  Mode:       {plan_data['mode']}")
    print(f"  Reason:     {plan_data['reason']}")
    print(f"  Tokens:     {plan_data['estimated_tokens']}")
    print(f"  Files:      {plan_data['file_count']}")
    print(f"  Shards:     {plan_data['shard_count']}")
    print("  Next steps:")
    for step in plan_data.get("next_steps", []):
        print(f"    - {step}")


def _list_bundles_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    bundles_dir = target_dir / "03_agent_bundles"
    if not bundles_dir.exists():
        print("No agent bundles found. Run 'build-bundles' first.")
        return
    found = []
    for shard_dir in sorted(bundles_dir.iterdir()):
        if not shard_dir.is_dir():
            continue
        shard_id = shard_dir.name
        manifest_path = target_dir / "02_shards" / shard_id / "manifest.json"
        shard_type = "?"
        risk_score = 0
        if manifest_path.exists():
            manifest = json.loads(manifest_path.read_text())
            shard_type = manifest.get("shard_type", "?")
            risk_score = manifest.get("risk_score", 0)
        for bundle_file in sorted(shard_dir.glob("agent-*-bundle.md")):
            parts = bundle_file.stem.split("-", 3)
            agent = parts[2] if len(parts) > 2 else bundle_file.stem
            found.append({
                "shard_id": shard_id,
                "shard_type": shard_type,
                "risk_score": risk_score,
                "agent": agent,
                "path": str(bundle_file),
            })
    if not found:
        print("No agent bundles found.")
        return
    print(f"{'SHARD':<35} {'TYPE':<22} {'RISK':<6} {'AGENT':<22} {'PATH'}")
    print("-" * 120)
    for f in found:
        print(f"{f['shard_id']:<35} {f['shard_type']:<22} {f['risk_score']:<6} {f['agent']:<22} {f['path']}")
    print()
    print(f"{len(found)} bundles total.")


def _mark_output_cmd(target_name: str, shard_id: str, agent_name: str, output_path: str):
    target_dir = _resolve_target(target_name)
    run = finish_agent_run(target_dir, shard_id, agent_name, output_path)
    print(f"Output recorded: {run['output_path']}")


# ═══════════════════════════════════════════════════════════
# Phase 3 — Finding Triage Handlers
# ═══════════════════════════════════════════════════════════

def _collect_findings_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    result = collect_findings(target_dir)
    record_event(
        target_dir,
        "findings_collected",
        target=target_dir.name,
        findings=result["total_findings"],
        files=result["total_files_scanned"],
    )
    rebuild_state(target_dir)
    print(f"Collected {result['total_findings']} findings from "
          f"{result['total_files_scanned']} output files.")
    if result.get("parse_errors"):
        print(f"  Parse errors: {result['parse_errors']}")
    raw_path = target_dir / "05_findings" / "raw_findings.json"
    print(f"  Raw findings: {raw_path}")


def _triage_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    raw_path = target_dir / "05_findings" / "raw_findings.json"
    if not raw_path.exists():
        raise FileNotFoundError("No raw findings. Run 'collect-findings' first.")

    raw_data = json.loads(raw_path.read_text())
    raw_findings = raw_data.get("findings", [])

    # 1. Normalize into model objects
    findings = []
    for rf in raw_findings:
        finding = NormalizedFinding(
            finding_id=rf.get("finding_id", ""),
            title=rf.get("title", ""),
            severity=rf.get("severity", ""),
            confidence=rf.get("confidence", ""),
            shard_id=rf.get("shard_id", ""),
            shard_type=rf.get("shard_type", ""),
            agent=rf.get("agent", ""),
            affected_files=rf.get("affected_files", []),
            affected_functions=rf.get("affected_functions", []),
            root_cause=rf.get("root_cause", ""),
            attack_path=rf.get("attack_path", []),
            impact=rf.get("impact", ""),
            evidence=rf.get("evidence", []),
            needs_poc=rf.get("needs_poc", False),
            false_positive_risks=rf.get("false_positive_risks", []),
            notes=rf.get("notes", ""),
            raw_output=rf.get("raw_output", ""),
        )
        findings.append(finding)

    print(f"Normalized {len(findings)} findings.")

    # 2. Deduplicate
    findings = deduplicate_findings(findings)
    duplicates = sum(1 for f in findings if f.triage_status == "duplicate")
    print(f"Deduplicated: {duplicates} duplicates found, "
          f"{len([f for f in findings if f.triage_status != 'duplicate'])} unique.")

    # 3. False-positive gate
    findings = gate_false_positives(findings)
    weak = sum(1 for f in findings if f.triage_status == "weak_reject")
    print(f"False-positive gate: {weak} findings marked weak_reject.")

    # 4. Severity scoring
    findings = score_findings(findings)
    print(f"Scored {len(findings)} findings.")

    # 5. Platform rejection simulation
    findings = simulate_platform_rejection(findings)

    # Write deduped findings
    deduped_path = target_dir / "05_findings" / "deduped_findings.json"
    deduped_path.write_text(json.dumps({
        "total": len(findings),
        "findings": [f.to_dict() for f in findings],
    }, indent=2) + "\n", encoding="utf-8")

    # Write triaged findings
    triaged_path = target_dir / "05_findings" / "triaged_findings.json"
    triaged_path.write_text(json.dumps({
        "total": len(findings),
        "candidates": len([f for f in findings if f.triage_status not in ("weak_reject", "duplicate")]),
        "weak_rejects": weak,
        "duplicates": duplicates,
        "findings": [f.to_dict() for f in findings],
    }, indent=2) + "\n", encoding="utf-8")
    record_event(
        target_dir,
        "triage_completed",
        target=target_dir.name,
        candidates=len([f for f in findings if f.triage_status not in ("weak_reject", "duplicate")]),
        weak_rejects=weak,
        duplicates=duplicates,
    )
    rebuild_state(target_dir)

    # Summary
    print(f"\nTriaged: {triaged_path}")
    by_status = {}
    for f in findings:
        by_status[f.triage_status] = by_status.get(f.triage_status, 0) + 1
    for status, count in sorted(by_status.items()):
        print(f"  {status}: {count}")

    # Write human-readable triage summary
    summary_path = target_dir / "05_findings" / "triage_summary.md"
    _write_triage_summary(summary_path, findings, duplicates, weak)


def _write_triage_summary(path: Path, findings: list, duplicates: int, weak: int):
    """Write a human-readable triage summary markdown file."""
    candidates = [f for f in findings if f.triage_status == "candidate"]
    high_value = [f for f in findings if f.triage_status == "high_value_candidate"]

    lines = [
        "# Triage Summary",
        "",
        f"**Total findings collected:** {len(findings)}",
        f"**Duplicates found:** {duplicates}",
        f"**Weak rejects:** {weak}",
        f"**Candidates:** {len(candidates)}",
        f"**High-value candidates:** {len(high_value)}",
        "",
        "---",
        "",
        "## High-Value Candidates (strongest findings)",
        "",
    ]

    if high_value:
        for f in high_value:
            lines.append(f"### ✅ {f.title}")
            lines.append(f"- **Score:** {f.score}")
            lines.append(f"- **Severity:** {f.severity}  |  **Confidence:** {f.confidence}")
            lines.append(f"- **Files:** {', '.join(f.affected_files) if f.affected_files else 'none'}")
            lines.append(f"- **Functions:** {', '.join(f.affected_functions) if f.affected_functions else 'none'}")
            if f.rejection_reasons:
                lines.append(f"- **Rejection risks:** {', '.join(f.rejection_reasons)}")
            lines.append("")
    else:
        lines.append("_No high-value candidates found_")
        lines.append("")

    lines += [
        "---",
        "",
        "## Candidates (needs verification)",
        "",
    ]

    if candidates:
        for f in candidates:
            lines.append(f"### ⚠️ {f.title}")
            lines.append(f"- **Score:** {f.score}")
            lines.append(f"- **Severity:** {f.severity}  |  **Confidence:** {f.confidence}")
            if f.rejection_reasons:
                lines.append(f"- **Rejection risks:** {', '.join(f.rejection_reasons)}")
            lines.append("")
    else:
        lines.append("_No candidates_")
        lines.append("")

    weak_findings = [f for f in findings if f.triage_status == "weak_reject"]
    if weak_findings:
        lines += [
            "---",
            "",
            "## Weak Rejects (preserved for reference)",
            "",
        ]
        for f in weak_findings:
            lines.append(f"### ❌ {f.title}")
            if f.rejection_reasons:
                lines.append(f"- **Reasons:** {', '.join(f.rejection_reasons)}")
            lines.append("")

    lines.append("---")
    lines.append(f"_Generated by auditbench triage pipeline_")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _rank_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    triaged_path = target_dir / "05_findings" / "triaged_findings.json"
    if not triaged_path.exists():
        raise FileNotFoundError("No triaged findings. Run 'triage' first.")

    data = json.loads(triaged_path.read_text())
    findings = [NormalizedFinding.from_dict(f) for f in data.get("findings", [])]

    ranked = rank_findings_fn(findings)

    # Update triaged file with rank
    triaged_path.write_text(json.dumps({
        "total": len(ranked),
        "candidates": len([f for f in ranked if f.triage_status not in ("weak_reject", "duplicate")]),
        "weak_rejects": sum(1 for f in ranked if f.triage_status == "weak_reject"),
        "duplicates": sum(1 for f in ranked if f.triage_status == "duplicate"),
        "findings": [f.to_dict() for f in ranked],
    }, indent=2) + "\n", encoding="utf-8")
    record_event(target_dir, "findings_ranked", target=target_dir.name, total=len(ranked))
    rebuild_state(target_dir)

    print(f"Ranked {len(ranked)} findings:")
    for rank, f in enumerate(ranked, 1):
        if f.triage_status in ("weak_reject", "duplicate"):
            continue
        print(f"  #{rank} [{f.score}] {f.triage_status}: {f.title[:80]}")


def _shortlist_cmd(target_name: str, top_n: int = 5):
    target_dir = _resolve_target(target_name)
    triaged_path = target_dir / "05_findings" / "triaged_findings.json"
    if not triaged_path.exists():
        raise FileNotFoundError("No triaged findings. Run 'triage' first.")

    data = json.loads(triaged_path.read_text())
    findings = [NormalizedFinding.from_dict(f) for f in data.get("findings", [])]
    ranked = rank_findings_fn(findings)

    findings_dir = target_dir / "05_findings"
    json_path, md_path = write_shortlist(ranked, findings_dir, top_n)
    record_event(target_dir, "shortlist_written", target=target_dir.name, top=top_n, path=str(json_path))
    rebuild_state(target_dir)

    print(f"Top {top_n} findings shortlist:")
    print(f"  JSON: {json_path}")
    print(f"  Markdown: {md_path}")


def _process_findings_cmd(target_name: str, top_n: int = 5):
    """Run all Phase 3 steps in order: collect → triage → rank → shortlist."""
    print("=" * 60)
    print("Phase 3: Finding Triage & Ranking Pipeline")
    print("=" * 60)

    # Step 1: Collect
    print("\n[1/4] Collecting agent outputs...")
    _collect_findings_cmd(target_name)

    # Step 2: Triage
    print("\n[2/4] Running triage (dedupe, FP gate, score, platform gate)...")
    _triage_cmd(target_name)

    # Step 3: Rank
    print("\n[3/4] Ranking findings...")
    _rank_cmd(target_name)

    # Step 4: Shortlist
    print(f"\n[4/4] Writing top {top_n} shortlist...")
    _shortlist_cmd(target_name, top_n)

    # NEXT_ACTIONS.md
    target_dir = _resolve_target(target_name)
    _write_next_actions(target_dir, top_n)

    print("\n" + "=" * 60)
    print("Phase 3 complete.")
    print("=" * 60)


def _write_next_actions(target_dir: Path, top_n: int = 5):
    """Write NEXT_ACTIONS.md with guidance for continuing after context compaction."""
    findings_dir = target_dir / "05_findings"

    # Read triaged data
    triaged_path = findings_dir / "triaged_findings.json"
    if not triaged_path.exists():
        return

    data = json.loads(triaged_path.read_text())
    findings = [NormalizedFinding.from_dict(f) for f in data.get("findings", [])]

    candidates = [f for f in findings if f.triage_status not in ("weak_reject", "duplicate")]
    weak = [f for f in findings if f.triage_status == "weak_reject"]
    duplicates = [f for f in findings if f.triage_status == "duplicate"]

    lines = [
        "# Next Actions — Finding Triage Results",
        "",
        f"**Target:** {target_dir.name}",
        f"**Total findings:** {len(findings)}",
        f"**Candidates:** {len(candidates)}",
        f"**Weak rejects:** {len(weak)}",
        f"**Duplicates:** {len(duplicates)}",
        "",
        "## Findings Deserving PoC Work",
        "",
    ]

    poc_candidates = [f for f in candidates if f.needs_poc or f.score >= 65]
    if poc_candidates:
        for f in poc_candidates[:top_n]:
            lines.append(f"### {f.finding_id}: {f.title}")
            lines.append(f"")
            lines.append(f"- **Score:** {f.score}/100")
            lines.append(f"- **Agent:** {f.agent}")
            lines.append(f"- **Shard:** {f.shard_id} ({f.shard_type})")
            lines.append(f"- **Reason:** score >= 65 or needs PoC")
            if f.affected_files:
                lines.append(f"- **Files:** {', '.join(f.affected_files[:3])}")
            lines.append(f"- **Next:** Write a Foundry PoC and verify exploit")
            lines.append("")
    else:
        lines.append("No findings strong enough to warrant PoC work yet.")
        lines.append("")

    lines += [
        "## Weak Findings (Rejected)",
        "",
    ]
    if weak:
        for f in weak[:5]:
            reasons = ", ".join(f.rejection_reasons[:3])
            lines.append(f"- **{f.finding_id}:** {f.title[:60]} — {reasons}")
        if len(weak) > 5:
            lines.append(f"- ... and {len(weak) - 5} more")
    else:
        lines.append("None.")
    lines.append("")

    lines += [
        "## Shard/Agent Outputs to Revisit",
        "",
    ]
    outputs_dir = target_dir / "04_agent_outputs"
    if outputs_dir.exists():
        for shard_dir in sorted(outputs_dir.iterdir()):
            if shard_dir.is_dir():
                agent_count = len(list(shard_dir.glob("*.md")))
                lines.append(f"- **{shard_dir.name}:** {agent_count} agent output files")
    else:
        lines.append("No agent outputs directory found.")
    lines.append("")

    lines += [
        "## Commands to Run Next",
        "",
        "```bash",
        "# Review the top findings markdown:",
        f"cat {findings_dir}/top_findings.md",
        "",
        "# Re-run triage if agent outputs change:",
        f"python -m auditbench process-findings --target {target_dir.name} --top {top_n}",
        "",
        "# Run individual steps:",
        f"python -m auditbench collect-findings --target {target_dir.name}",
        f"python -m auditbench triage --target {target_dir.name}",
        f"python -m auditbench rank-findings --target {target_dir.name}",
        f"python -m auditbench shortlist --target {target_dir.name} --top {top_n}",
        "```",
        "",
    ]

    next_path = findings_dir / "NEXT_ACTIONS.md"
    next_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  Next actions: {next_path}")


# ═══════════════════════════════════════════════════════════
# Phase 4 — PoC Validation Handlers
# ═══════════════════════════════════════════════════════════

def _plan_poc_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    plan = plan_poc(target_dir)
    print(f"Validation plan created with {plan['total_tasks']} tasks (framework: {plan['framework']})")
    for t in plan["tasks"]:
        print(f"  {t['task_id']}: {t['finding_id']} — {t['validation_type']} [{t['title'][:60]}]")
    print(f"  Plan: {target_dir / '06_validation' / 'validation_plan.json'}")


def _validate_foundry_cmd(target_name: str, task_id: str, write_into_repo: bool = False):
    target_dir = _resolve_target(target_name)
    plan_path = target_dir / "06_validation" / "validation_plan.json"
    if not plan_path.exists():
        raise FileNotFoundError("No validation plan. Run 'plan-poc' first.")

    import json
    plan = json.loads(plan_path.read_text())
    task_data = next((t for t in plan["tasks"] if t["task_id"] == task_id), None)
    if not task_data:
        raise ValueError(f"Task '{task_id}' not found in validation plan.")

    task = ValidationTask.from_dict(task_data)
    if task.validation_type != "foundry_test":
        print(f"Warning: Task validation type is '{task.validation_type}', not 'foundry_test'. Will attempt anyway.")

    result = run_foundry_validation(target_dir, task, write_into_repo)
    print(f"Validation result for {task_id}:")
    print(f"  Status: {result.status}")
    print(f"  Evidence: {result.evidence_summary}")
    print(f"  Next step: {result.next_step}")
    results_dir = target_dir / "06_validation" / "results" / task_id
    print(f"  Result: {results_dir / 'result.json'}")


def _validate_hardhat_cmd(target_name: str, task_id: str, write_into_repo: bool = False):
    target_dir = _resolve_target(target_name)
    plan_path = target_dir / "06_validation" / "validation_plan.json"
    if not plan_path.exists():
        raise FileNotFoundError("No validation plan. Run 'plan-poc' first.")

    import json
    plan = json.loads(plan_path.read_text())
    task_data = next((t for t in plan["tasks"] if t["task_id"] == task_id), None)
    if not task_data:
        raise ValueError(f"Task '{task_id}' not found in validation plan.")

    task = ValidationTask.from_dict(task_data)
    if task.validation_type != "hardhat_test":
        print(f"Warning: Task validation type is '{task.validation_type}', not 'hardhat_test'. Will attempt anyway.")

    result = run_hardhat_validation(target_dir, task, write_into_repo)
    print(f"Validation result for {task_id}:")
    print(f"  Status: {result.status}")
    print(f"  Evidence: {result.evidence_summary}")
    print(f"  Next step: {result.next_step}")
    results_dir = target_dir / "06_validation" / "results" / task_id
    print(f"  Result: {results_dir / 'result.json'}")


def _validate_cmd(target_name: str, write_into_repo: bool = False):
    target_dir = _resolve_target(target_name)
    results = run_validation(target_dir, write_into_repo)
    record_event(
        target_dir,
        "validation_completed",
        target=target_dir.name,
        validated=results.get("validated", 0),
        rejected=results.get("rejected", 0),
        inconclusive=results.get("inconclusive", 0),
    )
    rebuild_state(target_dir)
    print(f"Validation complete: {results['total']} tasks")
    print(f"  Validated: {results['validated']}")
    print(f"  Rejected: {results['rejected']}")
    print(f"  Inconclusive: {results['inconclusive']}")
    print(f"  Needs manual PoC: {results['needs_manual_poc']}")
    print(f"  Results: {target_dir / '06_validation' / 'results' / 'validation_results.json'}")


def _validation_report_cmd(target_name: str):
    target_dir = _resolve_target(target_name)
    results_path = target_dir / "06_validation" / "results" / "validation_results.json"
    if not results_path.exists():
        raise FileNotFoundError("No validation results. Run 'validate' first.")

    import json
    results = json.loads(results_path.read_text())
    summary_path = write_validation_summary(target_dir, results)
    print(f"Validation summary written: {summary_path}")
    next_path = target_dir / "06_validation" / "NEXT_REPORT_ACTIONS.md"
    print(f"Next report actions: {next_path}")


def _process_validation_cmd(target_name: str, write_into_repo: bool = False):
    """Run all Phase 4 steps in order: plan-poc → validate → validation-report."""
    print("=" * 60)
    print("Phase 4: PoC Validation Pipeline")
    print("=" * 60)

    # Step 1: Plan PoC
    print("\n[1/3] Planning PoC validation tasks...")
    _plan_poc_cmd(target_name)

    # Step 2: Validate
    print(f"\n[2/3] Running validation (write-into-repo={write_into_repo})...")
    _validate_cmd(target_name, write_into_repo)

    # Step 3: Report
    print("\n[3/3] Writing validation summary and next actions...")
    _validation_report_cmd(target_name)

    print("\n" + "=" * 60)
    print("Phase 4 complete.")
    print("=" * 60)


# ═══════════════════════════════════════════════════════════
# Phase 5 — Report Builder & Submission Package Handlers
# ═══════════════════════════════════════════════════════════

def _build_report_cmd(target_name: str, finding_id: str, platform: str):
    """Build a single draft bounty report."""
    target_dir = _resolve_target(target_name)
    result = build_report(target_dir, finding_id, platform)
    print(f"Draft report created:")
    print(f"  Title: {result['title']}")
    print(f"  Readiness: {result['readiness_status']}")
    print(f"  Report: {result['draft_path']}")
    print(f"  Metadata: {result['meta_path']}")


def _rejection_check_cmd(target_name: str, finding_id: str, platform: str):
    """Run the rejection checklist on a draft report."""
    from auditbench.reporting.models import ReportDraft
    from auditbench.reporting.rejection_checklist import write_checklist_report

    target_dir = _resolve_target(target_name)
    # Load or build the report
    report = _load_or_build_report(target_dir, finding_id, platform)
    checklist = build_checklist(report)
    checklist_path = write_checklist_report(target_dir, report, checklist)

    # Print summary
    print(f"Rejection checklist: {checklist_path}")
    print(f"  Decision: {checklist['decision']}")
    for item in checklist["items"]:
        if item["status"] == "fail":
            fatal = " [FATAL]" if item.get("fatal") else ""
            print(f"  FAIL{fatal} {item['question']}")
        elif item["status"] == "uncertain":
            print(f"  WARN {item['question']}")


def _package_submission_cmd(target_name: str, finding_id: str, platform: str):
    """Create a local submission package."""
    from auditbench.reporting.rejection_checklist import write_checklist_report

    target_dir = _resolve_target(target_name)

    # Ensure report and checklist exist
    draft_path = target_dir / "07_reports" / "draft_reports" / f"{platform}_{finding_id}.md"
    checklist_path = target_dir / "07_reports" / "rejection_checklists" / f"{platform}_{finding_id}_checklist.md"

    if not draft_path.exists():
        # Build the report first
        result = build_report(target_dir, finding_id, platform)
        draft_path = Path(result["draft_path"])
    if not checklist_path.exists():
        _rejection_check_cmd(target_name, finding_id, platform)

    report = _load_or_build_report(target_dir, finding_id, platform)
    pkg = create_submission_package(
        target_dir, report,
        str(draft_path), str(checklist_path),
    )

    print(f"Submission package created: {pkg['package_path']}")
    print(f"  Contents:")
    for f in pkg["contents"]:
        print(f"    {f}")


def _process_report_cmd(target_name: str, platform: str, top_n: int = 3):
    """Run all Phase 5 steps for the top N findings."""
    import json

    print("=" * 60)
    print("Phase 5: Report Builder & Submission Packages")
    print("=" * 60)

    target_dir = _resolve_target(target_name)
    scope_manifest = require_scope_lock(target_dir)
    top_path = target_dir / "05_findings" / "top_findings.json"

    if not top_path.exists():
        raise FileNotFoundError("No top_findings.json. Run 'process-findings' first.")

    findings = json.loads(top_path.read_text()).get("findings", [])
    if not findings:
        print("No findings to process.")
        return

    # Take top N
    top_findings = findings[:top_n]
    reports_dir = target_dir / "07_reports"
    reports_dir.mkdir(parents=True, exist_ok=True)

    report_index = []
    total = len(top_findings)

    paths = []  # for text output

    for idx, fdict in enumerate(top_findings):
        fid = fdict.get("finding_id")
        title = fdict.get("title", "Untitled")[:60]
        print(f"\n[{idx + 1}/{total}] Processing {fid}: {title}")

        # Step 1: Build report
        print(f"  [1/3] Building draft report...")
        result = build_report(target_dir, fid, platform)
        paths.append(f"  report: {result['draft_path']}")
        print(f"    -> {result['draft_path']}")

        # Step 2: Rejection checklist
        print(f"  [2/3] Running rejection checklist...")
        _rejection_check_cmd(target_name, fid, platform)
        paths.append(f"  checklist: {target_dir}/07_reports/rejection_checklists/{platform}_{fid}_checklist.md")

        # Step 3: Submission package
        print(f"  [3/3] Creating submission package...")
        _package_submission_cmd(target_name, fid, platform)
        paths.append(f"  package: {target_dir}/07_reports/submission_packages/{platform}_{fid}/")

        # Collect for index
        report = _load_or_build_report(target_dir, fid, platform)
        report_index.append({
            "finding_id": fid,
            "title": title,
            "score": fdict.get("score", 0),
            "validation_status": report.validation_status,
            "readiness_status": report.readiness_status,
            "report_path": str(target_dir / "07_reports" / "draft_reports" / f"{platform}_{fid}.md"),
            "package_path": str(target_dir / "07_reports" / "submission_packages" / f"{platform}_{fid}"),
            "platform": platform,
        })

    # Write REPORT_INDEX.md
    lines = [
        "# Report Index",
        "",
        f"**Target:** {target_dir.name}  ",
        f"**Platform:** {platform}  ",
        f"**Findings processed:** {total}",
        "",
        "---",
        "",
        "| ID | Title | Score | Validation | Readiness |",
        "|----|-------|-------|------------|-----------|",
    ]
    for ri in report_index:
        lines.append(
            f"| {ri['finding_id']} | {ri['title'][:40]} | {ri['score']} | "
            f"{ri['validation_status']} | {ri['readiness_status']} |"
        )
    lines.append("")

    for ri in report_index:
        lines += [
            f"### {ri['finding_id']}: {ri['title']}",
            "",
            f"- **Score:** {ri['score']}/100",
            f"- **Validation:** {ri['validation_status']}",
            f"- **Readiness:** {ri['readiness_status']}",
            f"- **Report:** `{ri['report_path']}`",
            f"- **Package:** `{ri['package_path']}`",
            "",
        ]

    index_path = reports_dir / "REPORT_INDEX.md"
    index_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\n  Report index: {index_path}")

    # Write NEXT_SUBMISSION_ACTIONS.md
    ready = [ri for ri in report_index if ri["readiness_status"] == "ready_for_manual_review"]
    needs_poc = [ri for ri in report_index if ri["readiness_status"] == "needs_poc"]
    needs_evidence = [ri for ri in report_index if ri["readiness_status"] == "needs_more_evidence"]
    do_not = [ri for ri in report_index if ri["readiness_status"] in ("weak_do_not_submit", "rejected_by_gate")]

    action_lines = [
        "# Next Submission Actions",
        "",
        f"**Target:** {target_dir.name}",
        f"**Platform:** {platform}",
        "",
        "---",
        "",
    ]

    if ready:
        action_lines += [
            "## ✅ Ready for Manual Review",
            "",
            "These reports passed all rejection checks and have validation backing.",
            "Review each one manually, then submit to the bounty platform.",
            "",
        ]
        for ri in ready:
            action_lines.append(f"- **{ri['finding_id']}** — {ri['title'][:60]}")
            action_lines.append(f"  - Report: `{ri['report_path']}`")
            action_lines.append(f"  - Package: `{ri['package_path']}`")
        action_lines.append("")

    if needs_poc:
        action_lines += [
            "## ⚠️ Needs PoC",
            "",
            "Good findings but missing validation. Write a Foundry/Hardhat test first.",
            "",
        ]
        for ri in needs_poc:
            action_lines.append(f"- **{ri['finding_id']}** — {ri['title'][:60]}")
            action_lines.append(f"  - Action: Run `plan-poc` and `validate` for this target")
        action_lines.append("")

    if needs_evidence:
        action_lines += [
            "## 📋 Needs More Evidence",
            "",
            "Plausible but missing details. Revisit agent outputs or gather more data.",
            "",
        ]
        for ri in needs_evidence:
            action_lines.append(f"- **{ri['finding_id']}** — {ri['title'][:60]}")
            action_lines.append(f"  - Action: Revisit agent output for shard context")
        action_lines.append("")

    if do_not:
        action_lines += [
            "## 🚫 Do Not Submit",
            "",
            "These findings have fatal rejection reasons. Do not submit.",
            "",
        ]
        for ri in do_not:
            action_lines.append(f"- **{ri['finding_id']}** — {ri['title'][:60]}")
            action_lines.append(f"  - Reason: {ri['readiness_status']}")
        action_lines.append("")

    if not (ready or needs_poc or needs_evidence or do_not):
        action_lines.append("No findings to report. Run process-findings first.")
        action_lines.append("")

    action_lines += [
        "---",
        "",
        "**Remember:** Never submit speculative, weak, admin-only, or no-PoC findings.",
        "Always manually review every report before submission.",
        "",
    ]

    next_path = reports_dir / "NEXT_SUBMISSION_ACTIONS.md"
    next_path.write_text("\n".join(action_lines) + "\n", encoding="utf-8")
    record_event(
        target_dir,
        "reports_completed",
        target=target_dir.name,
        platform=platform,
        count=total,
        scope_hash=scope_manifest.get("scope_hash", ""),
    )
    rebuild_state(target_dir)
    print(f"  Next submission actions: {next_path}")
    print()
    for p in paths:
        print(p)

    print("\n" + "=" * 60)
    print("Phase 5 complete.")
    print("=" * 60)


def _load_or_build_report(target_dir, finding_id: str, platform: str):
    """Load an existing ReportDraft from metadata or build a new one."""
    meta_path = target_dir / "07_reports" / "draft_reports" / f"{platform}_{finding_id}.json"
    if meta_path.exists():
        import json
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        return ReportDraft.from_dict(data)
    # Build fresh
    result = build_report(target_dir, finding_id, platform)
    meta_path_fresh = Path(result["meta_path"])
    import json
    data = json.loads(meta_path_fresh.read_text(encoding="utf-8"))
    return ReportDraft.from_dict(data)


# ─────────────────────────────────────────────────────────────────────────────
# Phase 6 — Pre-Submit Reality Gate
# ─────────────────────────────────────────────────────────────────────────────

def _presubmit_input(target: str, finding_id: str, platform: str = "generic", rpc: str = ""):
    target_dir = _resolve_target(target)
    out_dir = target_dir / "08_presubmit"
    out_dir.mkdir(parents=True, exist_ok=True)
    return target_dir, out_dir, PresubmitFindingInput.from_target(target_dir, finding_id, platform, rpc)


def _presubmit_cmd(target: str, finding_id: str, platform: str, rpc: str = ""):
    target_dir = _resolve_target(target)
    decision = run_presubmit(target_dir, finding_id, platform, rpc)
    record_event(
        target_dir,
        "presubmit_completed",
        target=target_dir.name,
        finding_id=finding_id,
        final_status=decision.final_status,
        scope_hash=getattr(decision, "scope_hash", ""),
    )
    rebuild_state(target_dir)
    print(f"Pre-submit status: {decision.final_status}")
    print(f"Submit ready: {decision.submit_ready}")
    print(f"Decision: {target_dir / '08_presubmit' / 'presubmit_decision.md'}")
    print(f"Next actions: {target_dir / '08_presubmit' / 'NEXT_ACTIONS.md'}")


def _presubmit_scope_cmd(target: str, finding_id: str):
    target_dir, out_dir, inp = _presubmit_input(target, finding_id)
    result = run_scope_gate(inp, out_dir)
    print(json.dumps(result.to_dict(), indent=2))


def _presubmit_live_state_cmd(target: str, finding_id: str, rpc: str = ""):
    target_dir, out_dir, inp = _presubmit_input(target, finding_id, rpc=rpc)
    result = run_live_state_gate(inp, out_dir)
    print(json.dumps(result.to_dict(), indent=2))


def _presubmit_poc_cmd(target: str, finding_id: str):
    target_dir, out_dir, inp = _presubmit_input(target, finding_id)
    result = run_fork_poc_gate(inp, out_dir)
    print(json.dumps(result.to_dict(), indent=2))


def _presubmit_duplicate_cmd(target: str, finding_id: str):
    target_dir, out_dir, inp = _presubmit_input(target, finding_id)
    result = run_duplicate_gate(inp, out_dir)
    print(json.dumps(result.to_dict(), indent=2))


def _presubmit_report_cmd(target: str, finding_id: str):
    target_dir = _resolve_target(target)
    platform = json.loads((target_dir / "target.json").read_text()).get("platform", "generic")
    if platform == "direct":
        platform = "generic"
    decision = run_presubmit(target_dir, finding_id, platform)
    record_event(
        target_dir,
        "presubmit_completed",
        target=target_dir.name,
        finding_id=finding_id,
        final_status=decision.final_status,
        scope_hash=getattr(decision, "scope_hash", ""),
    )
    rebuild_state(target_dir)
    print(f"Pre-submit status: {decision.final_status}")
    print(f"Decision: {target_dir / '08_presubmit' / 'presubmit_decision.md'}")
