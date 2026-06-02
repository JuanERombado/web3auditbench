"""Initialize a target run folder with directory structure and target.json."""

import json
import re
import time
from pathlib import Path

from auditbench.config import (
    DEFAULT_RUNS_DIR,
    RUN_SUBDIRS,
    SUPPORTED_PLATFORMS,
)


def slugify(name: str) -> str:
    """Convert a name to a filesystem-safe slug."""
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9_]+", "-", slug)
    slug = slug.strip("-")
    return slug or "untitled"


def init_target(
    name: str,
    repo: str,
    platform: str,
    runs_dir: Path | None = None,
    force: bool = False,
    bounty_url: str = "",
) -> dict:
    """Create a target run folder with target.json and subdirectories.

    Args:
        name: Human-readable target name.
        repo: Path or URL to the repository.
        platform: One of immunefi, cantina, hackenproof, direct.
        runs_dir: Base directory for run output. Defaults to ./runs/.
        force: If True, overwrite an existing target.

    Returns:
        dict with target_dir, target_json, target keys.
    """
    if platform not in SUPPORTED_PLATFORMS:
        raise ValueError(
            f"Unsupported platform '{platform}'. Supported: {SUPPORTED_PLATFORMS}"
        )

    slug = slugify(name)
    base = runs_dir or DEFAULT_RUNS_DIR
    target_dir = base / slug

    if target_dir.exists() and not force:
        raise FileExistsError(
            f"Target '{slug}' already exists at {target_dir}. Use --force to overwrite."
        )

    # Remove and recreate if force.
    if target_dir.exists() and force:
        import shutil
        shutil.rmtree(target_dir)

    target_dir.mkdir(parents=True, exist_ok=True)
    for subdir in RUN_SUBDIRS:
        (target_dir / subdir).mkdir(parents=True, exist_ok=True)

    target = {
        "name": name,
        "slug": slug,
        "repo": repo,
        "platform": platform,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status": "initialized",
        "notes": "",
    }

    target_json = target_dir / "target.json"
    if bounty_url:
        target["bounty_url"] = bounty_url

    target_json.write_text(json.dumps(target, indent=2) + "\n", encoding="utf-8")

    return {
        "target_dir": str(target_dir),
        "target_json": str(target_json),
        "target": target,
    }
