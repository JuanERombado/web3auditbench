---
name: gitnexus-bug-bounty
description: "GitNexus knowledge-graph code analysis for bug bounty: index target repos, run security queries (auth gaps, call tracing, blast radius), and integrate graph results into the bug bounty workflow."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [gitnexus, code-graph, bug-bounty, code-analysis, security]
    triggers:
      - "gitnexus analyze"
      - "gitnexus query"
      - "gitnexus context"
      - "gitnexus impact"
      - "gitnexus cypher"
---

# GitNexus Bug Bounty Integration

Knowledge-graph codebase analysis for bug bounty hunting. Indexes any repo via tree-sitter AST parsing into a queryable graph (LadybugDB). Pre-computes call graphs, execution flows, and community clusters so security questions that take 30-60 minutes of manual grep+trace become single queries.

## When to use

- **TypeScript/JavaScript/Python/Go/Rust targets** with >50 files — structural queries find auth gaps grep can't
- **Before deep-diving** a new target — index first, then use queries to find attack surface
- **When you need to know "what calls X?"** or "what depends on this auth check?" — instant graph traversal
- **NOT for Solidity** — not supported. Use Foundry/Slither for Solidity targets.

## Installation

```bash
npm install -g gitnexus
# Confirm: gitnexus --version (tested with 1.6.5)
```

## Quick start: index a target repo

```bash
cd /path/to/cloned/repo
gitnexus analyze
# Output: N nodes | M edges | K clusters | J flows (typically <10s)
```

This creates `.gitnexus/` directory (gitignored, local-only, no network calls).

The analyze step also writes an `AGENTS.md` file with gitnexus instructions. Can be ignored for bug bounty use.

## Security queries for bug bounty

### Find auth-related processes (hybrid BM25 + semantic search)

```bash
gitnexus query "auth login approve authorize sign reject permission" --service-mode
```

Returns process-grouped results: process IDs, summaries, priorities, symbol counts.

### 360° context on a function (callers + callees + flows)

```bash
gitnexus context "functionName"
```

Returns:
- `incoming.calls[]` — every function that calls this one
- `outgoing.calls[]` — every function this one calls
- `processes[]` — every execution flow this function participates in

### Blast radius: what depends on a security check?

```bash
gitnexus impact "isAdmin" --direction upstream
gitnexus impact "checkPermission" --direction downstream
```

Returns affected symbols with confidence scores and risk levels (LOW/MEDIUM/HIGH/CRITICAL).

### Raw Cypher graph queries

```bash
# Explore schema (LadybugDB, not Neo4j — use r.property syntax)
gitnexus cypher "MATCH (r) RETURN r LIMIT 1"

# Find routes without middleware (Express/resource endpoints with no auth)
gitnexus cypher "MATCH (r:Route) WHERE r.middleware = [] RETURN r.name, r.filePath"

# All edges from a specific function
gitnexus cypher "MATCH (f:Function {name: 'sendMessage'})-[e]->(t) RETURN e, t"
```

### Change detection (pre-commit audit)

```bash
gitnexus detect-changes --scope all
```

Maps every git hunk to affected execution flows. Pro-level: run this on a target's recent commits to find security-relevant changes.

## Integration with web3-bug-bounty-workflow

This skill is called as a step in the main `web3-bug-bounty-workflow` skill. When analyzing a TypeScript/JavaScript/Go/Rust/Python target:

1. After cloning the repo, run `gitnexus analyze`
2. Run `gitnexus query "auth authorize permission sign approve" --service-mode` and save output to `attack-surface/gitnexus-auth-flows.json`
3. For each sensitive function found, run `gitnexus context <name>` to map call chain
4. For auth-related functions, run `gitnexus impact <name> --direction upstream` to find what depends on them
5. Save all outputs to `attack-surface/gitnexus-*.json` for reference

## Verified CLI patterns (from Polkadot-JS Extension test)

```
Repository: TypeScript browser extension, 2,130 nodes, 4,274 edges, 75 clusters, 168 flows
Index time: 5.9s

Working queries:
- gitnexus query "postMessage messaging bridge" → found _onSignature, AccountManagement, AuthManagement processes
- gitnexus query "authorize allow reject sign" → found approveAuthRequest, RejectAuthRequest paths
- gitnexus context "approveAuthRequest" → caller: Request.tsx _onApprove, callee: messaging.ts sendMessage
- gitnexus impact "approveAuthRequest" --direction upstream → 1 upstream caller, LOW risk

Non-working (expected for browser extensions):
- gitnexus cypher "MATCH (r:Route) RETURN r LIMIT 3" → [] (no Express routes, not a server app)
```

## Limitations

- **Solidity**: NOT supported. Tree-sitter grammar not available. Use Foundry/Slither for .sol files.
- **Route detection**: Framework-specific quality. Express/Next.js apps get routes; browser extensions, CLI tools, libraries don't.
- **Middleware extraction**: Depends on framework pattern. Empty middleware arrays may mean "not detected" rather than "no middleware."
- **License**: PolyForm Noncommercial 1.0.0. Bug bounty payouts = commercial activity. License constraint acknowledged; use for personal/non-commercial hunting only unless licensed.
- **Language support**: 13 languages (TS/JS, Python, Java, Kotlin, C#, Go, Rust, PHP, Ruby, Swift, C, C++). 14th on the way.

## Output files

Save all GitNexus outputs under the target's `attack-surface/` directory:

| File | Content |
|------|---------|
| `attack-surface/gitnexus-analyze.json` | Index metadata (node/edge/cluster counts) |
| `attack-surface/gitnexus-auth-flows.json` | Hybrid search results for auth-related queries |
| `attack-surface/gitnexus-context-<func>.json` | Per-function call graph context |
| `attack-surface/gitnexus-impact-<func>.json` | Per-function blast radius |
| `attack-surface/gitnexus-cypher-<query>.json` | Raw graph query results |
