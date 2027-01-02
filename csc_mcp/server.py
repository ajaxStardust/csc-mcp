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

_CSC_INSTRUCTIONS = """CSC 2.0 Governance Rules (Contract-Style Comments over MCP):
1. Phase 1 -> Phase 2 Gate: On session start, call get_triumvirate('contract', full=True), get_triumvirate('why', full=True), get_triumvirate('quickstart', full=True), list_workers(), get_worker_scope(role), verify_locks(), and gate_status(). Read 'assets' and 'future' with full=True when relevant. Do not scan the codebase, edit files, or run mutations until Phase 1 is acknowledged and Phase 2 is authorized. Phase 2 audits are strictly read-only (no edits, package installs, service restarts, or deploys).
2. Narrowest-Scope Rule: Update only the narrowest owning artifact -- CONTRACT.md (invariants, routes, boundaries), QUICKSTART.md (runbooks, key files, verification checks), ASSETS.md (visual branding, media), WHY.md (governance policy/relationships), FUTURE.md (standby roadmap), DELTALOG.md (deltas), DELEGATION.md (worker silos).
3. Pre-Execution / Pre-Mutation Gatekeeper: Workers must never edit CONTRACT.md directly and must queue law changes via propose_delta. Before editing code or files, register a PROPOSED delta with pre_mutation(file_path, proposed_change, rationale), and record verification runs with submit_evidence(task_id, command, output, passed) after verification. During user-invoked reconciliation, the Steward/Orchestrator is authorized and expected to merge evidence-backed deltas into CONTRACT.md directly, mark them MERGED in DELTALOG.md, re-lock, and commit.
4. Runtime Gatekeeper Invariants: Obey all Gatekeeper invariants in CONTRACT.md (e.g., never restart, reload, or bounce an active server or runtime process while in-flight connections or live background tasks exist).
5. Verification & Signal Discipline: Treat human-reported symptoms/diagnoses as hypotheses and corroborate with first-party probes before acting. Sign LAST REVIEWED and deltas with your own actual model identity.
6. Autonomous Completion & Clean-Tree Close: Once the user authorizes a task or invokes reconciliation, execute end-to-end without stopping to quiz the user. At reconciliation or session close, update narrowest-scope artifacts, verify with the authoritative suite, run lock_specs (confirm verify_locks ok=true), stage explicit file paths only (never git add .), and commit locally under your own model identity so the working tree never stays dirty. Keep push and rsync gated behind separate explicit authorization.
"""

mcp = MCPServer("csc-mcp", instructions=_CSC_INSTRUCTIONS)
_REPO_PATH: str | None = None


def _get_repo() -> core.CSCRepo:
    path = _REPO_PATH or os.environ.get("CSC_REPO") or os.getcwd()
    return core.resolve_csc_repo(path)


# ── Tools ───────────────────────────────────────────────────────────────

@mcp.tool()
def get_triumvirate(layer: str, section_query: str | None = None, full: bool = False) -> str:
    """Read a governance layer with scoped defaults, or full=True for complete ingestion."""
    res = core.read_triumvirate_layer(_get_repo(), layer=layer, section_query=section_query, full=full)
    core.gate_record_read(layer, complete=bool(res.get("complete")))
    return json.dumps(res, indent=2)


@mcp.tool()
def list_workers() -> str:
    """List all Worker role assignments from DELEGATION.md."""
    assignments = core.parse_delegation_table(_get_repo())
    core.gate_record_workers_listed()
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

1. Call get_triumvirate('contract', full=True), get_triumvirate('why', full=True), and get_triumvirate('quickstart', full=True). Read 'assets' and 'future' with full=True when relevant.
2. Call list_workers and get_worker_scope(role) for the role whose files you will touch.
3. Call verify_locks and gate_status to establish the current baseline; verify_locks must return ok=true.
4. Internalize the Narrowest-Scope Rule (CONTRACT=law, QUICKSTART=ops/checks, ASSETS=visual/media, WHY=governance, FUTURE=standby, DELTALOG=deltas, DELEGATION=silos) and the Pre-Mutation Gatekeeper (call pre_mutation before editing; Workers never edit CONTRACT.md directly — only the Steward merges evidence-backed deltas into CONTRACT.md during reconciliation).
5. Do not scan the codebase, edit files, access databases, restart services, or run mutations.
6. Return a concise readiness report and wait for explicit Phase 2 authorization.
"""

@mcp.prompt()
def csc_phase_two() -> str:
    """Run the read-only repository and pipeline audit."""
    return """Phase 2 — Read-only audit

1. Confirm that Phase 1 was acknowledged and your role/silo is clear.
2. Treat any human-reported symptom or diagnosis as a hypothesis; corroborate with first-party read-only probes before acting.
3. Review git status and the current session diffs.
4. Verify locks and relevant pipelines using read-only commands.
5. Do not edit files, install packages, restart/reload active servers or services (obey Gatekeeper invariants), or deploy.
6. Report concise, citation-backed findings and wait for direction before mutation.
"""

@mcp.prompt()
def csc_reconcile() -> str:
    """Reconcile session changes through the governance workflow."""
    return """Reconciliation Phase — Project Specification Stewardship

Act as the project steward and reconcile ./contract/ with the codebase edits from this session.

1. Re-establish governance: call get_triumvirate('contract', full=True), get_triumvirate('why', full=True), get_triumvirate('quickstart', full=True), list_workers, get_worker_scope(role), verify_locks, and gate_status. Do not reconcile while required specs or worker scope are unread; expected lock mismatches from in-session edits are resolved by lock_specs in step 5.
2. Review PROPOSED deltas and the session diffs. Treat the Contract as present-tense law, not a copy of git chronology. Preserve the Governance Trust Paradox. Deploy a sub-agent swarm only when it is clearly more efficient.
3. Apply the Narrowest-Scope Update Rule: invariants/boundaries -> CONTRACT.md; run commands/file map/checks -> QUICKSTART.md; resources/assets/packaging -> ASSETS.md; architecture/governance relationships -> WHY.md; roadmap -> FUTURE.md. Workers never edit CONTRACT.md directly; as Steward running user-invoked reconciliation, merge evidence-backed host-state deltas directly into CONTRACT.md and close them as MERGED after submit_evidence passes. Leave a delta PROPOSED only when it lacks evidence or represents an unapplied policy change requiring human decision. Use pre_mutation before code edits.
4. Sign every updated LAST REVIEWED line with today's date as YYYY-MM-DD-QUALIFIER (semantic qualifier, never a future date) and SIGNATURE: <your actual model identity>. Never impersonate another model.
5. Verify with the authoritative suite. Record results with submit_evidence; mark deltas MERGED only after evidence passes. Run lock_specs when reconciliation is invoked by the user, then verify_locks must return ok=true.
6. If special characters obstruct a file write, base64 is permitted only as a transport workaround; on-disk artifacts must remain plain UTF-8 Markdown.
7. Review the final diff. Do not run git add .; stage explicit file paths only, and commit locally with your own model identity as author. Do not push or rsync without separate explicit authorization. If live deployment is authorized, run rsync -n first and wait for confirmation.
8. Execute steps 1-7 end-to-end without stopping to quiz the user; finish with a clean working tree and report what changed, where, the commit hash, and the evidence path.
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
