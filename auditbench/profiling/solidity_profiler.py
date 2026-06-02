"""Deterministic Solidity repo profiler — extracts contract inventory and attack surfaces."""

import json
import re
from pathlib import Path


# Attack-surface keywords to scan for.
KEYWORD_MAP = {
    "oracle": ["oracle", "price", "feed", "aggregator", "chainlink"],
    "bridge": ["bridge", "cross_chain", "crosschain", "wormhole", "layerzero", "axelar", "ccip"],
    "mint_burn": ["mint", "burn", "minting", "burning"],
    "withdraw_deposit": ["withdraw", "deposit", "redeem", "supply", "repay"],
    "swap": ["swap", "exchange", "trade", "amm", "pool"],
    "liquidate": ["liquidate", "liquidation", "liquidity", "debt"],
    "governance": ["governance", "governor", "proposal", "vote", "veto", "timelock"],
    "owner": ["owner", "ownership", "ownable", "onlyowner"],
    "role": ["role", "admin", "operator", "keeper", "guardian", "pauser", "minter"],
    "upgrade_proxy": ["upgrade", "proxy", "implementation", "transparent", "uups", "beacon"],
    "delegatecall": ["delegatecall"],
    "transfer": ["transfer", "send", "erc20", "erc721", "erc1155", "nft"],
    "permit_signature": ["permit", "signature", "eip712", "eip2612", "nonce", "typed data"],
}

EXCLUDE_DIRS = {"node_modules", "lib", "forge-std", "test", "tests", "mocks", "interfaces",
                "script", "scripts", "broadcast", "cache", "out", ".git"}


def profile_solidity(repo_path: Path) -> dict:
    """Profile a Solidity repo and return repo_profile.json content."""
    repo_path = Path(repo_path)

    contract_files = []
    contract_names = []
    all_imports = []
    keyword_hits: dict[str, set[str]] = {k: set() for k in KEYWORD_MAP}
    total_chars = 0
    test_files = []

    sol_files = sorted(repo_path.rglob("*.sol"))

    # Classify files at top level first
    main_sol_files = []
    test_sol_files = []

    for fp in sol_files:
        if _is_excluded(fp, repo_path):
            continue
        if _is_test_file(fp):
            test_sol_files.append(fp)
            test_files.append(fp.relative_to(repo_path).as_posix())
        else:
            main_sol_files.append(fp)

    # Scan main files for contracts, functions, keywords
    function_pattern = re.compile(
        r'function\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(', re.MULTILINE
    )
    contract_pattern = re.compile(
        r'(?:contract|abstract\s+contract|interface|library)\s+([a-zA-Z_][a-zA-Z0-9_]*)',
        re.MULTILINE
    )
    import_pattern = re.compile(r'import\s+[^;]+;', re.MULTILINE)

    public_funcs = []
    payable_funcs = []
    modifiers = []
    inheritance_hints = []

    inherit_pattern = re.compile(r'(?:contract|abstract\s+contract)\s+\w+\s+is\s+([^{]+)')
    modifier_pattern = re.compile(r'modifier\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(')
    payable_pattern = re.compile(r'function\s+\w+\s*\([^)]*\)\s*\w*\s*payable')

    for fp in main_sol_files:
        try:
            text = fp.read_text(errors="replace")
        except Exception:
            continue

        total_chars += len(text)
        rel = fp.relative_to(repo_path).as_posix()
        contract_files.append(rel)

        # Contracts / interfaces / libraries
        for m in contract_pattern.finditer(text):
            contract_names.append(m.group(1))

        # Imports
        for m in import_pattern.finditer(text):
            all_imports.append(m.group(0).strip())

        # Functions
        for m in function_pattern.finditer(text):
            fname = m.group(1)
            # Check visibility in context around the function keyword (before + 200 chars after)
            ctx_before = text[max(0, m.start() - 200):m.start()].lower()
            ctx_after = text[m.start():m.start() + 200].lower()
            if "public" in ctx_before or "external" in ctx_before or "public" in ctx_after or "external" in ctx_after:
                public_funcs.append(f"{rel}:{fname}")
            if "payable" in text[m.start():m.start() + 100]:
                payable_funcs.append(f"{rel}:{fname}")

        # Modifiers
        for m in modifier_pattern.finditer(text):
            modifiers.append(f"{rel}:{m.group(1)}")

        # Inheritance
        for m in inherit_pattern.finditer(text):
            bases = [b.strip().split()[0] for b in m.group(1).split(",")]
            for base in bases:
                if base:
                    inheritance_hints.append(f"{rel} is {base}")

        # Keyword scanning
        text_lower = text.lower()
        for category, kws in KEYWORD_MAP.items():
            for kw in kws:
                if kw in text_lower:
                    keyword_hits[category].add(rel)

    # Build keyword hits as sorted lists
    keyword_hits_serializable = {}
    for cat, files in keyword_hits.items():
        keyword_hits_serializable[cat] = sorted(files)

    # Determine build system
    build_system = "unknown"
    if (repo_path / "foundry.toml").exists():
        build_system = "foundry"
    elif any(repo_path.glob("hardhat.config.*")):
        build_system = "hardhat"
    elif (repo_path / "truffle-config.js").exists():
        build_system = "truffle"

    # Build probable attack surfaces
    attack_surfaces = []
    surface_defs = {
        "oracle_pricing": ["oracle"],
        "deposit_withdraw": ["withdraw_deposit"],
        "liquidation": ["liquidate"],
        "governance_admin": ["governance", "owner", "role"],
        "upgradeability_storage": ["upgrade_proxy", "delegatecall"],
        "bridge_cross_chain": ["bridge"],
        "token_accounting": ["mint_burn", "withdraw_deposit", "transfer"],
        "rewards_fees": [],  # hard to detect without deeper parsing
        "access_control": ["owner", "role"],
        "external_calls": ["delegatecall"],
        "signatures_permits": ["permit_signature"],
        "general_core": [],
    }
    for surface_name, cats in surface_defs.items():
        files_for_surface = set()
        for cat in cats:
            files_for_surface.update(keyword_hits.get(cat, set()))
        if files_for_surface:
            attack_surfaces.append({
                "surface": surface_name,
                "files": sorted(files_for_surface),
                "keyword_categories": cats,
            })

    # Always add general_core
    if not any(s["surface"] == "general_core" for s in attack_surfaces):
        attack_surfaces.append({
            "surface": "general_core",
            "files": contract_files[:],
            "keyword_categories": [],
        })

    return {
        "repo_path": str(repo_path),
        "language": "solidity",
        "build_system": build_system,
        "contract_files": contract_files,
        "contract_names": sorted(set(contract_names)),
        "public_external_functions": public_funcs[:500],
        "payable_functions": payable_funcs[:200],
        "modifiers": modifiers[:200],
        "imports": all_imports[:500],
        "inheritance_hints": inheritance_hints[:500],
        "keyword_hits": keyword_hits_serializable,
        "probable_attack_surfaces": attack_surfaces,
        "test_files": test_files,
        "total_source_files": len(contract_files),
        "total_chars": total_chars,
        "estimated_tokens": total_chars // 4,
    }


def _is_excluded(fp: Path, repo_path: Path) -> bool:
    """Check if a file is in an excluded directory."""
    parts = fp.relative_to(repo_path).parts
    return any(p in EXCLUDE_DIRS for p in parts)


def _is_test_file(fp: Path) -> bool:
    """Check if a file is a test file."""
    name = fp.name.lower()
    parts = fp.parts
    return (
        name.endswith(".t.sol")
        or "test" in name
        or "mock" in name
        or "test" in parts
        or "mock" in parts
    )
