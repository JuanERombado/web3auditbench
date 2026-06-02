"""Test deduplication logic."""

from auditbench.triage.models import NormalizedFinding
from auditbench.triage.dedupe import deduplicate_findings


def _make(title, files=None, funcs=None, root_cause="", shard_id="shard-1", attack_path=None):
    return NormalizedFinding(
        finding_id="",
        title=title,
        affected_files=files or [],
        affected_functions=funcs or [],
        root_cause=root_cause,
        shard_id=shard_id,
        attack_path=attack_path or [],
    )


def test_no_findings():
    assert deduplicate_findings([]) == []


def test_single_finding():
    findings = [_make("Reentrancy in withdraw")]
    result = deduplicate_findings(findings)
    assert len(result) == 1
    assert result[0].triage_status != "duplicate"


def test_identical_titles_grouped():
    findings = [
        _make("Reentrancy in withdraw", files=["Vault.sol"], funcs=["withdraw()"]),
        _make("Reentrancy in withdraw", files=["Vault.sol"], funcs=["withdraw()"]),
    ]
    result = deduplicate_findings(findings)
    assert len(result) == 1
    assert result[0].triage_status != "duplicate"
    assert result[0].duplicate_group_id


def test_similar_titles_with_files_grouped():
    findings = [
        _make("Reentrancy in withdraw function",
              files=["Vault.sol"], funcs=["withdraw()"],
              root_cause="missing reentrancy guard in withdraw"),
        _make("Withdraw reentrancy bug",
              files=["Vault.sol"], funcs=["withdraw()"],
              root_cause="no reentrancy protection on withdraw path"),
    ]
    result = deduplicate_findings(findings)
    assert len(result) == 1
    assert result[0].triage_status != "duplicate"


def test_different_bugs_not_grouped():
    findings = [
        _make("Reentrancy in withdraw", files=["Vault.sol"], funcs=["withdraw()"],
              root_cause="no reentrancy guard"),
        _make("Oracle manipulation in getPrice", files=["Oracle.sol"], funcs=["getPrice()"],
              root_cause="spot price dependency"),
    ]
    result = deduplicate_findings(findings)
    assert len(result) == 2
    assert all(f.triage_status != "duplicate" for f in result)


def test_stronger_finding_kept():
    findings = [
        _make("Weak reentrancy", files=["Vault.sol"], funcs=["withdraw()"],
              root_cause="reentrancy"),
        _make("Strong reentrancy", files=["Vault.sol", "Router.sol"],
              funcs=["withdraw()", "transfer()"],
              root_cause="reentrancy in withdraw flow"),
    ]
    result = deduplicate_findings(findings)
    assert len(result) == 1
    assert "Strong" in result[0].title
