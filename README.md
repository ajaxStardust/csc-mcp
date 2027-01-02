# 🔒 `csc-mcp` — Locked Specs & Scoped Context for AI Coding Agents

![CSC 2.0: Locked Specs over MCP](assets/csc-mcp-architecture.jpg)

**`csc-mcp`** is the **Model Context Protocol (MCP)** server for [**Contract-Style Comments (CSC)**](https://github.com/ajaxStardust/contract-style-comments). It puts your repository's governance files behind a structured, tamper-evident API so AI coding agents cannot drift, ignore rules, or rewrite your specs mid-session.

> ▶️ **[CSC Server Hub](https://github.com/ajaxStardust/csc-hub)**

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
| `get_triumvirate(layer, section_query=None, full=False)` | Steward | Read `CONTRACT.md`, `WHY.md`, `QUICKSTART.md`, `ASSETS.md`, or `FUTURE.md`; use `full=True` for complete ingestion and `section_query` for scoped follow-ups |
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

_Submit this prompt at the start of a session to enforce CSC 2.0 governance over MCP. The required Triumvirate must be ingested completely; supplements stay scoped by default:_

```text
Initialize CSC 2.0 Governance via `csc-mcp`:
1. Run `verify_locks` and `list_workers` to confirm governance integrity and active worker silos.
2. Treat `./contract/` (or root `CONTRACT.md`) as the Source of Truth. Ingest the complete required Triumvirate with `get_triumvirate('contract', full=True)`, `get_triumvirate('why', full=True)`, and `get_triumvirate('quickstart', full=True)`. Read `assets` and `future` with `full=True` when relevant; use scoped `section_query` reads only for follow-up work. Load `get_worker_scope(role)` for the worker whose files you touch.
3. Never edit `CONTRACT.md` directly during a task; queue changes via `propose_delta` (`DELTALOG.md`) and record verification runs with `submit_evidence`.
4. When signing timestamps or deltas, use your own model identity—never impersonate another model's signature.

Acknowledge readiness and wait for the task. Do NOT summarize the governance files or scan the codebase yet.
```

_(Optional: add steps 1–4 to your agent's global or repository instructions file—e.g., `GEMINI.md`, `CLAUDE.md`, or `AGENTS.md`—to apply automatically.)_

### Reconciliation Phase (Session Close)

_Submit this prompt at the end of a session to merge `PROPOSED` deltas into the locked specs and refresh `.csc-locks.json`:_

```text
Reconciliation Phase — Project Specification Stewardship

Act as the project steward and reconcile ./contract/ with the codebase edits from this session.

1. Re-establish governance: call get_triumvirate('contract', full=True), get_triumvirate('why', full=True), get_triumvirate('quickstart', full=True), list_workers, get_worker_scope(role), verify_locks, and gate_status. Do not reconcile while required specs or worker scope are unread; expected lock mismatches from in-session edits are resolved by lock_specs in step 5.
2. Review PROPOSED deltas and the session diffs. Treat the Contract as present-tense law, not a copy of git chronology. Preserve the Governance Trust Paradox. Deploy a sub-agent swarm only when it is clearly more efficient.
3. Apply the Narrowest-Scope Update Rule: invariants/boundaries -> CONTRACT.md; run commands/file map/checks -> QUICKSTART.md; resources/assets/packaging -> ASSETS.md; architecture/governance relationships -> WHY.md; roadmap -> FUTURE.md. Workers never edit CONTRACT.md directly; as Steward running user-invoked reconciliation, merge evidence-backed host-state deltas directly into CONTRACT.md and close them as MERGED after submit_evidence passes. Leave a delta PROPOSED only when it lacks evidence or represents an unapplied policy change requiring human decision. Use pre_mutation before code edits.
4. Sign every updated LAST REVIEWED line with today's date as YYYY-MM-DD-QUALIFIER (semantic qualifier, never a future date) and SIGNATURE: <your actual model identity>. Never impersonate another model.
5. Verify with the authoritative suite. Record results with submit_evidence; mark deltas MERGED only after evidence passes. Run lock_specs when reconciliation is invoked by the user, then verify_locks must return ok=true.
6. If special characters obstruct a file write, base64 is permitted only as a transport workaround; on-disk artifacts must remain plain UTF-8 Markdown.
7. Review the final diff. Do not run git add .; stage explicit file paths only, and commit locally with your own model identity as author. Do not push or rsync without separate explicit authorization. If live deployment is authorized, run rsync -n first and wait for confirmation.
8. Execute steps 1-7 end-to-end without stopping to quiz the user; finish with a clean working tree and report what changed, where, the commit hash, and the evidence path.
```

---

## 📚 Background & Resources

Created by **Jeffrey Sabarese (`@ajaxStardust`)** as the MCP evolution of **Contract-Style Comments (CSC)**:

* **CSC 1.0 Template Repo:** [contract-style-comments](https://github.com/ajaxStardust/contract-style-comments)
* **YouTube Audiobook (*Master of the Lake*):** [Watch / Listen to the Playlist](https://youtube.com/playlist?list=PLQLayIwfeX1Q) ([Web Reader / EPUB](https://tvox.online/books/1))
* **Articles:** [HackerNoon — CSC for the Agentic Epoch](https://hackernoon.com/contract-style-comments-csc-for-the-agentic-epoch) • [Using the CSC GitHub Template](https://hackernoon.com/how-to-use-the-csc-github-template-for-ai-assisted-software-development) • [DEV.to Series](https://dev.to/ajaxstardust) • [WhatsOnYourBrain.com](https://whatsonyourbrain.com)
