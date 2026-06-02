"""Server-rendered Mission Control dashboard."""

from __future__ import annotations

import html
from pathlib import Path

from auditbench.dashboard.events import read_events
from auditbench.dashboard.state import count_agent_statuses, rebuild_state


BADGE_CLASS = {
    "pending": "pending",
    "running": "running",
    "completed": "completed",
    "failed": "failed",
    "blocked": "blocked",
    "skipped": "skipped",
}


def render_dashboard(target_dir: Path, message: str = "") -> str:
    state = rebuild_state(target_dir)
    events = read_events(target_dir, limit=25)
    target = html.escape(str(state.get("slug") or target_dir.name))
    content = f"""<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta http-equiv="refresh" content="8">
  <title>AuditBench Mission Control - {html.escape(state.get('target', target))}</title>
  <style>{_css()}</style>
</head>
<body>
  <header>
    <div>
      <h1>{html.escape(state.get('target', target))}</h1>
      <p>{html.escape(state.get('platform', ''))} · {html.escape(state.get('selected_repo', ''))}</p>
    </div>
    <div class="phase">Current phase: <strong>{html.escape(state.get('current_phase', ''))}</strong></div>
  </header>
  {_message(message)}
  <section class="toolbar">
    {_button('lock-scope', target, 'Lock Scope')}
    {_button('verify-scope', target, 'Verify Scope')}
    {_button('rebuild-state', target, 'Rebuild State')}
    <a class="button" href="/">Refresh</a>
  </section>
  <section class="summary">
    <div><span>Scope</span>{_badge(state['scope']['status'])}<code>{html.escape(state['scope'].get('scope_hash', '')[:16])}</code></div>
    <div><span>Profile</span>{_badge(state['profile']['status'])}<code>{state['profile'].get('files', 0)} files</code></div>
    <div><span>Findings</span>{_badge(state['findings']['status'])}<code>{state['findings'].get('candidates', 0)} candidates</code></div>
    <div><span>Pre-submit</span>{_badge(state['presubmit']['status'])}<code>{html.escape(state['presubmit'].get('final_status', ''))}</code></div>
  </section>
  <main>
    <section>
      <h2>Audit Tree</h2>
      {_tree(state)}
    </section>
    <section>
      <h2>Next Actions</h2>
      <ul>{''.join(f'<li><code>{html.escape(a)}</code></li>' for a in state.get('next_recommended_actions', []))}</ul>
      <h2>Recent Events</h2>
      {_events(events)}
    </section>
  </main>
</body>
</html>
"""
    dash_dir = Path(target_dir) / "dashboard"
    dash_dir.mkdir(parents=True, exist_ok=True)
    (dash_dir / "index.html").write_text(content, encoding="utf-8")
    return content


def _tree(state: dict) -> str:
    shards = state.get("shards", [])
    agents = state.get("agents", [])
    by_shard = {}
    for agent in agents:
        by_shard.setdefault(agent.get("shard_id", ""), []).append(agent)
    out = ["<ul class='tree'>"]
    out.append(f"<li>Target {_badge('completed')}<ul>")
    out.append(f"<li>Scope Lock {_badge(state['scope']['status'])}</li>")
    out.append(f"<li>Profile {_badge(state['profile']['status'])}</li>")
    out.append(f"<li>Sharding {_badge('completed' if shards else 'pending')}<ul>")
    for shard in shards:
        sid = html.escape(shard.get("shard_id", ""))
        out.append(f"<li>{sid} <span class='muted'>{html.escape(shard.get('shard_type', ''))}</span> {_badge('completed')}<ul>")
        for agent in by_shard.get(shard.get("shard_id", ""), []):
            out.append(_agent_node(state, agent))
        out.append("</ul></li>")
    out.append("</ul></li>")
    out.append(f"<li>Findings {_badge(state['findings']['status'])}</li>")
    out.append(f"<li>Triage Gate {_badge(state['findings']['status'])}</li>")
    out.append(f"<li>PoC Validation Gate {_badge(state['validation']['status'])}</li>")
    out.append(f"<li>Report Builder {_badge(state['reports']['status'])}</li>")
    out.append(f"<li>Pre-Submit Reality Gate {_badge(state['presubmit']['status'])}</li>")
    out.append("</ul></li></ul>")
    return "".join(out)


def _agent_node(state: dict, agent: dict) -> str:
    target = html.escape(str(state.get("slug") or state.get("target")))
    shard = html.escape(agent.get("shard_id", ""))
    name = html.escape(agent.get("agent", ""))
    path = html.escape(agent.get("output_path", ""))
    controls = ""
    if agent.get("status") in {"pending", "failed"}:
        controls = _button("agent-start", target, "Start", {"shard": shard, "agent": name})
    elif agent.get("status") == "running":
        controls = (
            f"<form method='post' action='/agent-finish'>"
            f"<input type='hidden' name='target' value='{target}'>"
            f"<input type='hidden' name='shard' value='{shard}'>"
            f"<input type='hidden' name='agent' value='{name}'>"
            f"<input name='output' placeholder='output path' value='{path}'>"
            f"<button>Finish</button></form>"
        )
    return f"<li>{name} {_badge(agent.get('status', 'pending'))} <code>{path}</code> {controls}</li>"


def _events(events: list[dict]) -> str:
    rows = []
    for ev in reversed(events):
        rows.append(
            "<tr>"
            f"<td>{html.escape(ev.get('time', ''))}</td>"
            f"<td>{html.escape(ev.get('type', ''))}</td>"
            f"<td><code>{html.escape(str({k: v for k, v in ev.items() if k not in {'time', 'type'}}))}</code></td>"
            "</tr>"
        )
    return "<table><tr><th>Time</th><th>Type</th><th>Data</th></tr>" + "".join(rows) + "</table>"


def _badge(status: str) -> str:
    cls = BADGE_CLASS.get(status, "pending")
    return f"<span class='badge {cls}'>{html.escape(status)}</span>"


def _button(action: str, target: str, label: str, extra: dict[str, str] | None = None) -> str:
    fields = {"target": target, **(extra or {})}
    inputs = "".join(f"<input type='hidden' name='{html.escape(k)}' value='{html.escape(v)}'>" for k, v in fields.items())
    return f"<form method='post' action='/{action}'>{inputs}<button>{html.escape(label)}</button></form>"


def _message(message: str) -> str:
    if not message:
        return ""
    return f"<div class='message'>{html.escape(message)}</div>"


def _css() -> str:
    return """
body{font-family:Inter,Segoe UI,Arial,sans-serif;margin:0;background:#f7f8fb;color:#1d2433}
header{display:flex;justify-content:space-between;align-items:center;padding:22px 30px;background:#111827;color:white}
h1{margin:0 0 6px;font-size:26px} h2{font-size:18px;margin-top:0} p{margin:0;color:#cbd5e1}
main{display:grid;grid-template-columns:1.35fr .9fr;gap:18px;padding:22px}
section{background:white;border:1px solid #d9dee8;border-radius:8px;padding:18px}
.toolbar,.summary{display:flex;gap:10px;margin:18px 22px;padding:12px 18px}
.summary div{display:flex;align-items:center;gap:8px}
.summary span{font-weight:700}.tree,.tree ul{list-style:none;margin:0;padding-left:24px}.tree li{margin:9px 0;line-height:1.6}
.tree li:before{content:"";border-left:1px solid #c8cfda;margin-right:10px}
.badge{display:inline-block;border-radius:999px;padding:2px 8px;font-size:12px;font-weight:700}
.pending{background:#e5e7eb;color:#374151}.running{background:#dbeafe;color:#1d4ed8}.completed{background:#dcfce7;color:#166534}
.failed{background:#fee2e2;color:#b91c1c}.blocked{background:#ffedd5;color:#c2410c}.skipped{background:#f3f4f6;color:#6b7280}
button,.button{border:1px solid #b8c0ce;background:#fff;border-radius:6px;padding:7px 10px;color:#111827;text-decoration:none;cursor:pointer}
form{display:inline} input{border:1px solid #c7ceda;border-radius:6px;padding:6px;min-width:260px}
code{font-size:12px;color:#475569}.muted{color:#64748b}.message{margin:18px 22px;padding:10px;background:#fff7ed;border:1px solid #fed7aa;border-radius:8px}
table{width:100%;border-collapse:collapse}td,th{border-bottom:1px solid #e5e7eb;padding:7px;text-align:left;font-size:13px}
"""

