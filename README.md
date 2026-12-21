# `csc-mcp` — Locked Specs & Scoped Context for AI Coding Agents

> **Stop AI coding agents from drifting, ignoring project rules, or silently rewriting your specs.**  
> An MCP (Model Context Protocol) server for **Contract-Style Comments (CSC 2.0)**.

![CSC 2.0: Locked Specs over MCP](assets/csc-mcp-architecture.jpg)


## What is Contract-Style Comments (CSC)?

**Contract-Style Comments (CSC)** is a spec-driven governance methodology created by **Jeffrey Sabarese (`@ajaxStardust`)**. Instead of relying on chat history or scattered docstrings, a repository externalizes its memory into a 3-layer **Triumvirate** (`CONTRACT.md` for hard invariants, `WHY.md` for design rationale, and `QUICKSTART.md` for operational checks), plus `DELEGATION.md` (worker silos) and `DELTALOG.md` (proposed changes).

### Resources
* **Book:** [*Master of the Lake: Spec Driven Agents*](https://tvox.online/books/1) — [YouTube Audiobook Playlist](https://youtube.com/playlist?list=PLQLayIwfeX1Q)
* **Template Repo:** [contract-style-comments](https://github.com/ajaxStardust/contract-style-comments)
* **Articles:** [HackerNoon — CSC for the Agentic Epoch](https://hackernoon.com/contract-style-comments-csc-for-the-agentic-epoch) • [Using the CSC GitHub Template](https://hackernoon.com/how-to-use-the-csc-github-template-for-ai-assisted-software-development) • [DEV.to Series](https://dev.to/ajaxstardust) • [WhatsOnYourBrain.com](https://whatsonyourbrain.com)

**CSC 2.0** puts a lightweight **Model Context Protocol (MCP)** server in front of your existing Contract-Style Comments (`CONTRACT.md`, `WHY.md`, `QUICKSTART.md`, `DELEGATION.md`, `DELTALOG.md`) so AI coding agents get:

1. **Human-Locked Specifications (`verify_locks` / `lock_specs`):** SHA-256 lock manifests (`.csc-locks.json`) detect any unauthorized edits to `CONTRACT.md`, `WHY.md`, `QUICKSTART.md`, or `DELEGATION.md`.
2. **Scoped Worker Context (`get_worker_scope`):** Workers query their assigned role (`WORKER-API`, `WORKER-UI`, etc.) and receive *only* their file silo and relevant invariants—instead of ingesting 100KB+ of raw docs.
3. **Read-Only Triumvirate Access (`get_triumvirate`):** Controlled, section-filterable access to `CONTRACT.md`, `WHY.md`, and `QUICKSTART.md`.
4. **Structured Delta Channel (`propose_delta`):** Workers propose changes to `DELTALOG.md` via an explicit tool rather than editing law files directly.
5. **Proof-of-Work Gate (`submit_evidence`):** Records reproducible verification evidence under `evidence/`.

Works with **both** CSC repo layouts automatically:
* `<repo>/contract/CONTRACT.md` (e.g. `my-app`)
* `<repo>/CONTRACT.md` (root-level)

## Built For

* **Spec-Driven Development (SDD):** Keep `CONTRACT.md`, `WHY.md`, and `QUICKSTART.md` as the immutable source of truth instead of prompt-and-pray vibe coding.
* **Multi-Agent Orchestration:** Enforce strict role silos (`DELEGATION.md`) and conflict-free delta proposals (`DELTALOG.md`) across parallel subagents.
* **Zero Context Drift:** Prevent silent regressions and unauthorized spec edits with SHA-256 lock verification (`verify_locks`).
* **Compatible MCP Clients:** Works with **Claude Code**, **Cursor**, **Amazon Kiro**, **Gemini CLI**, **Codex**, **OpenCode**, and any Model Context Protocol (`stdio`) client.

## Quick Start

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/pytest
```

### Run the MCP Server (stdio)

```bash
.venv/bin/csc-mcp --repo /path/to/your/csc-repo
```

Or via environment variable `CSC_REPO=/path/to/your/csc-repo`.
