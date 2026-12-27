"""MCP server entrypoint for CSC 2.0 (Contract-Style Comments over MCP).

Governance gate: proposal and evidence tools refuse to operate until
the agent has read the governing specs (Triumvirate + worker scope).
This turns the contract from a convention into a runtime precondition.
"""

from __future__ import annotations

import argparse
import json
import os

from mcp.server.mcpserver import MCPServer

from csc_mcp import core

mcp = MCPServer("csc-mcp")
_REPO_PATH: str | None = None


def _get_repo() -> core.CSCRepo:
    path = _REPO_PATH or os.environ.get("CSC_REPO") or os.getcwd()
    return core.resolve_csc_repo(path)


# ── Tools ───────────────────────────────────────────────────────────────

@mcp.tool()
def get_triumvirate(layer: str, section_query: str | None = None) -> str:
    """Read a governance layer ('contract', 'why', 'quickstart', 'assets', or 'future'), optionally filtered by heading/keyword."""
    res = core.read_triumvirate_layer(_get_repo(), layer=layer, section_query=section_query)
    core.gate_record_read(layer)
    return json.dumps(res, indent=2)


@mcp.tool()
def list_workers() -> str:
    """List all Worker role assignments from DELEGATION.md."""
    assignments = core.parse_delegation_table(_get_repo())
    return json.dumps({"count": len(assignments), "assignments": assignments}, indent=2)


@mcp.tool()
def get_worker_scope(role: str) -> str:
    """Return a Worker's scoped file silo, lock status, and relevant invariants from CONTRACT.md."""
    res = core.get_worker_scope(_get_repo(), role=role)
    if res.get("found"):
        core.gate_record_scope(role)
    return json.dumps(res, indent=2)


@mcp.tool()
def verify_locks() -> str:
    """Verify SHA-256 lock integrity of governance artifacts against .csc-locks.json."""
    res = core.verify_locks(_get_repo())
    core.gate_record_locks(bool(res.get("ok")))
    return json.dumps(res, indent=2)


@mcp.tool()
def lock_specs(files: list[str] | None = None) -> str:
    """Human/Steward action: snapshot SHA-256 hashes of governance artifacts into .csc-locks.json."""
    res = core.lock_specs(_get_repo(), files=files)
    return json.dumps(res, indent=2)


@mcp.tool()
def gate_status() -> str:
    """Show governance gate state: which specs have been read and what blocks proposal/evidence."""
    return json.dumps(core.gate_status(), indent=2)


@mcp.tool()
def propose_delta(proposed_change: str, rationale: str, proposer: str = "WORKER") -> str:
    """Insert a PROPOSED delta into DELTALOG.md without modifying CONTRACT.md."""
    res = core.propose_delta(_get_repo(), proposed_change=proposed_change, rationale=rationale, proposer=proposer)
    if "error" in res:
        return json.dumps(res, indent=2)
    core.gate_record_pending(res["delta_id"], proposed_change)
    return json.dumps(res, indent=2)


@mcp.tool()
def pre_mutation(file_path: str, proposed_change: str, rationale: str) -> str:
    """Register a PROPOSED delta and pending file mutation before editing."""
    res = core.propose_delta(_get_repo(), proposed_change=f"[{file_path}] {proposed_change}", rationale=rationale, proposer="WORKER")
    if "error" in res:
        return json.dumps(res, indent=2)
    core.gate_record_pending(res["delta_id"], proposed_change, file_path)
    return json.dumps(res, indent=2)


@mcp.tool()
def submit_evidence(task_id: str, command: str, output: str, passed: bool = True) -> str:
    """Record evidence and close the matching pending change after verification."""
    res = core.submit_evidence(_get_repo(), task_id=task_id, command=command, output=output, passed=passed)
    if "error" in res:
        return json.dumps(res, indent=2)
    closed = core.gate_close_pending(task_id)
    res["closed_delta"] = closed
    return json.dumps(res, indent=2)


# ── Agent workflow prompts ─────────────────────────────────────────────
# Prompts guide agents through the established CSC sequence without adding
# tools beyond the nine-tool contract.

@mcp.prompt()
def csc_phase_one() -> str:
    """Initialize governance before any codebase audit or mutation."""
    return """Phase 1 — Governance initialization

1. Call get_triumvirate('contract') and read other layers only when relevant.
2. Call list_workers and get_worker_scope(role) for the role whose files you will touch.
3. Call verify_locks and gate_status to establish the current baseline.
4. Do not scan the codebase, edit files, access databases, or run mutations.
5. Return a concise readiness report and wait for explicit Phase 2 authorization.
"""


@mcp.prompt()
def csc_phase_two() -> str:
    """Run the read-only repository and pipeline audit."""
    return """Phase 2 — Read-only audit

1. Confirm that Phase 1 was acknowledged.
2. Review git status and the current session diffs.
3. Verify locks and relevant pipelines using read-only commands.
4. Do not edit files, install packages, restart services, or deploy.
5. Report concise findings and wait for direction before mutation.
"""


@mcp.prompt()
def csc_reconcile() -> str:
    """Reconcile session changes through the governance workflow."""
    return """Reconciliation Phase

1. Review PROPOSED deltas and the session diffs.
2. Call pre_mutation before editing code; use propose_delta for law changes.
3. Apply only narrowest-scope updates. Never edit CONTRACT.md directly.
4. Update LAST REVIEWED as YYYY-MM-DD-QUALIFIER with SIGNATURE: <actual model identity>.
5. Mark deltas MERGED only after submit_evidence passes.
6. Run lock_specs and then verify_locks.
7. Stage explicit file paths only; never use `git add .`. Do not push or rsync without separate authorization.
"""


@mcp.prompt()
def csc_deploy() -> str:
    """Guide a confirmed, dry-run-first live deployment."""
    return """Deployment Phase

1. Require explicit user authorization for live rsync.
2. Confirm source, destination, credentials, and an explicit file allowlist.
3. Run rsync -n and show the dry-run output.
4. Wait for user confirmation before performing the actual rsync.
5. Verify deployed hashes and the affected entry point. Never include contract/, evidence/, .env, or cookies.txt.
"""


def main(argv: list[str] | None = None) -> None:
    global _REPO_PATH
    parser = argparse.ArgumentParser(description="CSC 2.0 MCP Server")
    parser.add_argument("--repo", help="Path to the CSC-governed repository", default=None)
    parser.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio", help="MCP transport (default: stdio)")
    parser.add_argument("--port", type=int, default=8055, help="Port for streamable-http transport (default: 8055)")
    args, _ = parser.parse_known_args(argv)
    if args.repo:
        _REPO_PATH = args.repo
    if args.transport == "streamable-http":
        mcp.run(transport="streamable-http", host="0.0.0.0", port=args.port)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
