# CSC Governance for VS Code

**From the author of *Master of the Lake: Spec Driven AI Governance* — the MCP server that accompanies the book.**

Installs the `csc-mcp` MCP server so your AI coding agent can read governance contracts, check worker scopes, propose deltas, and submit evidence — without leaving VS Code.

## Prerequisites

Install the server from GitHub:

```bash
git clone https://github.com/ajaxStardust/csc-mcp.git
cd csc-mcp
python3 -m venv .venv
.venv/bin/pip install -e .
```

## Setup

1. Install this extension.
2. Open the governed repository (the one with `contract/CONTRACT.md`).
3. VS Code detects the MCP server automatically.

That's it. The server resolves the repo from your workspace folder.

## Manual setup (without this extension)

If you prefer not to install the extension, add this to `.vscode/mcp.json` in your project:

```json
{
  "servers": {
    "csc-mcp": {
      "command": "csc-mcp",
      "args": ["--repo", "."]
    }
  }
}
```

Or for LAN/HTTP mode (start the server first):

```bash
csc-mcp --repo . --transport streamable-http --port 8055
```

Then in VS Code MCP settings, add an HTTP server with URL `http://localhost:8055`.

## Tools

| Tool | What it does |
|---|---|
| `get_triumvirate` | Read governance layers (contract, why, quickstart, assets, future) |
| `list_workers` | List worker role assignments |
| `get_worker_scope` | Get a worker's file silo and relevant invariants |
| `verify_locks` | Check governance artifact integrity |
| `lock_specs` | Snapshot governance hashes (Steward action) |
| `gate_status` | See what's blocking proposal/evidence |
| `propose_delta` | Queue a change in DELTALOG.md |
| `pre_mutation` | Declare intent to edit a file (required first step) |
| `submit_evidence` | Record proof-of-work evidence |

## License

GPL-3.0-or-later
