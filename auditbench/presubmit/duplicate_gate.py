"""Duplicate/known-issue sweep across local notes and target artifacts."""

import json
import re
from pathlib import Path
from auditbench.presubmit.models import GateResult, PresubmitFindingInput

FATAL_WORDS = ["known issue", "prior report", "duplicate", "spearbit", "already reported", "known finding"]


def run_duplicate_gate(inp: PresubmitFindingInput, out_dir: Path) -> GateResult:
    out_dir.mkdir(parents=True, exist_ok=True)
    target_dir = out_dir.parent
    terms = _terms(inp)
    hits = []
    search_roots = [target_dir]
    for extra in [Path("BugBountyVault/lessons-learned"), Path.home() / "BugBountyVault" / "lessons-learned"]:
        if extra.exists():
            search_roots.append(extra)
    for root in search_roots:
        for p in root.glob("**/*"):
            if not p.is_file() or p.suffix.lower() not in {".md", ".txt", ".json"}:
                continue
            if str(out_dir) in str(p):
                continue
            try:
                txt = p.read_text(errors="ignore")
            except Exception:
                continue
            low = txt.lower()
            score = sum(1 for t in terms if t and t.lower() in low)
            if score and (score >= min(2, len(terms)) or inp.title.lower() in low):
                fatal = any(w in low for w in FATAL_WORDS)
                hits.append((p, fatal, score))
    if any(f for _, f, _ in hits):
        result = GateResult("duplicate", "fail", ["DUPLICATE_RISK_FATAL: exact/strong known-issue match found in local notes or artifacts."], [str(p) for p, _, _ in hits[:20]], ["Do not submit; preserve as known issue/lesson."])
    elif hits:
        result = GateResult("duplicate", "warning", ["Potential duplicate/known-issue overlap found; private platform findings may remain invisible."], [str(p) for p, _, _ in hits[:20]], ["Manually compare root cause and affected path before submission."])
    else:
        result = GateResult("duplicate", "pass", ["No local exact known-issue match found; residual private-platform duplicate risk remains."], [], [])
    (out_dir / "duplicate_sweep.md").write_text(_render(result, terms) + "\n", encoding="utf-8")
    return result


def _terms(inp: PresubmitFindingInput) -> list[str]:
    terms = [inp.title]
    terms.extend(inp.affected_files)
    terms.extend(inp.affected_functions)
    words = re.findall(r"[A-Za-z][A-Za-z0-9_]{4,}", inp.title)
    terms.extend(words[:5])
    return [t for t in dict.fromkeys(terms) if t]


def _render(result: GateResult, terms: list[str]) -> str:
    return f"# Duplicate Sweep\n\nStatus: **{result.status}**\n\nSearch terms: {', '.join(terms)}\n\n## Reasons\n" + "\n".join(f"- {r}" for r in result.reasons) + "\n\n## Evidence\n" + "\n".join(f"- {e}" for e in result.evidence)
