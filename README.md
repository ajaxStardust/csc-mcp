# 🔒 `csc-mcp` — Locked Specs & Scoped Context for AI Coding Agents

![CSC 2.0: Locked Specs over MCP](assets/csc-mcp-architecture.jpg)

**`csc-mcp`** is the **Model Context Protocol (MCP)** server for [**Contract-Style Comments (CSC)**](https://github.com/ajaxStardust/contract-style-comments). It puts your repository's governance files behind a structured, tamper-evident API so AI coding agents cannot drift, ignore rules, or rewrite your specs mid-session.

---

## 🧩 Why CSC 2.0?

When stateless AI coding agents (Claude Code, Cursor, Amazon Kiro, Gemini CLI, Codex, OpenCode) work in a repository, loose Markdown rules break down in two predictable ways:

* **Context Bloat & Rule Dilution:** Dumping 100KB+ of `CONTRACT.md` and `DELTALOG.md` into every subagent's context window wastes tokens and causes "lost-in-the-middle" drift.
* **Unchecked Spec Mutation:** Nothing stops an agent from quietly editing, weakening, or bypassing the very specification files meant to constrain it.

`csc-mcp` solves both by turning your existing `./contract/` (or root `CONTRACT.md`) files into a **locked, scoped MCP layer**.

---

## 🛠️ How It Works

```mermaid
flowchart LR
    T["1. Locked Triumvirate<br/>CONTRACT.md • WHY.md • QUICKSTART.md<br/>(SHA-256 verified)"] --> M["csc-mcp<br/>MCP Server"]
    D["2. DELEGATION.md<br/>Worker Silos"] --> M
    M -->|verify_locks| L["Tamper Check"]
    M -->|get_worker_scope| W["Scoped Worker<br/>(only its silo + invariants)"]
    W -->|propose_delta| Q["DELTALOG.md<br/>(PROPOSED queue)"]
    W -->|submit_evidence| E["evidence/<task>.json<br/>(Proof of Work)"]
```

### MCP Tools Exposed

| Tool | Role | Purpose |
|---|---|---|
| `verify_locks` / `lock_specs` | Steward / Human | Snapshot and verify SHA-256 hashes (`.csc-locks.json`) on governance files |
| `get_worker_scope(role)` | Worker | Return *only* that Worker's file silo (`DELEGATION.md`) and matching invariants |
| `get_triumvirate(layer)` | Steward | Read `CONTRACT.md`, `WHY.md`, `QUICKSTART.md`, `ASSETS.md`, or `FUTURE.md` with optional section filtering |
| `list_workers()` | Steward | List active role assignments from `DELEGATION.md` |
| `propose_delta(...)` | Worker | Append a structured `PROPOSED` entry to `DELTALOG.md` (no direct law edits) |
| `submit_evidence(...)` | Worker | Record reproducible Proof-of-Work under `evidence/` |

Works with **both** CSC layouts automatically: `<repo>/contract/CONTRACT.md` and root `<repo>/CONTRACT.md`.

---

## ⚡ Quick Start

```bash
git clone https://github.com/ajaxStardust/csc-mcp.git
cd csc-mcp
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

Point any MCP client (`stdio`) at your CSC-governed repository:

```bash
/path/to/csc-mcp/.venv/bin/csc-mcp --repo /path/to/your/csc-repo
```

Or use `--repo .` in your global MCP config (`mcp_config.json`) so each session attaches to whichever repository you open:

```json
{
  "mcpServers": {
    "csc-mcp": {
      "command": "/path/to/csc-mcp/.venv/bin/csc-mcp",
      "args": ["--repo", "."]
    }
  }
}
```

### Using It in a Repo

1. **First-time setup (once per repo):** Ask your AI agent to **"onboard this repo with `csc-mcp` and run `lock_specs`"** so it creates `.csc-locks.json` for your `./contract/` files.
2. **Make agents use it automatically:** Paste the snippet below into your agent's instructions file (for example `~/.gemini/GEMINI.md`, `~/.claude/CLAUDE.md`, or `AGENTS.md` in your repo) so you don't have to repeat a manual Phase 1 prompt every session:

```markdown
## CSC 2.0 Governance (`csc-mcp`)
- Before editing code, run `verify_locks` to confirm governance files match `.csc-locks.json`.
- Read specs on demand with `get_triumvirate` (`contract`, `why`, `quickstart`, `assets`, `future`) and `get_worker_scope(role)` instead of loading all `./contract/` files into context.
- Queue spec changes via `propose_delta` (`DELTALOG.md`) rather than editing `CONTRACT.md` directly.
- Record verification runs with `submit_evidence` after completing a task.
```

*(If you'd rather not edit an instructions file, just start a session with: **"Use `csc-mcp` for governance on this repo."**)*

---

## 📚 Background & Resources

Created by **Jeffrey Sabarese (`@ajaxStardust`)** as the MCP evolution of **Contract-Style Comments (CSC)**:

* **CSC 1.0 Template Repo:** [contract-style-comments](https://github.com/ajaxStardust/contract-style-comments)
* **YouTube Audiobook (*Master of the Lake*):** [Watch / Listen to the Playlist](https://youtube.com/playlist?list=PLQLayIwfeX1Q) ([Web Reader / EPUB](https://tvox.online/books/1))
* **Articles:** [HackerNoon — CSC for the Agentic Epoch](https://hackernoon.com/contract-style-comments-csc-for-the-agentic-epoch) • [Using the CSC GitHub Template](https://hackernoon.com/how-to-use-the-csc-github-template-for-ai-assisted-software-development) • [DEV.to Series](https://dev.to/ajaxstardust) • [WhatsOnYourBrain.com](https://whatsonyourbrain.com)
