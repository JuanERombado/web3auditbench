"""Detect the language / framework of a repository."""

from pathlib import Path


def detect_language(repo_path: Path) -> dict:
    """
    Detect the primary language / framework of a repository.

    Returns a dict with:
        language (str): primary language detected
        framework (str|None): specific framework within the language
        confidence (str): 'high', 'medium', 'low', or 'none'
        signals (list[str]): signals that informed the detection
    """
    if not isinstance(repo_path, Path):
        repo_path = Path(repo_path)

    if not repo_path.exists():
        return {
            "language": None,
            "framework": None,
            "confidence": "none",
            "signals": [f"Repo path does not exist: {repo_path}"],
        }

    signals = []

    # Solidity / Foundry
    if (repo_path / "foundry.toml").exists():
        return _result("solidity", "foundry", "high", ["foundry.toml"])
    if any(repo_path.rglob("forge-std")):
        signals.append("forge-std imports")

    # Solidity / Hardhat
    hardhat_configs = list(repo_path.glob("hardhat.config.*"))
    if hardhat_configs:
        return _result("solidity", "hardhat", "high", [str(c.relative_to(repo_path)) for c in hardhat_configs])

    # Solidity generic
    sol_files = list(repo_path.rglob("*.sol"))
    if sol_files:
        signals.append(f"{len(sol_files)} .sol files")

    # Rust variants
    cargo_toml = repo_path / "Cargo.toml"
    if cargo_toml.exists():
        # Substrate
        if _has_substrate_patterns(repo_path):
            return _result("rust", "substrate", "high", ["Cargo.toml + pallets/runtime patterns"])

        # Solana Anchor
        if (repo_path / "Anchor.toml").exists():
            return _result("rust", "solana_anchor", "high", ["Anchor.toml", "Cargo.toml"])

        signals.append("Cargo.toml")
        return _result("rust", None, "medium", signals)

    # Move
    if (repo_path / "Move.toml").exists():
        return _result("move", None, "high", ["Move.toml"])

    # Cairo
    if (repo_path / "Scarb.toml").exists():
        return _result("cairo", None, "high", ["Scarb.toml"])
    cairo_files = list(repo_path.rglob("*.cairo"))
    if cairo_files:
        return _result("cairo", None, "medium", [f"{len(cairo_files)} .cairo files"])

    # TypeScript
    has_pkg_json = (repo_path / "package.json").exists()
    has_tsconfig = (repo_path / "tsconfig.json").exists()
    if has_tsconfig and has_pkg_json:
        return _result("typescript", None, "high", ["package.json", "tsconfig.json"])

    # JavaScript
    if has_pkg_json:
        return _result("javascript", None, "medium", ["package.json"])

    # Go
    if (repo_path / "go.mod").exists():
        return _result("go", None, "high", ["go.mod"])

    # Python
    if any((repo_path / f).exists() for f in ["pyproject.toml", "requirements.txt", "setup.py"]):
        return _result("python", None, "high", ["Python build file detected"])
    py_files = list(repo_path.rglob("*.py"))
    if py_files:
        return _result("python", None, "low", [f"{len(py_files)} .py files"])

    if sol_files:
        return _result("solidity", "generic", "medium", signals)

    return _result(None, None, "none", ["No known language signals found"])


def _has_substrate_patterns(repo_path: Path) -> bool:
    """Check for Substrate-specific patterns."""
    if (repo_path / "pallets").exists():
        return True
    if any(repo_path.rglob("*/runtime/src/lib.rs")):
        return True
    if any(repo_path.rglob("*pallet-*")):
        return True
    return False


def _result(language, framework, confidence, signals):
    return {
        "language": language,
        "framework": framework,
        "confidence": confidence,
        "signals": signals,
    }
