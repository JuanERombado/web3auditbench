# GitNexus — Knowledge-Graph Codebase Analysis for Bug Bounty

**Evaluated May 2026.** GitNexus indexes any codebase into a knowledge graph (LadybugDB) via tree-sitter AST parsing, then exposes it via MCP tools or CLI for AI agents. Repo: `abhigyanpatwari/GitNexus`, 40k+ stars, company: Akon Labs (`akonlabs.com`).

## What it does (relevant to bug bounty)

```
npm install -g gitnexus
cd target-repo && gitnexus analyze   # 4.5s for medium project
```

Produces a graph with: Functions, Routes (API endpoints), Processes (execution flows), Communities (Leiden clusters), Files, Folders, Const/Class/Method nodes. Example from hackathon-starter demo: 1,672 nodes, 1,864 edges, 66 clusters, 92 routes auto-extracted.

## Security-relevant CLI commands

| Command | Bug Bounty Use |
|---------|---------------|
| `gitnexus query "auth login password"` | Hybrid BM25+semantic search for auth flows |
| `gitnexus context "handleAuthLogin"` | 360° view: all callers, callees, of any function |
| `gitnexus impact "isSafeRedirect"` | Blast radius: what depends on this security check? |
| `gitnexus cypher "MATCH (r:Route)..."` | Raw graph queries — find unprotected endpoints, trace call chains |
| `gitnexus detect-changes --scope all` | Pre-commit audit: every git hunk mapped to affected flows |

## Bug bounty Cypher query patterns

Route discovery (Express/Next.js/etc routes auto-extracted):
```cypher
MATCH (r:Route) RETURN r.name as endpoint, r.filePath as file, r.middleware as middleware
```

Find routes without middleware (potential unprotected endpoints):
```cypher
MATCH (r:Route) WHERE r.middleware = [] RETURN r.name as endpoint, r.filePath as file
```

Graph schema exploration:
```cypher
MATCH (r:Route) RETURN r LIMIT 1        -- see all properties: id, name, filePath, middleware, _label, _id
MATCH (p:Process) RETURN p LIMIT 1       -- execution flows
MATCH (f:Function) RETURN f LIMIT 1      -- function nodes
```

Note: LadybugDB uses `r.property` syntax for RETURN, not `PROPERTIES(r)` — different from Neo4j Cypher dialect.

## MCP integration with Hermes

GitNexus has a stdio MCP server (`gitnexus mcp`). If licensed, configure Hermes to connect to it and get 16 native MCP tools: `list_repos`, `query`, `context`, `impact`, `cypher`, `detect_changes`, `rename`, etc. See repo README for Claude Code/Cursor/OpenCode setup — Hermes MCP config follows the same pattern.

## Competitive advantage for bug bounty

Typical bounty workflow: clone repo → grep keywords → manually trace call chains across files. A single "where does user input reach this sensitive function?" takes 30-60 minutes.

With GitNexus, the graph is precomputed. Equivalent question: a single Cypher query. Structural queries find authorization gaps (functions called from API routes that modify state but don't pass through auth middleware) that grep physically cannot discover.

## License blocker

**PolyForm Noncommercial 1.0.0.** Bug bounty payouts ARE commercial activity — the OSS version isn't legally usable for paid bounty hunting.

**Pricing**: Enterprise sales model. No public pricing page. Contact: `founders@akonlabs.com`. GitHub issues #735 and #1902 confirm this — both directed to email for a sales call. SaaS hub at `akonlabs.com` has a "Get Started" flow (GitHub OAuth) but no self-serve pricing.

## Limitations

- **Language support**: 13 languages (TS/JS, Python, Java, Kotlin, C#, Go, Rust, PHP, Ruby, Swift, C, C++). **Solidity NOT supported** — would need custom tree-sitter grammar.
- **Route middleware detection**: Quality depends on framework pattern. Express routes from `app.js` may show empty middleware arrays — graph is correct for what it can parse but framework-specific extraction has gaps.
- **Privacy**: 100% local, no network calls during indexing. `.gitnexus/` is gitignored. OK for NDA targets.

## Obsidian vs. GitNexus

- **Obsidian** = analysis OUTPUT — stores our notes, reports, candidate trackers
- **GitNexus** = analysis INPUT — machine-readable map of the target's code

They're complementary, not competing. GitNexus helps find the vulnerability; Obsidian helps write and track the report.

## Verified testing (May 30, 2026)

Tested on Polkadot-JS Extension (TypeScript, `v1.6.5`):
- **2,130 nodes, 4,274 edges, 75 clusters, 168 flows** — indexed in 5.9s
- `gitnexus query "postMessage messaging bridge"` → found `_onSignature`, `AccountManagement`, `AuthManagement` processes
- `gitnexus query "authorize allow reject sign"` → found `approveAuthRequest` → `RejectAuthRequest` paths
- `gitnexus context "approveAuthRequest"` → caller: `Request.tsx _onApprove` (line 117), callee: `messaging.ts sendMessage` — exactly the auth flow we'd manually trace
- `gitnexus impact "approveAuthRequest" --direction upstream` → 1 upstream caller, LOW risk
- `gitnexus cypher "MATCH (r:Route)"` → `[]` (expected — browser extension, not Express server)

## Integration skill

A dedicated `gitnexus-bug-bounty` skill (v1.0.0) provides step-by-step procedures for Hermes to:
1. Index target repos with `gitnexus analyze`
2. Run security queries (auth flows, context, impact, cypher)
3. Save outputs to `attack-surface/gitnexus-*.json`
4. Integrate results into the main workflow

Load it via `skill_view(name='gitnexus-bug-bounty')` when starting a new TypeScript/Python/Go/Rust target.

## Recommendation

Worth using TODAY for TypeScript/Python/Go/Rust targets with >50 files. The structural queries provide a genuine edge over grep-based approaches. For Solidity-only targets, no value until custom tree-sitter grammar exists.
