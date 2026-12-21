"""MCP server entrypoint for CSC 2.0 (Contract-Style Comments over MCP)."""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

from mcp.server.mcpserver import MCPServer

from csc_mcp import core

mcp = MCPServer("csc-mcp")
_REPO_PATH: str | None = None


def _get_repo() -> core.CSCRepo:
    path = _REPO_PATH or os.environ.get("CSC_REPO") or os.getcwd()
    return core.resolve_csc_repo(path)


@mcp.tool()
def get_triumvirate(layer: str, section_query: str | None = None) -> str:
    """Read a governance layer ('contract', 'why', 'quickstart', 'assets', or 'future'), optionally filtered by heading/keyword."""
    res = core.read_triumvirate_layer(_get_repo(), layer=layer, section_query=section_query)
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
    return json.dumps(res, indent=2)


@mcp.tool()
def verify_locks() -> str:
    """Verify SHA-256 lock integrity of governance artifacts against .csc-locks.json."""
    res = core.verify_locks(_get_repo())
    return json.dumps(res, indent=2)


@mcp.tool()
def lock_specs(files: list[str] | None = None) -> str:
    """Human/Steward action: snapshot SHA-256 hashes of governance artifacts into .csc-locks.json."""
    res = core.lock_specs(_get_repo(), files=files)
    return json.dumps(res, indent=2)


@mcp.tool()
def propose_delta(proposed_change: str, rationale: str, proposer: str = "WORKER") -> str:
    """Append a structured PROPOSED delta row to DELTALOG.md without modifying CONTRACT.md."""
    res = core.propose_delta(_get_repo(), proposed_change=proposed_change, rationale=rationale, proposer=proposer)
    return json.dumps(res, indent=2)


@mcp.tool()
def submit_evidence(task_id: str, command: str, output: str, passed: bool = True) -> str:
    """Record reproducible Proof-of-Work evidence JSON under evidence/<task_id>.json."""
    res = core.submit_evidence(_get_repo(), task_id=task_id, command=command, output=output, passed=passed)
    return json.dumps(res, indent=2)


def main(argv: list[str] | None = None) -> None:
    global _REPO_PATH
    parser = argparse.ArgumentParser(description="CSC 2.0 MCP Server")
    parser.add_argument("--repo", help="Path to the CSC-governed repository", default=None)
    args, _ = parser.parse_known_args(argv)
    if args.repo:
        _REPO_PATH = args.repo
    mcp.run()


if __name__ == "__main__":
    main()
