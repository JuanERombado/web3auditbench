"""Test findings collection (robustness)."""

import json
import tempfile
from pathlib import Path
from auditbench.findings.collect import collect_findings, _extract_json_blocks, _infer_shard_agent_from_path


def test_extract_json_block_fenced():
    text = 'Here is my finding:\n```json\n{"title": "Reentrancy", "severity": "High"}\n```'
    blocks = _extract_json_blocks(text)
    assert len(blocks) == 1
    assert blocks[0]["title"] == "Reentrancy"


def test_extract_json_block_no_fence():
    text = 'Finding: {"title": "Oracle manipulation", "severity": "Critical"}'
    blocks = _extract_json_blocks(text)
    assert any(b.get("title") == "Oracle manipulation" for b in blocks)


def test_extract_multiple_json_blocks():
    text = '```json\n{"title": "Bug 1", "severity": "High"}\n```\nSome text.\n```json\n{"title": "Bug 2", "severity": "Medium"}\n```'
    blocks = _extract_json_blocks(text)
    assert len(blocks) >= 2


def test_extract_malformed_json():
    text = '```json\n{"title": "Bad JSON", "severity": "High",}\n```'
    blocks = _extract_json_blocks(text)
    # Should handle trailing comma gracefully
    assert len(blocks) >= 1


def test_infer_shard_agent():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        outputs = target / "04_agent_outputs" / "deposit_withdraw" / "math_precision.md"
        outputs.parent.mkdir(parents=True)
        outputs.write_text("test")
        shard_id, agent = _infer_shard_agent_from_path(outputs, target)
        assert shard_id == "deposit_withdraw"
        assert agent == "math_precision"


def test_collect_parses_agent_output():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        outputs = target / "04_agent_outputs" / "deposit_withdraw"
        outputs.mkdir(parents=True)

        agent_output = '## Findings\n```json\n{\n  "findings": [\n    {"title": "Reentrancy", "severity": "Critical", "confidence": "High",\n     "affected_files": ["Vault.sol"], "affected_functions": ["withdraw()"],\n     "root_cause": "State change after external call",\n     "attack_path": ["1. Deposit", "2. Withdraw re-entering", "3. Drain"],\n     "impact": "Complete fund drain",\n     "evidence": ["Line 42: call() before update"],\n     "needs_poc": true}\n  ]\n}\n```'
        (outputs / "math_precision.md").write_text(agent_output)

        result = collect_findings(target)
        assert result["total_files_scanned"] == 1
        assert result["total_findings"] == 1
        assert result["findings"][0]["title"] == "Reentrancy"
        assert result["findings"][0]["shard_id"] == "deposit_withdraw"
        assert result["findings"][0]["agent"] == "math_precision"


def test_collect_handles_malformed_json_gracefully():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        outputs = target / "04_agent_outputs" / "oracle_pricing"
        outputs.mkdir(parents=True)

        malformed = "No JSON block at all, just some rambling about something.\nThe user could maybe exploit this but I'm not sure."
        (outputs / "economic_security.md").write_text(malformed)

        result = collect_findings(target)
        assert result["total_files_scanned"] >= 1
        assert result["total_findings"] >= 0
        raw_path = target / "05_findings" / "raw_findings.json"
        assert raw_path.exists()


def test_collect_empty_outputs():
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp)
        outputs = target / "04_agent_outputs"
        outputs.mkdir(parents=True)
        result = collect_findings(target)
        assert result["total_files_scanned"] == 0
        assert result["total_findings"] == 0
