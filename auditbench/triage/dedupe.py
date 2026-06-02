"""Deduplicate findings using deterministic similarity — no ML dependency."""

import re
import hashlib
from typing import List

from auditbench.triage.models import NormalizedFinding


def _normalize_title(title: str) -> str:
    """Normalize a finding title for comparison."""
    t = title.lower().strip()
    t = re.sub(r"[^a-z0-9 ]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _title_similarity(a: str, b: str) -> float:
    """Simple word-overlap similarity between two titles."""
    if not a or not b:
        return 0.0
    words_a = set(_normalize_title(a).split())
    words_b = set(_normalize_title(b).split())
    if not words_a or not words_b:
        return 0.0
    intersection = words_a & words_b
    union = words_a | words_b
    return len(intersection) / len(union) if union else 0.0


def _files_overlap(a: NormalizedFinding, b: NormalizedFinding) -> int:
    """Count overlapping affected files."""
    set_a = {f.lower() for f in a.affected_files}
    set_b = {f.lower() for f in b.affected_files}
    return len(set_a & set_b)


def _functions_overlap(a: NormalizedFinding, b: NormalizedFinding) -> int:
    """Count overlapping affected functions."""
    set_a = {f.lower() for f in a.affected_functions}
    set_b = {f.lower() for f in b.affected_functions}
    return len(set_a & set_b)


def _category_match(a: NormalizedFinding, b: NormalizedFinding) -> bool:
    """Check if root cause keywords overlap."""
    keywords_a = set(re.findall(r'[a-z]+', (a.root_cause or "").lower()))
    keywords_b = set(re.findall(r'[a-z]+', (b.root_cause or "").lower()))
    stopwords = {'the', 'a', 'an', 'is', 'of', 'to', 'in', 'and', 'or', 'not',
                 'it', 'be', 'on', 'at', 'by', 'for', 'with', 'this', 'that',
                 'from', 'are', 'was', 'were', 'can', 'has', 'have', 'no',
                 'its', 'but', 'if', 'as', 'so', 'do', 'does', 'did'}
    meaningful_a = keywords_a - stopwords
    meaningful_b = keywords_b - stopwords
    if not meaningful_a or not meaningful_b:
        return False
    return bool(meaningful_a & meaningful_b)


def _pick_stronger(a: NormalizedFinding, b: NormalizedFinding) -> NormalizedFinding:
    """Pick the stronger of two findings as the representative."""
    score_a = (len(a.evidence) * 10 + len(a.affected_files) * 5 +
               len(a.affected_functions) * 5 + len(a.attack_path) * 8)
    score_b = (len(b.evidence) * 10 + len(b.affected_files) * 5 +
               len(b.affected_functions) * 5 + len(b.attack_path) * 8)
    return a if score_a >= score_b else b


def deduplicate_findings(findings: List[NormalizedFinding]) -> List[NormalizedFinding]:
    """Group likely duplicates, assign duplicate_group_id, keep strongest per group.

    Uses simple deterministic similarity:
    - Normalized title word overlap >= 0.5
    - Overlapping affected files >= 1
    - Overlapping affected functions >= 1
    - Same shard_id
    - Overlapping root cause keywords

    Returns the list with duplicate_group_id set and duplicates marked as triage_status='duplicate'.
    """
    if not findings:
        return []

    n = len(findings)
    parent = list(range(n))

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(x, y):
        rx, ry = find(x), find(y)
        if rx != ry:
            parent[rx] = ry

    for i in range(n):
        for j in range(i + 1, n):
            a = findings[i]
            b = findings[j]

            # Normalized title similarity
            title_sim = _title_similarity(a.title, b.title)

            # File overlap
            file_overlap = _files_overlap(a, b)

            # Function overlap
            func_overlap = _functions_overlap(a, b)

            # Same shard
            same_shard = a.shard_id and b.shard_id and a.shard_id == b.shard_id

            # Category match
            cat_match = _category_match(a, b)

            # Scoring: combine signals
            signals = 0
            if title_sim >= 0.5:
                signals += 2
            if file_overlap >= 1:
                signals += 2
            if func_overlap >= 1:
                signals += 2
            if same_shard and cat_match:
                signals += 2
            if title_sim >= 0.7 and file_overlap >= 1:
                signals += 2

            if signals >= 3:
                union(i, j)

    # Build groups
    groups = {}
    for i in range(n):
        root = find(i)
        groups.setdefault(root, []).append(i)

    # Assign group IDs and pick strongest
    for root, indices in groups.items():
        group_id = hashlib.md5(
            "-".join(sorted(str(i) for i in indices)).encode()
        ).hexdigest()[:8]

        best_idx = indices[0]
        for idx in indices[1:]:
            best = findings[best_idx]
            if best.triage_status == "duplicate":
                best_idx = idx
            else:
                stronger = _pick_stronger(findings[best_idx], findings[idx])
                best_idx = best_idx if stronger is findings[best_idx] else idx

        for idx in indices:
            findings[idx].duplicate_group_id = group_id
            if idx != best_idx:
                findings[idx].triage_status = "duplicate"

    # Remove pure duplicates, keep only representatives
    result = [f for f in findings if f.triage_status != "duplicate"]

    return result
