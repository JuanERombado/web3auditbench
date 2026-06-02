"""Dispatch profiling by language, write results to disk."""

import json
from pathlib import Path

from auditbench.profiling.language_detector import detect_language
from auditbench.profiling.solidity_profiler import profile_solidity


def profile_repo(target_dir: Path, repo_path: Path) -> dict:
    """Profile a repo and write repo_profile.json to the target's 01_profile dir.

    Args:
        target_dir: Path to runs/<target>/ directory.
        repo_path: Path to the repository to profile.

    Returns:
        The profile dict that was written to disk.
    """
    target_dir = Path(target_dir)
    repo_path = Path(repo_path)

    # Load target.json
    target_json_path = target_dir / "target.json"
    if not target_json_path.exists():
        raise FileNotFoundError(f"target.json not found at {target_json_path}. Run init-target first.")

    target = json.loads(target_json_path.read_text())

    # Detect language
    lang_info = detect_language(repo_path)
    language = lang_info["language"]

    if language is None:
        raise RuntimeError(f"Could not detect language in {repo_path}. Signals: {lang_info['signals']}")

    # Profile by language
    if language == "solidity":
        profile = profile_solidity(repo_path)
    else:
        # Stub for other languages
        profile = {
            "repo_path": str(repo_path),
            "language": language,
            "framework": lang_info.get("framework"),
            "confidence": lang_info["confidence"],
            "signals": lang_info["signals"],
            "note": f"Full profiling for {language} not yet implemented in Phase 1.",
            "total_source_files": 0,
            "total_chars": 0,
            "estimated_tokens": 0,
            "contract_files": [],
            "contract_names": [],
        }

    # Add language detection metadata
    profile["language_detection"] = lang_info

    # Update target status
    target["status"] = "profiled"
    target_json_path.write_text(json.dumps(target, indent=2) + "\n", encoding="utf-8")

    # Write profile
    profile_dir = target_dir / "01_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    profile_path = profile_dir / "repo_profile.json"
    profile_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")

    return profile
