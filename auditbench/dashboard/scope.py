"""Scope lock creation and verification."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from auditbench.dashboard.events import utc_now


SCOPE_LOCK_NAME = "SCOPE_LOCK.md"
SCOPE_MANIFEST_NAME = "scope_manifest.json"


def scope_dir(target_dir: Path) -> Path:
    return Path(target_dir) / "00_scope"


def scope_lock_path(target_dir: Path) -> Path:
    return scope_dir(target_dir) / SCOPE_LOCK_NAME


def scope_manifest_path(target_dir: Path) -> Path:
    return scope_dir(target_dir) / SCOPE_MANIFEST_NAME


def load_scope_manifest(target_dir: Path) -> dict[str, Any] | None:
    path = scope_manifest_path(target_dir)
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def compute_scope_hash(manifest: dict[str, Any]) -> str:
    """Return deterministic SHA-256 hash for scope content."""
    canonical = {
        k: v for k, v in manifest.items()
        if k not in {"scope_hash", "created_at"}
    }
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def create_scope_lock(target_dir: Path) -> dict[str, Any]:
    """Create SCOPE_LOCK.md and scope_manifest.json for a target."""
    target_dir = Path(target_dir)
    scope_dir(target_dir).mkdir(parents=True, exist_ok=True)
    target = _load_target(target_dir)
    raw_scope = _read_raw_scope(target_dir)
    parsed = _parse_scope_text(raw_scope)

    manifest = {
        "target": target.get("name", target_dir.name),
        "platform": target.get("platform", ""),
        "bounty_url": target.get("bounty_url", "") or _first(parsed["urls"]),
        "source_paths": _unique([target.get("repo", "")] + parsed["paths"]),
        "in_scope_repos": parsed["repos"],
        "in_scope_files": parsed["files"],
        "in_scope_addresses": parsed["addresses"],
        "out_of_scope": parsed["sections"].get("out_of_scope", []),
        "prohibited_testing": parsed["sections"].get("prohibited_testing", []),
        "severity_rules": parsed["sections"].get("severity_rules", []),
        "known_issues": parsed["sections"].get("known_issues", []),
        "raw_scope_text": raw_scope,
        "created_at": utc_now(),
    }
    manifest["scope_hash"] = compute_scope_hash(manifest)

    scope_manifest_path(target_dir).write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    scope_lock_path(target_dir).write_text(_render_scope_lock(manifest), encoding="utf-8")
    return manifest


def verify_scope(target_dir: Path) -> dict[str, Any]:
    """Check for a scope lock and mismatched scope hashes in later artifacts."""
    target_dir = Path(target_dir)
    manifest = load_scope_manifest(target_dir)
    result = {
        "status": "missing",
        "scope_hash": "",
        "missing_scope_lock": not scope_lock_path(target_dir).exists(),
        "missing_manifest": manifest is None,
        "checked": [],
        "mismatches": [],
        "missing_hash": [],
    }
    if not manifest:
        return result

    expected = manifest.get("scope_hash", "")
    result["scope_hash"] = expected
    result["status"] = "ok"
    for path in _artifact_paths(target_dir):
        rel = _rel(target_dir, path)
        result["checked"].append(rel)
        found = _extract_scope_hash(path)
        if not found:
            result["missing_hash"].append(rel)
        elif found != expected:
            result["mismatches"].append({"path": rel, "scope_hash": found})
    if result["missing_scope_lock"] or result["mismatches"]:
        result["status"] = "failed"
    elif result["missing_hash"]:
        result["status"] = "warning"
    return result


def require_scope_lock(target_dir: Path) -> dict[str, Any]:
    manifest = load_scope_manifest(target_dir)
    if not manifest or not scope_lock_path(target_dir).exists():
        raise FileNotFoundError(
            "Scope lock missing. Run 'python -m auditbench lock-scope --target <target>' first."
        )
    verify = verify_scope(target_dir)
    if verify["mismatches"]:
        raise RuntimeError(f"Scope hash mismatch detected: {verify['mismatches']}")
    return manifest


def _load_target(target_dir: Path) -> dict[str, Any]:
    path = target_dir / "target.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _read_raw_scope(target_dir: Path) -> str:
    for name in ("scope.md", "SCOPE.md", "scope.txt"):
        path = scope_dir(target_dir) / name
        if path.exists():
            return path.read_text(encoding="utf-8", errors="replace")
    return ""


def _parse_scope_text(text: str) -> dict[str, Any]:
    urls = re.findall(r"https?://[^\s)>\]]+", text)
    addresses = re.findall(r"0x[a-fA-F0-9]{40}", text)
    paths = re.findall(r"[\w./-]+\.(?:sol|rs|ts|js|move|cairo|go|py)", text)
    repos = [u for u in urls if "github.com" in u.lower() or "gitlab.com" in u.lower()]
    sections = {
        "out_of_scope": _section_lines(text, ["out of scope", "out-of-scope"]),
        "prohibited_testing": _section_lines(text, ["prohibited", "testing rules", "prohibited testing"]),
        "severity_rules": _section_lines(text, ["severity", "reward", "impact"]),
        "known_issues": _section_lines(text, ["known issue", "known issues", "prior audit"]),
    }
    return {
        "urls": _unique(urls),
        "addresses": _unique(addresses),
        "paths": _unique(paths),
        "files": _unique(paths),
        "repos": _unique(repos),
        "sections": sections,
    }


def _section_lines(text: str, labels: list[str]) -> list[str]:
    lines = text.splitlines()
    collected: list[str] = []
    active = False
    for line in lines:
        stripped = line.strip()
        lower = stripped.lower().strip("#:- ")
        is_heading = stripped.startswith("#") or (stripped and stripped[-1:] == ":")
        if is_heading and active and any(ch.isalpha() for ch in stripped):
            if not any(label in lower for label in labels):
                active = False
        if any(label in lower for label in labels):
            active = True
            continue
        if active and stripped:
            collected.append(stripped.lstrip("-* "))
    return _unique(collected[:100])


def _artifact_paths(target_dir: Path) -> list[Path]:
    patterns = [
        "02_shards/*/manifest.json",
        "03_agent_bundles/*/*.md",
        "05_findings/*.json",
        "06_validation/**/*.json",
        "07_reports/**/*.json",
        "08_presubmit/*.json",
        "agent_runs/*.json",
    ]
    paths: list[Path] = []
    for pattern in patterns:
        paths.extend(p for p in target_dir.glob(pattern) if p.is_file())
    return sorted(paths)


def _extract_scope_hash(path: Path) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""
    if path.suffix == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            return ""
        return _find_hash(data)
    match = re.search(r"Scope Hash:\**\s*`?([a-fA-F0-9]{64})`?", text)
    return match.group(1) if match else ""


def _find_hash(value: Any) -> str:
    if isinstance(value, dict):
        if isinstance(value.get("scope_hash"), str):
            return value["scope_hash"]
        for child in value.values():
            found = _find_hash(child)
            if found:
                return found
    if isinstance(value, list):
        for child in value:
            found = _find_hash(child)
            if found:
                return found
    return ""


def _render_scope_lock(manifest: dict[str, Any]) -> str:
    def block(title: str, items: list[str]) -> list[str]:
        lines = [f"## {title}", ""]
        if items:
            lines.extend(f"- {item}" for item in items)
        else:
            lines.append("- None recorded")
        lines.append("")
        return lines

    lines = [
        "# AuditBench Scope Lock",
        "",
        f"Target: {manifest.get('target', '')}",
        f"Platform: {manifest.get('platform', '')}",
        f"Bounty URL: {manifest.get('bounty_url', '')}",
        f"Created: {manifest.get('created_at', '')}",
        f"Scope Hash: {manifest.get('scope_hash', '')}",
        "",
    ]
    lines += block("In-Scope Repos", manifest.get("in_scope_repos", []))
    lines += block("In-Scope Contracts / Files", manifest.get("in_scope_files", []))
    lines += block("In-Scope Addresses", manifest.get("in_scope_addresses", []))
    lines += block("Out-of-Scope Items", manifest.get("out_of_scope", []))
    lines += block("Prohibited Testing", manifest.get("prohibited_testing", []))
    lines += block("Severity / Reward Rules", manifest.get("severity_rules", []))
    lines += block("Known Issues", manifest.get("known_issues", []))
    lines += ["## Preserved Raw Scope", "", manifest.get("raw_scope_text", "") or "_No scope.md was present._", ""]
    return "\n".join(lines)


def _unique(items: list[str]) -> list[str]:
    return [x for x in dict.fromkeys(str(i).strip() for i in items if str(i).strip())]


def _first(items: list[str]) -> str:
    return items[0] if items else ""


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()

