"""Validation gate — reads validation plan, runs supported tasks, skips manual ones."""

import json
from pathlib import Path
from typing import List

from auditbench.validation.models import ValidationTask, ValidationResult
from auditbench.validation.foundry_runner import run_foundry_validation
from auditbench.validation.hardhat_runner import run_hardhat_validation


def run_validation(target_dir: Path, write_into_repo: bool = False) -> dict:
    """Run all supported validation tasks.

    Args:
        target_dir: runs/<target>/ directory.
        write_into_repo: If True, also write scaffolds into target repo and run.

    Returns:
        Dict with results and metadata.
    """
    target_dir = Path(target_dir)
    plan_path = target_dir / "06_validation" / "validation_plan.json"

    if not plan_path.exists():
        raise FileNotFoundError(
            "No validation plan found. Run 'plan-poc' first."
        )

    plan = json.loads(plan_path.read_text())
    tasks_data = plan.get("tasks", [])

    if not tasks_data:
        return {"results": [], "total": 0}

    results: List[ValidationResult] = []

    for td in tasks_data:
        task = ValidationTask.from_dict(td)

        if task.validation_type == "foundry_test":
            result = run_foundry_validation(target_dir, task, write_into_repo)
        elif task.validation_type == "hardhat_test":
            result = run_hardhat_validation(target_dir, task, write_into_repo)
        else:
            # Manual or unsupported
            result = ValidationResult(
                finding_id=task.finding_id,
                status="needs_manual_poc",
                confidence_after_validation="Unchanged",
                evidence_summary=(
                    f"Validation type '{task.validation_type}' requires manual PoC work. "
                    "No automated runner available."
                ),
                next_step="Perform manual PoC analysis for this finding.",
            )
            # Write result
            res_dir = target_dir / "06_validation" / "results" / task.task_id
            res_dir.mkdir(parents=True, exist_ok=True)
            (res_dir / "result.json").write_text(json.dumps(result.to_dict(), indent=2) + "\n", encoding="utf-8")

        results.append(result)

    # Write aggregate results
    results_dir = target_dir / "06_validation" / "results"
    aggregate = {
        "total": len(results),
        "validated": sum(1 for r in results if r.status == "validated"),
        "rejected": sum(1 for r in results if r.status == "rejected"),
        "inconclusive": sum(1 for r in results if r.status == "inconclusive"),
        "needs_manual_poc": sum(1 for r in results if r.status == "needs_manual_poc"),
        "results": [r.to_dict() for r in results],
    }

    agg_path = results_dir / "validation_results.json"
    agg_path.write_text(json.dumps(aggregate, indent=2) + "\n", encoding="utf-8")

    return aggregate
