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

### 🧩 VS Code (easiest)

[**Install the VS Code Extension →**](https://github.com/ajaxStardust/csc-mcp/raw/main/vscode-extension/csc-mcp-0.1.0.vsix)

Download the `.vsix` → VS Code → Extensions → `···` → **Install from VSIX** → done. From the author of *Master of the Lake: Spec Driven AI Governance*.

### Manual setup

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

Or use `--repo .` in your MCP client's server configuration (e.g., `mcp_config.json`, `.mcp.json`, `.cursor/mcp.json`, `.vscode/mcp.json`, or `claude_desktop_config.json`) so each session attaches to whichever repository is open:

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

### First-Time Repo Onboarding (Once per Repo)

_Prerequisite: `csc-mcp` is registered in your MCP client for this repo (see config above), or installed in a local/sibling `.venv`. Run this once in a new repo to establish the `.csc-locks.json` SHA-256 baseline:_

```text
Onboard this repository to `csc-mcp`: run `lock_specs` to snapshot `.csc-locks.json`, then run `verify_locks` and `list_workers` to confirm the governance baseline.
If `csc-mcp` MCP tools are not exposed in your toolset, check for a local or sibling `csc-mcp/.venv` (e.g. `../csc-mcp/.venv/bin/python`) and invoke `csc_mcp.core` directly against this repo.
```

### Session Initialization (Cold Start)

_Submit this prompt at the start of a session to enforce CSC 2.0 governance over MCP without dumping `./contract/` into context:_

```text
Initialize CSC 2.0 Governance via `csc-mcp`:
1. Run `verify_locks` and `list_workers` to confirm governance integrity and active worker silos.
2. Treat `./contract/` (or root `CONTRACT.md`) as the Source of Truth. Read specs on demand with `get_triumvirate` (`contract`, `why`, `quickstart`, `assets`, `future`) and `get_worker_scope(role)` instead of loading all governance files into context.
3. Never edit `CONTRACT.md` directly during a task; queue changes via `propose_delta` (`DELTALOG.md`) and record verification runs with `submit_evidence`.
4. When signing timestamps or deltas, use your own model identity—never impersonate another model's signature.

Acknowledge readiness and wait for the task. Do NOT summarize the governance files or scan the codebase yet.
```

_(Optional: add steps 1–4 to your agent's global or repository instructions file—e.g., `GEMINI.md`, `CLAUDE.md`, or `AGENTS.md`—to apply automatically.)_

### Reconciliation Phase (Session Close)

_Submit this prompt at the end of a session to merge `PROPOSED` deltas into the locked specs and refresh `.csc-locks.json`:_

```text
Reconcile `./contract/` for this session's changes via `csc-mcp`:
1. Review `DELTALOG.md` (`PROPOSED` entries) and session diffs.
2. Apply only narrowest-scope updates (`CONTRACT.md` invariants, `QUICKSTART.md` map/commands, `ASSETS.md` media, `WHY.md` architecture, `FUTURE.md` roadmap) in present-tense law—no git chronology.
3. Update `LAST REVIEWED` (`YYYY-MM-DD-QUALIFIER`) with your own `SIGNATURE: <model-identity>`, and mark reconciled deltas `MERGED` in `DELTALOG.md`.
4. Run `lock_specs` and `verify_locks` to update `.csc-locks.json`, then commit and push.
```

---

## 📚 Background & Resources

Created by **Jeffrey Sabarese (`@ajaxStardust`)** as the MCP evolution of **Contract-Style Comments (CSC)**:

* **CSC 1.0 Template Repo:** [contract-style-comments](https://github.com/ajaxStardust/contract-style-comments)
* **YouTube Audiobook (*Master of the Lake*):** [Watch / Listen to the Playlist](https://youtube.com/playlist?list=PLQLayIwfeX1Q) ([Web Reader / EPUB](https://tvox.online/books/1))
* **Articles:** [HackerNoon — CSC for the Agentic Epoch](https://hackernoon.com/contract-style-comments-csc-for-the-agentic-epoch) • [Using the CSC GitHub Template](https://hackernoon.com/how-to-use-the-csc-github-template-for-ai-assisted-software-development) • [DEV.to Series](https://dev.to/ajaxstardust) • [WhatsOnYourBrain.com](https://whatsonyourbrain.com)
