"""Rejection checklist — assess whether a draft report is ready to submit."""

import json
from pathlib import Path
from datetime import datetime

from auditbench.reporting.models import ReportDraft, READINESS_STATUSES


CHECKLIST_ITEMS = [
    {
        "id": "scope_known",
        "question": "Is the target/platform scope known?",
        "fatal": True,
    },
    {
        "id": "asset_in_scope",
        "question": "Is the affected asset in scope?",
        "fatal": True,
    },
    {
        "id": "specific_file",
        "question": "Is there a specific affected file?",
        "fatal": False,
    },
    {
        "id": "specific_function",
        "question": "Is there a specific affected function?",
        "fatal": False,
    },
    {
        "id": "attacker_control",
        "question": "Is attacker control explained?",
        "fatal": False,
    },
    {
        "id": "attack_path_realistic",
        "question": "Is the attack path realistic?",
        "fatal": True,
    },
    {
        "id": "direct_impact",
        "question": "Is there direct security or financial impact?",
        "fatal": True,
    },
    {
        "id": "poc_or_validation",
        "question": "Is PoC present or validation status strong?",
        "fatal": False,
    },
    {
        "id": "best_practice_only",
        "question": "Is this NOT just best-practice advice?",
        "fatal": True,
    },
    {
        "id": "admin_only",
        "question": "Is this NOT admin-action-only?",
        "fatal": True,
    },
    {
        "id": "duplicate_risk",
        "question": "Is duplicate/known issue risk addressed?",
        "fatal": False,
    },
    {
        "id": "severity_justified",
        "question": "Is severity justified?",
        "fatal": False,
    },
    {
        "id": "assumptions_clear",
        "question": "Are assumptions clearly stated?",
        "fatal": False,
    },
    {
        "id": "repro_steps_clear",
        "question": "Are reproduction steps clear?",
        "fatal": False,
    },
    {
        "id": "not_speculative",
        "question": "Would a platform triager reject this as speculative?",
        "fatal": True,
    },
]


def build_checklist(report: ReportDraft) -> dict:
    """Assess a report draft against every checklist item.

    Returns a dict with the checklist items, their pass/fail/uncertain status,
    and a final decision.
    """
    items = []

    for citem in CHECKLIST_ITEMS:
        status, note = _evaluate(report, citem)
        items.append({
            "id": citem["id"],
            "question": citem["question"],
            "fatal": citem["fatal"],
            "status": status,  # "pass" | "fail" | "uncertain"
            "note": note,
        })

    # Count failures
    fatal_fails = [i for i in items if i["fatal"] and i["status"] == "fail"]
    nonfatal_fails = [i for i in items if not i["fatal"] and i["status"] == "fail"]

    if fatal_fails:
        decision = "DO_NOT_SUBMIT"
    elif nonfatal_fails and report.validation_status not in ("inconclusive",):
        decision = "NEEDS_MORE_EVIDENCE"
    elif nonfatal_fails and not report.proof_of_concept:
        decision = "NEEDS_POC"
    elif report.validation_status == "needs_manual_poc":
        decision = "NEEDS_POC"
    elif report.validation_status == "rejected":
        decision = "DO_NOT_SUBMIT"
    elif not nonfatal_fails and report.validation_status in ("validated",):
        decision = "READY_FOR_MANUAL_REVIEW"
    elif not fatal_fails:
        decision = "READY_FOR_MANUAL_REVIEW"
    else:
        decision = "NEEDS_MORE_EVIDENCE"

    return {
        "report_id": report.report_id,
        "finding_id": report.finding_id,
        "platform": report.platform,
        "items": items,
        "fatal_fails": [i["id"] for i in fatal_fails],
        "nonfatal_fails": [i["id"] for i in nonfatal_fails],
        "decision": decision,
        "checked_at": datetime.utcnow().isoformat() + "Z",
    }


def readiness_decision(report: ReportDraft, validation_result=None) -> str:
    """Conservative readiness decision for a report draft.

    Returns one of READINESS_STATUSES.
    """
    # If validation rejected the finding, DO NOT SUBMIT
    if validation_result and validation_result.status == "rejected":
        return "rejected_by_gate"

    # If finding has fatal rejection reasons, weak
    fatal_reasons = [
        "out_of_scope", "known_issue_risk", "duplicate_risk",
        "admin_action_only", "no_direct_security_impact",
        "speculative", "informational_only",
    ]
    if any(r in fatal_reasons for r in (report.rejection_risks or [])):
        return "weak_do_not_submit"

    # If no affected files/functions — weak
    if not report.affected_files and not report.affected_functions:
        return "weak_do_not_submit"

    # If no attack path AND no concrete impact — weak
    if not report.attack_path and not report.impact:
        return "weak_do_not_submit"

    # If validation is validated OR strong evidence, ready
    if validation_result and validation_result.status == "validated":
        return "ready_for_manual_review"
    if validation_result and validation_result.status == "inconclusive" and report.evidence_files:
        return "needs_more_evidence"

    # Good finding but no validation at all
    if (report.attack_path or len(report.affected_files) >= 1) and report.impact and report.severity in ("Critical", "High", "Medium"):
        if not validation_result:
            return "needs_poc"
        return "needs_more_evidence"

    # Has some evidence but no validation
    if report.evidence_files or validation_result:
        return "needs_more_evidence"

    return "needs_poc"


def _evaluate(report: ReportDraft, citem: dict) -> tuple[str, str]:
    """Evaluate a single checklist item against the report."""
    cid = citem["id"]

    if cid == "scope_known":
        if report.target and report.platform:
            return ("pass", f"Target ({report.target}) and platform ({report.platform}) are set.")
        return ("uncertain", "Target or platform missing from report metadata.")

    if cid == "asset_in_scope":
        if report.affected_assets or report.affected_files:
            return ("pass", f"Asset(s) identified: {len(report.affected_assets or report.affected_files)}")
        return ("fail", "No affected asset identified.")

    if cid == "specific_file":
        if report.affected_files:
            return ("pass", f"File(s): {', '.join(report.affected_files[:3])}")
        return ("fail", "No specific file identified.")

    if cid == "specific_function":
        if report.affected_functions:
            return ("pass", f"Function(s): {', '.join(report.affected_functions[:3])}")
        return ("fail", "No specific function identified.")

    if cid == "attacker_control":
        if report.attack_path:
            return ("pass", "Attack path present — implies attacker control.")
        return ("uncertain", "Need to verify attacker entry point is explained.")

    if cid == "attack_path_realistic":
        if report.attack_path:
            return ("pass", f"Attack path has {len(report.attack_path)} steps.")
        return ("fail", "No attack path provided.")

    if cid == "direct_impact":
        if report.impact:
            return ("pass", "Impact described.")
        return ("fail", "No direct security or financial impact described.")

    if cid == "poc_or_validation":
        if report.validation_status == "validated":
            return ("pass", "Finding validated via test execution.")
        if report.proof_of_concept:
            return ("pass", "PoC available.")
        return ("fail", "No PoC and validation status is not validated.")

    if cid == "best_practice_only":
        bp_patterns = ["best practice", "informational", "optimization"]
        if any(p in (report.title + report.summary + report.root_cause).lower() for p in bp_patterns):
            return ("fail", "Finding appears to be best-practice or optimization advice, not a security vulnerability.")
        return ("pass", "Finding describes a security issue, not just best practice.")

    if cid == "admin_only":
        admin_patterns = ["admin ", "owner ", "onlyadmin", "onlyowner", "governance", "onlyrole"]
        text = (report.title + report.summary + report.root_cause).lower()
        if "admin_action_only" in (report.rejection_risks or []):
            return ("fail", "Flagged as admin-action-only.")
        if any(p in text for p in admin_patterns) and not report.attack_path:
            return ("uncertain", "May involve admin-only actions — verify attacker doesn't need privileged role.")
        return ("pass", "Does not appear to require admin/owner privileges.")

    if cid == "duplicate_risk":
        if "duplicate_risk" in (report.rejection_risks or []) or "known_issue_risk" in (report.rejection_risks or []):
            return ("fail", "Duplicate or known-issue risk flagged.")
        return ("pass", "No duplicate risk reported.")

    if cid == "severity_justified":
        if report.severity in ("Critical", "High", "Medium", "Low", "Informational"):
            return ("pass", f"Severity set to: {report.severity}")
        return ("uncertain", "Severity not set or invalid.")

    if cid == "assumptions_clear":
        return ("pass", "Report format forces explicit sections for preconditions and remaining uncertainty.")

    if cid == "repro_steps_clear":
        if report.attack_path:
            return ("pass", "Reproduction steps provided in attack path.")
        if report.proof_of_concept:
            return ("pass", "PoC provides reproduction info.")
        return ("fail", "No clear reproduction steps.")

    if cid == "not_speculative":
        speculative_markers = ["might", "could", "possibly", "perhaps", "hypothetical", "theoretical"]
        if "speculative" in (report.rejection_risks or []):
            return ("fail", "Flagged as speculative.")
        summary_lower = (report.summary or "").lower()
        speculative_count = sum(1 for m in speculative_markers if m in summary_lower)
        if speculative_count >= 3 and not report.proof_of_concept:
            return ("fail", "Language is speculative (>2 hedge words) without a PoC.")
        return ("pass", "Language is direct and specific, not speculative.")

    return ("uncertain", "Could not evaluate this criterion.")


def write_checklist_report(target_dir: Path, report: ReportDraft, checklist: dict) -> Path:
    """Write a human-readable checklist markdown file.

    Returns the path to the written file.
    """
    checklist_dir = target_dir / "07_reports" / "rejection_checklists"
    checklist_dir.mkdir(parents=True, exist_ok=True)

    lines = [
        f"# Rejection Checklist — {report.finding_id}",
        "",
        f"**Platform:** {report.platform}  ",
        f"**Title:** {report.title}  ",
        f"**Severity:** {report.severity}  ",
        f"**Decision:** `{checklist['decision']}`",
        "",
        "---",
        "",
    ]

    for item in checklist["items"]:
        icon = {"pass": "✅", "fail": "❌", "uncertain": "⚠️"}.get(item["status"], "❓")
        fatal_badge = " **[FATAL]**" if item.get("fatal") else ""
        lines.append(f"{icon}{fatal_badge} **{item['question']}**")
        lines.append(f"  → {item['note']}")
        lines.append("")

    lines += [
        "---",
        "",
        f"_Generated at {checklist['checked_at']}_",
        "",
    ]

    path = checklist_dir / f"{report.platform}_{report.finding_id}_checklist.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path
