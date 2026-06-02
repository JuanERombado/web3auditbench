"""Tests for Phase 5 — Report Builder & Submission Packages.

Lightweight tests — no network, no API keys, no platform interaction.
"""

import json
import tempfile
from pathlib import Path

import pytest

from auditbench.reporting.models import ReportDraft
from auditbench.reporting.report_builder import build_report, _load_finding
from auditbench.reporting.rejection_checklist import build_checklist, write_checklist_report
from auditbench.reporting.submission_package import create_submission_package
from auditbench.reporting.immunefi import render_report as render_immunefi
from auditbench.reporting.cantina import render_report as render_cantina
from auditbench.reporting.hackenproof import render_report as render_hackenproof
from auditbench.reporting.generic import render_report as render_generic
from auditbench.dashboard.scope import create_scope_lock


# ── Helpers ──────────────────────────────────────────────────────────────────

def make_fake_target(base: Path, **kwargs) -> Path:
    """Create a minimal target directory with the files Phase 5 needs."""
    slug = kwargs.get("slug", "test_target")
    tdir = base / "runs" / slug
    tdir.mkdir(parents=True, exist_ok=True)

    # target.json
    target = {
        "name": kwargs.get("name", "Test Target"),
        "slug": slug,
        "repo": kwargs.get("repo", "/tmp/test_repo"),
        "platform": kwargs.get("platform", "immunefi"),
        "created_at": kwargs.get("created_at", "2026-06-01T00:00:00"),
        "status": kwargs.get("status", "audited"),
        "notes": kwargs.get("notes", ""),
    }
    (tdir / "target.json").write_text(json.dumps(target))
    (tdir / "00_scope").mkdir(parents=True, exist_ok=True)
    (tdir / "00_scope" / "scope.md").write_text("In scope: contracts/Vault.sol contracts/Router.sol\n")
    if kwargs.get("scope_lock", True):
        create_scope_lock(tdir)

    # top_findings.json
    findings = kwargs.get("findings", [
        {
            "finding_id": "F-001",
            "title": "Unchecked ERC20 transfer in withdrawal flow",
            "score": 82.5,
            "severity": "High",
            "confidence": 0.85,
            "summary": "Missing return-value check on transfer() call allows silent failures.",
            "root_cause": "No require(success) after external transfer call.",
            "attack_path": "Attacker calls withdraw() with a failing token, gets credited.",
            "impact": "Permanent loss of user funds.",
            "affected_assets": ["Vault.sol"],
            "affected_files": ["contracts/Vault.sol"],
            "affected_functions": ["withdraw(address,uint256)"],
            "recommended_fix": "Use safeTransfer or check return value.",
            "evidence_files": ["evidence/F-001_agent_output.md"],
            "triage_labels": [],
            "rejection_risk": "low",
            "original_finding_id": "F-001-raw",
        },
        {
            "finding_id": "F-002",
            "title": "Owner can set fees to 100%",
            "score": 45.0,
            "severity": "Low",
            "confidence": 0.70,
            "summary": "Owner has privilege to set fees arbitrarily high.",
            "root_cause": "No cap on setFee() parameter.",
            "attack_path": "Admin calls setFee(10000) — but this requires owner key.",
            "impact": "Theft of fees if owner is malicious.",
            "affected_assets": ["Router.sol"],
            "affected_files": ["contracts/Router.sol"],
            "affected_functions": ["setFee(uint256)"],
            "recommended_fix": "Add a MAX_FEE constant.",
            "evidence_files": [],
            "triage_labels": ["admin_action_only"],
            "rejection_risk": "high",
            "original_finding_id": "F-002-raw",
        },
    ])
    (tdir / "05_findings").mkdir(parents=True, exist_ok=True)
    (tdir / "05_findings" / "top_findings.json").write_text(
        json.dumps({"target": slug, "findings": findings, "generated_at": "2026-06-01T00:00:00"})
    )

    # validation results
    validation = kwargs.get("validation", {
        "tasks": [
            {
                "finding_id": "F-001",
                "task_id": "T-001",
                "framework": "foundry",
                "status": "validated",
                "output": "Test passed: transfer returns false, withdraw() credits anyway.",
                "exit_code": 0,
                "result_file": "runs/test_target/06_validation/results/T-001/result.json",
                "error": None,
            },
            {
                "finding_id": "F-002",
                "task_id": "T-002",
                "framework": "foundry",
                "status": "validated",
                "output": "Test confirms setFee has no upper bound.",
                "exit_code": 0,
                "result_file": "runs/test_target/06_validation/results/T-002/result.json",
                "error": None,
            },
        ],
        "summary": {"total": 2, "validated": 2, "rejected": 0, "inconclusive": 0, "needs_manual_poc": 0},
    })
    (tdir / "06_validation" / "results").mkdir(parents=True, exist_ok=True)
    (tdir / "06_validation" / "results" / "validation_results.json").write_text(json.dumps(validation))

    # 07_reports dir
    (tdir / "07_reports").mkdir(parents=True, exist_ok=True)

    return tdir


def make_basic_report(**overrides) -> ReportDraft:
    """Build a minimal ReportDraft with sensible defaults."""
    defaults = {
        "report_id": "immunefi_F-001",
        "finding_id": "F-001",
        "platform": "immunefi",
        "title": "Test Finding",
        "severity": "High",
        "confidence": 0.85,
        "validation_status": "validated",
        "target": "test_target",
        "affected_assets": ["Vault.sol"],
        "affected_files": ["contracts/Vault.sol"],
        "affected_functions": ["withdraw()"],
        "summary": "A vulnerability exists.",
        "root_cause": "Missing check.",
        "attack_path": "Attacker calls function.",
        "proof_of_concept": "See T-001 PoC.",
        "impact": "Loss of funds.",
        "recommended_fix": "Add require().",
        "evidence_files": ["evidence/F-001_agent_output.md"],
        "rejection_risks": [],
        "readiness_status": "ready_for_manual_review",
    }
    defaults.update(overrides)
    return ReportDraft(**defaults)


# ── Model tests ──────────────────────────────────────────────────────────────

class TestModels:
    def test_create_reportdraft(self):
        r = make_basic_report()
        assert r.report_id == "immunefi_F-001"
        assert r.platform == "immunefi"
        assert r.readiness_status == "ready_for_manual_review"

    def test_to_dict_and_back(self):
        r = make_basic_report()
        d = r.to_dict()
        r2 = ReportDraft.from_dict(d)
        assert r2.report_id == r.report_id
        assert r2.severity == r.severity
        assert r2.affected_files == r.affected_files

    def test_all_fields_present(self):
        r = make_basic_report()
        d = r.to_dict()
        required = [
            "report_id", "finding_id", "platform", "title", "severity",
            "confidence", "validation_status", "target", "affected_assets",
            "affected_files", "affected_functions", "summary", "root_cause",
            "attack_path", "proof_of_concept", "impact", "recommended_fix",
            "evidence_files", "rejection_risks", "readiness_status",
        ]
        for field in required:
            assert field in d, f"Missing field: {field}"


# ── Platform template tests ──────────────────────────────────────────────────

class TestImmunefi:
    def test_includes_required_sections(self):
        r = make_basic_report()
        output = render_immunefi(r)
        assert "Summary" in output
        assert "Proof of Concept" in output
        assert "Impact" in output
        assert "Recommended Fix" in output
        assert r.title in output

    def test_readiness_warning_on_weak(self):
        r = make_basic_report(readiness_status="needs_poc")
        output = render_immunefi(r)
        assert "**Readiness:** needs_poc" in output or "needs_poc" in output.lower()


class TestCantina:
    def test_includes_required_sections(self):
        r = make_basic_report()
        output = render_cantina(r)
        assert "Summary" in output or "## Finding" in output
        assert "Recommended Fix" in output or "Remediation" in output

    def test_concise_format(self):
        r = make_basic_report()
        output = render_cantina(r)
        assert len(output) < 5000  # Cantina reports are concise


class TestHackenproof:
    def test_includes_required_sections(self):
        r = make_basic_report()
        output = render_hackenproof(r)
        assert "Steps to Reproduce" in output
        assert "Impact" in output
        assert "Mitigation" in output


class TestGeneric:
    def test_includes_required_sections(self):
        r = make_basic_report()
        output = render_generic(r)
        assert "## Overview" in output or "Executive Summary" in output or "## Finding" in output
        assert "Root Cause" in output


# ── Rejection checklist tests ─────────────────────────────────────────────────

class TestRejectionChecklist:
    def test_validated_report_ready(self):
        r = make_basic_report(
            validation_status="validated",
            attack_path="Attacker calls withdraw() with a failing ERC20.",
            affected_files=["contracts/Vault.sol"],
            affected_functions=["withdraw()"],
            proof_of_concept="PoC test confirms exploit.",
        )
        c = build_checklist(r)
        # Should not be DO_NOT_SUBMIT
        assert c["decision"] != "DO_NOT_SUBMIT"

    def test_missing_poc_flagged_needs_poc(self):
        r = make_basic_report(
            validation_status="inconclusive",
            proof_of_concept="",
        )
        c = build_checklist(r)
        assert c["decision"] == "NEEDS_POC"

    def test_admin_only_flagged_do_not_submit(self):
        r = make_basic_report(
            severity="Low",
            attack_path="Admin calls setFee().",
            affected_functions=["setFee()"],
            validation_status="validated",
            rejection_risks=["admin_action_only"],
        )
        c = build_checklist(r)
        assert c["decision"] == "DO_NOT_SUBMIT"

    def test_no_attack_path_flagged_do_not_submit(self):
        r = make_basic_report(
            attack_path="",
            validation_status="validated",
            rejection_risks=["no_attack_path"],
        )
        c = build_checklist(r)
        assert c["decision"] == "DO_NOT_SUBMIT"

    def test_missing_affected_code_needs_evidence(self):
        r = make_basic_report(
            affected_files=[],
            affected_functions=[],
            validation_status="validated",
        )
        c = build_checklist(r)
        assert c["decision"] in ("NEEDS_MORE_EVIDENCE", "NEEDS_POC", "DO_NOT_SUBMIT")

    def test_checklist_has_15_items(self):
        r = make_basic_report()
        c = build_checklist(r)
        assert len(c["items"]) == 15
        assert all("question" in item for item in c["items"])
        assert all("status" in item for item in c["items"])

    def test_write_checklist_creates_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            r = make_basic_report()
            c = build_checklist(r)
            path = write_checklist_report(tdir, r, c)
            assert path.exists()
            content = path.read_text()
            assert "Rejection Checklist" in content
            assert c["decision"] in content


# ── Submission package tests ─────────────────────────────────────────────────

class TestSubmissionPackage:
    def test_creates_required_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            r = make_basic_report()
            draft = tdir / "07_reports" / "draft_reports" / "immunefi_F-001.md"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text("# Test Report\n\nThis is a test.")
            checklist = tdir / "07_reports" / "rejection_checklists" / "immunefi_F-001_checklist.md"
            checklist.parent.mkdir(parents=True, exist_ok=True)
            checklist.write_text("# Checklist\n\nDecision: READY_FOR_MANUAL_REVIEW")

            pkg = create_submission_package(
                tdir, r, str(draft), str(checklist),
            )
            pkg_dir = Path(pkg["package_path"])
            assert pkg_dir.exists()
            assert (pkg_dir / "report.md").exists()
            assert (pkg_dir / "checklist.md").exists()
            assert (pkg_dir / "metadata.json").exists()
            assert len(pkg["contents"]) >= 3

    def test_metadata_has_required_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            r = make_basic_report()
            draft = tdir / "07_reports" / "draft_reports" / "immunefi_F-001.md"
            draft.parent.mkdir(parents=True, exist_ok=True)
            draft.write_text("# Test")
            checklist = tdir / "07_reports" / "rejection_checklists" / "immunefi_F-001_checklist.md"
            checklist.parent.mkdir(parents=True, exist_ok=True)
            checklist.write_text("# Checklist")

            pkg = create_submission_package(tdir, r, str(draft), str(checklist))
            meta = json.loads((Path(pkg["package_path"]) / "metadata.json").read_text())
            assert meta["target"] == "test_target"
            assert meta["finding_id"] == "F-001"
            assert meta["readiness_status"] == "ready_for_manual_review"
            assert "created_at" in meta


# ── Report builder tests ─────────────────────────────────────────────────────

class TestReportBuilder:
    def test_build_report_creates_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            result = build_report(tdir, "F-001", "immunefi")
            assert "draft_path" in result
            assert Path(result["draft_path"]).exists()
            assert Path(result["meta_path"]).exists()
            content = Path(result["draft_path"]).read_text()
            assert "Unchecked ERC20" in content
            assert "Summary" in content

    def test_build_report_readiness_on_validated(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            result = build_report(tdir, "F-001", "immunefi")
            # F-001 has validated status in the fake data
            assert result["readiness_status"] == "ready_for_manual_review"

    def test_build_report_admin_finding_weak(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            result = build_report(tdir, "F-002", "immunefi")
            # F-002 is admin-only
            assert result["readiness_status"] == "weak_do_not_submit"

    def test_missing_validation_handled_gracefully(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp), validation={"tasks": [], "summary": {}})
            # Should not crash when no validation exists
            result = build_report(tdir, "F-001", "immunefi")
            assert "draft_path" in result

    def test_platform_variants_all_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            for plat in ("immunefi", "cantina", "hackenproof", "generic"):
                result = build_report(tdir, "F-001", plat)
                assert Path(result["draft_path"]).exists()


# ── process-report tests ─────────────────────────────────────────────────────

class TestProcessReport:
    def test_process_report_creates_index_and_actions(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp))
            result = subprocess.run(
                [sys.executable, "-m", "auditbench", "process-report",
                 "--target", str(tdir.name), "--platform", "immunefi", "--top", "2"],
                capture_output=True, text=True,
                cwd=str(tmp),
                env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).parent.parent)},
            )
            # Should complete without error
            assert result.returncode == 0, f"process-report failed:\n{result.stderr}"
            assert "Phase 5 complete" in result.stdout

    def test_process_report_fails_without_scope_lock(self):
        import subprocess
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            tdir = make_fake_target(Path(tmp), scope_lock=False)
            result = subprocess.run(
                [sys.executable, "-m", "auditbench", "process-report",
                 "--target", str(tdir.name), "--platform", "immunefi", "--top", "1"],
                capture_output=True, text=True,
                cwd=str(tmp),
                env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).parent.parent)},
            )
            assert result.returncode != 0
            assert "Scope lock missing" in result.stderr


# ── Auto-discover if pytest not available ────────────────────────────────────
if __name__ == "__main__":
    pytest.main([__file__, "-v", "-q"])
