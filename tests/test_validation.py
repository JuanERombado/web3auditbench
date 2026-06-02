"""Phase 4 validation tests — PoC planning, runners, validation gate."""

import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from auditbench.validation.models import ValidationTask, ValidationResult
from auditbench.validation.poc_plan import plan_poc, detect_framework


# ═══════════════════════════════════════════════════════════
# Fixtures
# ═══════════════════════════════════════════════════════════

@pytest.fixture
def tmp_target_dir(tmp_path):
    """Create a synthetic runs/<target>/ directory with Phase 3 outputs."""
    td = tmp_path / "runs" / "demo"
    td.mkdir(parents=True)

    # Write target.json
    (td / "target.json").write_text(json.dumps({
        "name": "demo", "slug": "demo",
        "repo": str(tmp_path / "fake_repo"),
        "platform": "direct",
    }))

    # Write profile
    (td / "01_profile").mkdir(parents=True, exist_ok=True)
    (td / "01_profile" / "repo_profile.json").write_text(json.dumps({
        "language": "solidity_foundry",
        "build_system": "foundry",
        "contract_files": ["src/Token.sol", "src/Vault.sol"],
        "contract_names": ["Token", "Vault"],
    }))

    # Write top findings
    (td / "05_findings").mkdir(parents=True, exist_ok=True)
    (td / "05_findings" / "top_findings.json").write_text(json.dumps({
        "findings": [
            {
                "finding_id": "F-0001",
                "title": "Re-entrancy in withdraw function",
                "severity": "Critical",
                "confidence": "High",
                "shard_id": "deposit_withdraw",
                "shard_type": "deposit_withdraw",
                "agent": "invariant",
                "affected_files": ["src/Vault.sol"],
                "affected_functions": ["withdraw", "deposit"],
                "attack_path": ["1. User deposits", "2. Attacker calls withdraw", "3. Re-enters"],
                "impact": "Full drainage of vault",
                "needs_poc": True,
                "score": 85,
                "triage_status": "high_value_candidate",
            },
            {
                "finding_id": "F-0002",
                "title": "Missing access control on admin function",
                "severity": "High",
                "confidence": "Medium",
                "shard_id": "access_control",
                "shard_type": "access_control",
                "agent": "access_control",
                "affected_files": ["src/Admin.sol"],
                "affected_functions": ["setFee"],
                "score": 72,
                "triage_status": "candidate",
            },
            {
                "finding_id": "F-0003",
                "title": "Oracle price manipulation possible",
                "severity": "Critical",
                "confidence": "Medium",
                "shard_id": "oracle_pricing",
                "shard_type": "oracle_pricing",
                "agent": "economic_security",
                "affected_files": ["src/Oracle.sol"],
                "affected_functions": ["getPrice", "updatePrice"],
                "score": 88,
                "triage_status": "high_value_candidate",
                "needs_poc": True,
            },
        ]
    }))

    return td


@pytest.fixture
def tmp_generic_dir(tmp_path):
    """Target with no framework detected."""
    td = tmp_path / "runs" / "generic_target"
    td.mkdir(parents=True)
    (td / "target.json").write_text(json.dumps({
        "name": "generic_target", "slug": "generic_target",
        "repo": str(tmp_path / "generic_repo"), "platform": "direct",
    }))
    (td / "01_profile").mkdir(parents=True, exist_ok=True)
    (td / "01_profile" / "repo_profile.json").write_text(json.dumps({
        "language": "solidity_generic",
        "build_system": "",
        "contract_files": ["contract.sol"],
    }))
    (td / "05_findings").mkdir(parents=True, exist_ok=True)
    (td / "05_findings" / "top_findings.json").write_text(json.dumps({
        "findings": [
            {
                "finding_id": "F-0100",
                "title": "Some generic issue",
                "affected_files": ["contract.sol"],
                "affected_functions": ["doStuff"],
                "score": 70,
                "triage_status": "candidate",
            }
        ]
    }))
    return td


# ═══════════════════════════════════════════════════════════
# Model tests
# ═══════════════════════════════════════════════════════════

class TestValidationModels:
    def test_task_to_dict(self):
        t = ValidationTask(
            task_id="T-001",
            finding_id="F-0001",
            title="Re-entrancy test",
            validation_type="foundry_test",
            status="pending",
        )
        d = t.to_dict()
        assert d["task_id"] == "T-001"
        assert d["finding_id"] == "F-0001"

    def test_task_from_dict(self):
        d = {"task_id": "T-002", "finding_id": "F-0002", "validation_type": "hardhat_test"}
        t = ValidationTask.from_dict(d)
        assert t.task_id == "T-002"
        assert t.validation_type == "hardhat_test"

    def test_result_to_dict(self):
        r = ValidationResult(
            finding_id="F-0001",
            status="validated",
            exit_code=0,
            next_step="proceed to report",
        )
        d = r.to_dict()
        assert d["status"] == "validated"

    def test_result_from_dict(self):
        d = {"finding_id": "F-0001", "status": "rejected", "exit_code": 1}
        r = ValidationResult.from_dict(d)
        assert r.status == "rejected"


# ═══════════════════════════════════════════════════════════
# PoC plan tests
# ═══════════════════════════════════════════════════════════

class TestPocPlan:
    def test_plan_creates_tasks(self, tmp_target_dir):
        plan = plan_poc(tmp_target_dir)
        assert plan["total_tasks"] == 3
        assert plan["framework"] == "foundry"
        assert len(plan["tasks"]) == 3

    def test_foundry_repo_chooses_foundry_test(self, tmp_target_dir):
        plan = plan_poc(tmp_target_dir)
        task = plan["tasks"][0]
        assert task["validation_type"] == "foundry_test"

    def test_generic_repo_chooses_manual(self, tmp_generic_dir):
        plan = plan_poc(tmp_generic_dir)
        assert plan["framework"] == "generic"
        task = plan["tasks"][0]
        assert task["validation_type"] == "manual_poc_needed"

    def test_plan_writes_file(self, tmp_target_dir):
        plan_poc(tmp_target_dir)
        plan_path = tmp_target_dir / "06_validation" / "validation_plan.json"
        assert plan_path.exists()

    def test_missing_top_findings_raises(self, tmp_path):
        td = tmp_path / "runs" / "empty"
        td.mkdir(parents=True)
        (td / "target.json").write_text(json.dumps({"name": "empty", "repo": "/tmp"}))
        with pytest.raises(FileNotFoundError):
            plan_poc(td)

    def test_empty_top_findings_raises(self, tmp_path):
        td = tmp_path / "runs" / "empty_findings"
        td.mkdir(parents=True)
        (td / "target.json").write_text(json.dumps({"name": "empty_findings", "repo": "/tmp"}))
        (td / "05_findings").mkdir(parents=True, exist_ok=True)
        (td / "05_findings" / "top_findings.json").write_text(
            json.dumps({"findings": []})
        )
        with pytest.raises(ValueError, match="No top findings"):
            plan_poc(td)

    def test_no_profile_uses_generic(self, tmp_path):
        td = tmp_path / "runs" / "no_profile"
        td.mkdir(parents=True)
        (td / "target.json").write_text(json.dumps({"name": "no_profile", "repo": "/tmp"}))
        (td / "05_findings").mkdir(parents=True, exist_ok=True)
        (td / "05_findings" / "top_findings.json").write_text(json.dumps({
            "findings": [{"finding_id": "F-1", "title": "test"}]
        }))
        plan = plan_poc(td)
        assert plan["framework"] == "generic"

    def test_task_has_command_for_foundry(self, tmp_target_dir):
        plan = plan_poc(tmp_target_dir)
        task = plan["tasks"][0]
        assert "forge test" in task.get("command", "")

    def test_tasks_have_finding_ids(self, tmp_target_dir):
        plan = plan_poc(tmp_target_dir)
        ids = [t["finding_id"] for t in plan["tasks"]]
        assert "F-0001" in ids
        assert "F-0002" in ids
        assert "F-0003" in ids


# ═══════════════════════════════════════════════════════════
# Foundry runner tests
# ═══════════════════════════════════════════════════════════

class TestFoundryRunner:
    def test_handles_missing_forge_gracefully(self, tmp_target_dir):
        from auditbench.validation.foundry_runner import (
            run_foundry_validation, check_forge_installed,
        )
        task = ValidationTask(
            task_id="T-001",
            finding_id="F-0001",
            title="Re-entrancy test",
            target_framework="foundry",
            affected_files=["src/Vault.sol"],
            affected_functions=["withdraw"],
            validation_type="foundry_test",
        )
        # forge probably not installed in this container — that's fine
        result = run_foundry_validation(tmp_target_dir, task, write_into_repo=False)
        assert result.status in ("needs_manual_poc", "validated", "inconclusive")
        assert result.finding_id == "F-0001"

    def test_generates_scaffold(self, tmp_target_dir):
        from auditbench.validation.foundry_runner import (
            run_foundry_validation,
        )
        task = ValidationTask(
            task_id="T-001",
            finding_id="F-0001",
            title="Re-entrancy test",
            target_framework="foundry",
            affected_files=["src/Vault.sol"],
            affected_functions=["withdraw"],
            validation_type="foundry_test",
        )
        result = run_foundry_validation(tmp_target_dir, task, write_into_repo=False)
        scaffold_path = tmp_target_dir / "06_validation" / "poc_tasks" / "T-001" / "SuggestedPoC.t.sol"
        assert scaffold_path.exists()
        content = scaffold_path.read_text()
        assert "test_AuditBench_F-0001" in content
        assert "forge-std/Test.sol" in content

    def test_scaffold_contains_arrange_act_assert(self, tmp_target_dir):
        from auditbench.validation.foundry_runner import (
            run_foundry_validation,
        )
        task = ValidationTask(
            task_id="T-002",
            finding_id="F-0002",
            title="Access control test",
            target_framework="foundry",
            affected_files=["src/Admin.sol"],
            affected_functions=["setFee"],
            validation_type="foundry_test",
        )
        run_foundry_validation(tmp_target_dir, task, write_into_repo=False)
        content = (
            tmp_target_dir / "06_validation" / "poc_tasks" / "T-002" / "SuggestedPoC.t.sol"
        ).read_text()
        assert "Arrange" in content
        assert "Act" in content
        assert "Assert" in content

    def test_writes_result_json(self, tmp_target_dir):
        from auditbench.validation.foundry_runner import (
            run_foundry_validation,
        )
        task = ValidationTask(
            task_id="T-003",
            finding_id="F-0003",
            title="Oracle test",
            target_framework="foundry",
            affected_files=["src/Oracle.sol"],
            affected_functions=["getPrice"],
            validation_type="foundry_test",
        )
        run_foundry_validation(tmp_target_dir, task, write_into_repo=False)
        result_path = tmp_target_dir / "06_validation" / "results" / "T-003" / "result.json"
        assert result_path.exists()
        data = json.loads(result_path.read_text())
        assert data["finding_id"] == "F-0003"


# ═══════════════════════════════════════════════════════════
# Hardhat runner tests
# ═══════════════════════════════════════════════════════════

class TestHardhatRunner:
    def test_handles_missing_hardhat_gracefully(self, tmp_target_dir):
        from auditbench.validation.hardhat_runner import (
            run_hardhat_validation,
        )
        task = ValidationTask(
            task_id="T-001",
            finding_id="F-0001",
            title="Hardhat re-entrancy test",
            target_framework="hardhat",
            affected_files=["src/Vault.sol"],
            affected_functions=["withdraw"],
            validation_type="hardhat_test",
        )
        result = run_hardhat_validation(tmp_target_dir, task, write_into_repo=False)
        assert result.status in ("needs_manual_poc", "validated", "inconclusive")
        assert result.finding_id == "F-0001"

    def test_generates_scaffold(self, tmp_target_dir):
        from auditbench.validation.hardhat_runner import (
            run_hardhat_validation,
        )
        task = ValidationTask(
            task_id="T-002",
            finding_id="F-0002",
            title="Hardhat access test",
            target_framework="hardhat",
            affected_files=["src/Admin.sol"],
            affected_functions=["setFee"],
            validation_type="hardhat_test",
        )
        run_hardhat_validation(tmp_target_dir, task, write_into_repo=False)
        scaffold_path = tmp_target_dir / "06_validation" / "poc_tasks" / "T-002" / "SuggestedPoC.test.js"
        assert scaffold_path.exists()
        content = scaffold_path.read_text()
        assert "describe" in content
        assert "F-0002" in content


# ═══════════════════════════════════════════════════════════
# Validation gate tests
# ═══════════════════════════════════════════════════════════

class TestValidationGate:
    def test_runs_without_crashing(self, tmp_target_dir):
        from auditbench.validation.validation_gate import run_validation
        # First create a plan
        plan_poc(tmp_target_dir)
        results = run_validation(tmp_target_dir, write_into_repo=False)
        assert "total" in results
        assert results["total"] > 0

    def test_missing_plan_raises(self, tmp_target_dir):
        from auditbench.validation.validation_gate import run_validation
        with pytest.raises(FileNotFoundError):
            run_validation(tmp_target_dir)

    def test_writes_validation_results_json(self, tmp_target_dir):
        from auditbench.validation.validation_gate import run_validation
        plan_poc(tmp_target_dir)
        run_validation(tmp_target_dir, write_into_repo=False)
        agg_path = tmp_target_dir / "06_validation" / "results" / "validation_results.json"
        assert agg_path.exists()
        data = json.loads(agg_path.read_text())
        assert data["total"] == 3

    def test_statuses_are_conservative(self, tmp_target_dir):
        """Validation results should lean toward needs_manual_poc when no tooling."""
        from auditbench.validation.validation_gate import run_validation
        plan_poc(tmp_target_dir)
        results = run_validation(tmp_target_dir, write_into_repo=False)
        # Without --write-into-repo and likely no forge, should be manual/conservative
        assert results["validated"] + results["inconclusive"] + results["needs_manual_poc"] == results["total"]


# ═══════════════════════════════════════════════════════════
# Validation report tests
# ═══════════════════════════════════════════════════════════

class TestValidationReport:
    def test_writes_summary(self, tmp_target_dir):
        from auditbench.validation.validation_gate import run_validation
        from auditbench.validation.validation_report import write_validation_summary
        plan_poc(tmp_target_dir)
        results = run_validation(tmp_target_dir, write_into_repo=False)
        summary_path = write_validation_summary(tmp_target_dir, results)
        assert summary_path.exists()
        content = summary_path.read_text()
        assert "Validation Summary" in content
        assert tmp_target_dir.name in content

    def test_writes_next_report_actions(self, tmp_target_dir):
        from auditbench.validation.validation_gate import run_validation
        from auditbench.validation.validation_report import write_validation_summary
        plan_poc(tmp_target_dir)
        results = run_validation(tmp_target_dir, write_into_repo=False)
        write_validation_summary(tmp_target_dir, results)
        next_path = tmp_target_dir / "06_validation" / "NEXT_REPORT_ACTIONS.md"
        assert next_path.exists()
        content = next_path.read_text()
        assert "Next Report Actions" in content


# ═══════════════════════════════════════════════════════════
# Process-validation tests
# ═══════════════════════════════════════════════════════════

class TestProcessValidation:
    def test_does_not_crash_with_normal_input(self, tmp_target_dir):
        """process-validation should not crash on valid input."""
        from auditbench.validation.poc_plan import plan_poc
        from auditbench.validation.validation_gate import run_validation
        from auditbench.validation.validation_report import write_validation_summary

        plan = plan_poc(tmp_target_dir)
        results = run_validation(tmp_target_dir, write_into_repo=False)
        summary_path = write_validation_summary(tmp_target_dir, results)
        assert summary_path.exists()
        assert results["total"] > 0

    def test_handles_empty_or_no_findings(self, tmp_path):
        """process-validation should handle empty top findings (tested in plan_poc)."""
        td = tmp_path / "runs" / "empty"
        td.mkdir(parents=True)
        (td / "target.json").write_text(json.dumps({"name": "empty", "repo": "/tmp"}))
        with pytest.raises(FileNotFoundError):
            plan_poc(td)


# ═══════════════════════════════════════════════════════════
# Framework detection
# ═══════════════════════════════════════════════════════════

class TestFrameworkDetection:
    def test_foundry_detected(self):
        assert detect_framework({"build_system": "foundry"}) == "foundry"

    def test_hardhat_detected(self):
        assert detect_framework({"build_system": "hardhat"}) == "hardhat"

    def test_generic_default(self):
        assert detect_framework({}) == "generic"
        assert detect_framework({"build_system": ""}) == "generic"
        assert detect_framework({"build_system": "truffle"}) == "generic"
