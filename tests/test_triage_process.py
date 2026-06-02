"""Test full triage pipeline creates expected output files."""

import json
import tempfile
from pathlib import Path
from auditbench.findings.collect import collect_findings
from auditbench.triage.models import NormalizedFinding
from auditbench.triage.dedupe import deduplicate_findings
from auditbench.triage.false_positive_gate import gate_false_positives
from auditbench.triage.severity_scorer import score_findings
from auditbench.triage.platform_gate import simulate_platform_rejection
from auditbench.triage.ranker import rank_findings as rank_findings_fn
from auditbench.triage.shortlist import write_shortlist


def test_full_pipeline_creates_all_files():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)

        # Create agent outputs
        outputs = target / "04_agent_outputs" / "deposit_withdraw"
        outputs.mkdir(parents=True)

        # Strong finding
        strong = (
            '```json\n'
            '{"findings": [{"title": "Reentrancy in withdraw", "severity": "Critical",\n'
            ' "confidence": "High", "affected_files": ["Vault.sol"],\n'
            ' "affected_functions": ["withdraw()"],\n'
            ' "root_cause": "External call before state change",\n'
            ' "attack_path": ["1. Deposit", "2. Call withdraw", "3. Re-enter drain"],\n'
            ' "impact": "Complete fund drain possible",\n'
            ' "evidence": ["line 42", "line 55"], "needs_poc": true}]}\n'
            '```'
        )
        (outputs / "math_precision.md").write_text(strong)

        # Duplicate finding (same bug, different agent)
        dup = (
            '```json\n'
            '{"findings": [{"title": "Withdraw reentrancy bug", "severity": "High",\n'
            ' "confidence": "High", "affected_files": ["Vault.sol"],\n'
            ' "affected_functions": ["withdraw()"],\n'
            ' "root_cause": "No reentrancy guard on withdraw",\n'
            ' "attack_path": ["1. Deposit", "2. Re-enter withdraw", "3. Drain"],\n'
            ' "impact": "Fund drain possible",\n'
            ' "evidence": ["line 42"], "needs_poc": true}]}\n'
            '```'
        )
        (outputs / "invariant.md").write_text(dup)

        # Weak admin-only finding
        weak = (
            '```json\n'
            '{"findings": [{"title": "Admin can withdraw funds", "severity": "Low",\n'
            ' "confidence": "Low", "affected_files": ["Vault.sol"],\n'
            ' "affected_functions": ["withdraw()"],\n'
            ' "root_cause": "Admin has permission to withdraw",\n'
            ' "attack_path": ["1. Admin calls withdraw"],\n'
            ' "impact": "Admin can take funds",\n'
            ' "evidence": [], "needs_poc": false}]}\n'
            '```'
        )
        (outputs / "access_control.md").write_text(weak)

        # Step 1: Collect
        raw_data = collect_findings(target)
        assert raw_data["total_findings"] == 3

        # Step 2: Normalize into model objects
        findings = []
        for rf in raw_data["findings"]:
            f = NormalizedFinding(
                finding_id=rf.get("finding_id", ""),
                title=rf.get("title", ""),
                severity=rf.get("severity", ""),
                confidence=rf.get("confidence", ""),
                shard_id=rf.get("shard_id", ""),
                agent=rf.get("agent", ""),
                affected_files=rf.get("affected_files", []),
                affected_functions=rf.get("affected_functions", []),
                root_cause=rf.get("root_cause", ""),
                attack_path=rf.get("attack_path", []),
                impact=rf.get("impact", ""),
                evidence=rf.get("evidence", []),
                needs_poc=rf.get("needs_poc", False),
            )
            findings.append(f)

        # Step 3: Dedupe
        findings = deduplicate_findings(findings)

        # Step 4: FP gate
        findings = gate_false_positives(findings)

        # Step 5: Score
        findings = score_findings(findings)

        # Step 6: Platform gate
        findings = simulate_platform_rejection(findings)

        # Verify all files can be written
        findings_dir = target / "05_findings"
        findings_dir.mkdir(parents=True, exist_ok=True)

        # Deduped
        (findings_dir / "deduped_findings.json").write_text(json.dumps({
            "total": len(findings),
            "findings": [f.to_dict() for f in findings],
        }, indent=2))

        # Triaged
        (findings_dir / "triaged_findings.json").write_text(json.dumps({
            "total": len(findings),
            "findings": [f.to_dict() for f in findings],
        }, indent=2))

        # Rank
        ranked = rank_findings_fn(findings)

        # Shortlist
        json_path, md_path = write_shortlist(ranked, findings_dir, top_n=5)

        # Verify all expected files exist
        assert (findings_dir / "raw_findings.json").exists()
        assert (findings_dir / "deduped_findings.json").exists()
        assert (findings_dir / "triaged_findings.json").exists()
        assert json_path.exists()
        assert md_path.exists()

        # General quality checks: Strongest finding should be first among candidates
        candidates = [f for f in ranked if f.triage_status not in ("weak_reject", "duplicate")]
        assert len(candidates) >= 1
        assert "Reentrancy" in candidates[0].title
        assert candidates[0].score >= 0
