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
    """Append a structured PROPOSED delta row to DELTALOG.md without modifying CONTRACT.md. Blocked until governance gate is satisfied. Records the change as pending — edit after proposing, then submit_evidence to close it."""
    blocked = core.gate_require("propose_delta")
    if blocked:
        return json.dumps({"error": "GOVERNANCE_GATE", **blocked}, indent=2)
    res = core.propose_delta(_get_repo(), proposed_change=proposed_change, rationale=rationale, proposer=proposer)
    core.gate_record_pending(res["delta_id"], proposed_change)
    return json.dumps(res, indent=2)


@mcp.tool()
def pre_mutation(file_path: str, proposed_change: str, rationale: str) -> str:
    """Declare intent to mutate a file BEFORE editing it. Logs a PROPOSED delta and marks the change as pending. This is the required first step of any code mutation."""
    blocked = core.gate_require("pre_mutation")
    if blocked:
        return json.dumps({"error": "GOVERNANCE_GATE", **blocked}, indent=2)
    res = core.propose_delta(_get_repo(), proposed_change=f"[{file_path}] {proposed_change}", rationale=rationale, proposer="WORKER")
    core.gate_record_pending(res["delta_id"], proposed_change, file_path)
    return json.dumps(res, indent=2)


@mcp.tool()
def submit_evidence(task_id: str, command: str, output: str, passed: bool = True) -> str:
    """Record reproducible Proof-of-Work evidence JSON under evidence/<task_id>.json. Requires a prior propose_delta or pre_mutation in this session."""
    blocked = core.gate_require("submit_evidence")
    if blocked:
        return json.dumps({"error": "GOVERNANCE_GATE", **blocked}, indent=2)
    no_pending = core.gate_require_pending("submit_evidence")
    if no_pending:
        return json.dumps(no_pending, indent=2)
    closed = core.gate_close_pending(task_id)
    res = core.submit_evidence(_get_repo(), task_id=task_id, command=command, output=output, passed=passed)
    res["closed_delta"] = closed
    return json.dumps(res, indent=2)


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
