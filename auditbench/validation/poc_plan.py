"""PoC planner — reads top findings and creates validation tasks."""

import json
from pathlib import Path

from auditbench.validation.models import ValidationTask


def detect_framework(profile: dict) -> str:
    """Detect test framework from repo profile.

    Returns 'foundry', 'hardhat', or 'generic'.
    """
    build = profile.get("build_system", "").lower()
    if "foundry" in build:
        return "foundry"
    if "hardhat" in build:
        return "hardhat"
    return "generic"


def plan_poc(target_dir: Path) -> dict:
    """Read top_findings.json and create validation_plan.json.

    Args:
        target_dir: runs/<target>/ directory.

    Returns:
        Dict with tasks and plan metadata.
    """
    target_dir = Path(target_dir)
    top_path = target_dir / "05_findings" / "top_findings.json"
    profile_path = target_dir / "01_profile" / "repo_profile.json"

    if not top_path.exists():
        raise FileNotFoundError(
            "No top findings found. Run 'process-findings' or 'shortlist' first."
        )

    top_data = json.loads(top_path.read_text())
    top_findings = top_data.get("findings", [])

    if not top_findings:
        raise ValueError("No top findings to plan validation for.")

    # Detect framework
    framework = "generic"
    if profile_path.exists():
        profile = json.loads(profile_path.read_text())
        framework = detect_framework(profile)

    # Create tasks
    tasks = []
    for i, finding in enumerate(top_findings):
        finding_id = finding.get("finding_id", f"F-{i:04d}")
        validation_type = _choose_validation_type(framework, finding)

        task = ValidationTask(
            task_id=f"T-{i+1:03d}",
            finding_id=finding_id,
            title=finding.get("title", f"Finding {finding_id}"),
            target_framework=framework,
            affected_files=finding.get("affected_files", []),
            affected_functions=finding.get("affected_functions", []),
            validation_type=validation_type,
            status="pending",
        )

        # Set command based on type
        if validation_type == "foundry_test":
            task.command = f"forge test --match-path test/auditbench/{task.task_id}.t.sol -vvv"
            task.test_file_path = f"06_validation/poc_tasks/{task.task_id}/SuggestedPoC.t.sol"
            task.notes = (
                f"Foundry test scaffold for {finding_id}. "
                f"Run with: python -m auditbench validate-foundry --target {target_dir.name} --task {task.task_id}"
            )
        elif validation_type == "hardhat_test":
            task.command = f"npx hardhat test test/auditbench/{task.task_id}.test.js"
            task.test_file_path = f"06_validation/poc_tasks/{task.task_id}/SuggestedPoC.test.js"
            task.notes = (
                f"Hardhat test scaffold for {finding_id}. "
                f"Run with: python -m auditbench validate-hardhat --target {target_dir.name} --task {task.task_id}"
            )
        else:
            task.notes = (
                f"Manual PoC needed for {finding_id}. No test framework detected or finding "
                f"requires manual analysis."
            )

        tasks.append(task)

    # Write plan
    validation_dir = target_dir / "06_validation"
    validation_dir.mkdir(parents=True, exist_ok=True)
    (validation_dir / "results").mkdir(parents=True, exist_ok=True)
    (validation_dir / "poc_tasks").mkdir(parents=True, exist_ok=True)

    plan = {
        "target": target_dir.name,
        "framework": framework,
        "total_tasks": len(tasks),
        "tasks": [t.to_dict() for t in tasks],
    }

    plan_path = validation_dir / "validation_plan.json"
    plan_path.write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")

    return plan


def _choose_validation_type(framework: str, finding: dict) -> str:
    """Choose the best validation type based on framework and finding."""
    attack_path = finding.get("attack_path", [])
    affected_files = finding.get("affected_files", [])

    # If no code to test, manual only
    if not affected_files and not attack_path:
        return "manual_poc_needed"

    if framework == "foundry":
        return "foundry_test"
    elif framework == "hardhat":
        return "hardhat_test"
    else:
        return "manual_poc_needed"
