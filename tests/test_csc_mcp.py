"""Tests for CSC 2.0 core and MCP tool behavior."""

import asyncio
import json
from pathlib import Path

from csc_mcp import core


def _open_gate() -> None:
    core.reset_gate()
    for layer in core.REQUIRED_STARTUP_LAYERS:
        core.gate_record_read(layer, complete=True)
    core.gate_record_workers_listed()
    core.gate_record_locks(True)
    core.gate_record_scope("WORKER-BOOKS")


def _make_sample_repo(tmp_path: Path, nested: bool = True) -> Path:
    gov = (tmp_path / "contract") if nested else tmp_path
    gov.mkdir(parents=True, exist_ok=True)
    (gov / "CONTRACT.md").write_text(
        "# CONTRACT.md\n\n"
        "## Multi-Agent Orchestration Invariants\n"
        "- INV-01: Workers never edit CONTRACT.md.\n\n"
        "## Books Invariants\n"
        "- INV-BOOKS-01: Keep markdown_content and job.input_text aligned.\n",
        encoding="utf-8",
    )
    (gov / "WHY.md").write_text("# WHY.md\n\nRationale.\n", encoding="utf-8")
    (gov / "QUICKSTART.md").write_text("# QUICKSTART.md\n\nRun pytest.\n", encoding="utf-8")
    (gov / "ASSETS.md").write_text("# ASSETS.md\n\nMedia and asset invariants.\n", encoding="utf-8")
    (gov / "FUTURE.md").write_text("# FUTURE.md\n\nStandby roadmap.\n", encoding="utf-8")
    (gov / "DELEGATION.md").write_text(
        "# DELEGATION.md\n\n"
        "| Agent Identity | Responsibility | File Scope / Silo | Timestamp (UTC) | Status |\n"
        "|---|---|---|---|---|\n"
        "| `WORKER-BOOKS` | Books Blueprint | `app/books/` | 2026-07-31 | ACTIVE |\n",
        encoding="utf-8",
    )
    (gov / "DELTALOG.md").write_text(
        "# DELTALOG.md\n\n"
        "## Proposal Queue\n\n"
        "| ID | Proposed Change | Rationale | Status | Approver |\n"
        "|---|---|---|---|---|\n"
        "| `DELTA-009` | Prior fix | Reason | `MERGED` | `CONDUCTOR-01` |\n\n"
        "## Last Updated\n"
        "- **LAST UPDATED**: 2026-07-31-REVIEW  SIGNATURE: CONDUCTOR-01\n",
        encoding="utf-8",
    )
    return tmp_path


def test_resolve_both_layouts(tmp_path: Path) -> None:
    nested = _make_sample_repo(tmp_path / "nested", nested=True)
    root = _make_sample_repo(tmp_path / "root", nested=False)
    assert core.resolve_csc_repo(nested).gov_dir == nested / "contract"
    assert core.resolve_csc_repo(root).gov_dir == root


def test_lock_and_tamper_detection(tmp_path: Path) -> None:
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)

    unlocked = core.verify_locks(repo)
    assert unlocked["locked"] is False

    core.lock_specs(repo)
    ok = core.verify_locks(repo)
    assert ok["locked"] is True and ok["ok"] is True
    assert "ASSETS.md" in ok["verified"]
    assert "FUTURE.md" in ok["verified"]

    assets = core.read_triumvirate_layer(repo, "assets")
    assert "Media and asset invariants." in assets["content"]
    future = core.read_triumvirate_layer(repo, "future")
    assert "Standby roadmap." in future["content"]

    # Simulate unauthorized agent edit to CONTRACT.md
    (repo.artifact("CONTRACT.md")).write_text("# tampered\n", encoding="utf-8")
    tampered = core.verify_locks(repo)
    assert tampered["ok"] is False
    assert tampered["mismatches"][0]["file"] == "CONTRACT.md"


def test_worker_scope_and_delta_and_evidence(tmp_path: Path) -> None:
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    _open_gate()

    scope = core.get_worker_scope(repo, "WORKER-BOOKS")
    assert scope["found"] is True
    assert scope["assignment"]["scope"] == "app/books/"
    assert any("INV-BOOKS-01" in inv for inv in scope["relevant_invariants"])

    delta = core.propose_delta(repo, "Add MCP lock check", "Prevent drift", proposer="WORKER-BOOKS")
    assert delta["delta_id"] == "DELTA-010"
    deltalog = repo.artifact("DELTALOG.md").read_text(encoding="utf-8")
    assert deltalog.index("DELTA-009") < deltalog.index("DELTA-010") < deltalog.index("## Last Updated")
    assert "- **LAST UPDATED**: 2026-07-31-REVIEW  SIGNATURE: CONDUCTOR-01" in deltalog

    core.gate_record_pending(delta["delta_id"], "Add MCP lock check")
    ev = core.submit_evidence(repo, "DELTA-010", "pytest", "3 passed", passed=True)
    assert ev["passed"] is True
    assert Path(ev["path"]).is_file()




def test_propose_delta_handles_empty_queue_and_escapes_text(tmp_path: Path) -> None:
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    repo.artifact("DELTALOG.md").write_text(
        "# DELTALOG.md\n\n"
        "## Proposal Queue\n\n"
        "| ID | Proposed Change | Rationale | Status | Approver |\n"
        "|---|---|---|---|---|\n\n"
        "The queue is empty: no proposals have been submitted against this baseline.\n\n"
        "## Last Updated\n"
        "- **LAST UPDATED**: 2026-07-31-REVIEW  SIGNATURE: CONDUCTOR-01\n",
        encoding="utf-8",
    )

    _open_gate()
    delta = core.propose_delta(
        repo,
        "Add | lock\ncheck",
        "Prevent\ndrift",
        proposer="WORKER-BOOKS",
    )

    assert delta["delta_id"] == "DELTA-001"
    deltalog = repo.artifact("DELTALOG.md").read_text(encoding="utf-8")
    assert deltalog.index("DELTA-001") < deltalog.index("## Last Updated")
    assert "Add \\| lock check" in deltalog
    assert "Prevent drift" in deltalog
    assert "queue is empty" not in deltalog
    assert "- **LAST UPDATED**: 2026-07-31-REVIEW  SIGNATURE: CONDUCTOR-01" in deltalog

def test_server_module_loads() -> None:
    from csc_mcp import server

    assert server.mcp.name == "csc-mcp"
    instructions = server.mcp.instructions or ""
    assert "Narrowest-Scope Rule" in instructions
    assert "Gatekeeper" in instructions
    assert "pre_mutation" in instructions
    assert "get_triumvirate('contract', full=True)" in instructions
    assert "get_triumvirate('why', full=True)" in instructions
    assert "get_triumvirate('quickstart', full=True)" in instructions


def test_workflow_prompts_registered() -> None:
    from csc_mcp import server

    prompts = asyncio.run(server.mcp.list_prompts())
    names = {prompt.name for prompt in prompts}
    assert {"csc_phase_one", "csc_phase_two", "csc_reconcile", "csc_deploy"} <= names
    assert "wait for explicit Phase 2 authorization" in server.csc_phase_one()
    assert "get_triumvirate('contract', full=True)" in server.csc_phase_one()
    assert "get_triumvirate('why', full=True)" in server.csc_phase_one()
    assert "get_triumvirate('quickstart', full=True)" in server.csc_phase_one()
    reconcile = server.csc_reconcile()
    assert "get_triumvirate('contract', full=True)" in reconcile
    assert "Governance Trust Paradox" in reconcile
    assert "YYYY-MM-DD-QUALIFIER" in reconcile
    assert "Workers never edit CONTRACT.md directly" in reconcile
    assert "merge evidence-backed host-state deltas directly into CONTRACT.md" in reconcile
    assert "Leave a delta PROPOSED only when it lacks evidence" in reconcile
    phase_one = server.csc_phase_one()
    assert "Workers never edit CONTRACT.md directly" in phase_one
    assert "only the Steward merges" in phase_one
    assert "Workers must never edit CONTRACT.md directly" in server._CSC_INSTRUCTIONS
    assert "Steward/Orchestrator is authorized" in server._CSC_INSTRUCTIONS
    assert "Do not run git add ." in reconcile
    assert "rsync -n" in reconcile
    assert "rsync -n" in server.csc_deploy()


def test_server_workflow_chain(tmp_path: Path, monkeypatch) -> None:
    from csc_mcp import server

    repo_path = _make_sample_repo(tmp_path)
    monkeypatch.setattr(server, "_REPO_PATH", str(repo_path))
    core.reset_gate()

    blocked = json.loads(server.propose_delta("Blocked", "Blocked"))
    assert blocked["error"] == "GOVERNANCE_GATE"

    server.lock_specs()
    server.list_workers()
    for layer in core.REQUIRED_STARTUP_LAYERS:
        server.get_triumvirate(layer=layer, full=True)
    server.verify_locks()
    server.get_worker_scope(role="WORKER-BOOKS")
    proposed = json.loads(
        server.pre_mutation("app/books/routes.py", "Add figures route", "YouTube link target")
    )
    assert proposed["delta_id"] == "DELTA-010"

    evidence = json.loads(server.submit_evidence(proposed["delta_id"], "pytest", "10 passed"))
    assert evidence["passed"] is True
    assert evidence["closed_delta"]["file"] == "app/books/routes.py"


def test_evidence_requires_pending_change(tmp_path: Path) -> None:
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    _open_gate()

    result = core.submit_evidence(repo, "DELTA-010", "pytest", "ok")
    assert result["error"] == "NO_PENDING_CHANGE"


def test_gate_close_pending_matches_by_delta_id(tmp_path: Path) -> None:
    """Evidence for delta B must not close delta A (DELTA-023 regression guard)."""
    _open_gate()

    core.gate_record_pending("DELTA-A", "First change", "file_a.py")
    core.gate_record_pending("DELTA-B", "Second change", "file_b.py")

    # Close DELTA-B by name — DELTA-A must remain pending
    closed = core.gate_close_pending("DELTA-B")
    assert closed["delta_id"] == "DELTA-B"

    status = core.gate_status()
    assert len(status["pending_changes"]) == 1
    assert status["pending_changes"][0]["delta_id"] == "DELTA-A"
    assert len(status["completed_changes"]) == 1
    assert status["completed_changes"][0]["delta_id"] == "DELTA-B"


def test_gate_close_pending_unknown_task_id_records_null(tmp_path: Path) -> None:
    """Closing an unknown task_id records closed_delta=null and leaves pending queue intact."""
    _open_gate()

    core.gate_record_pending("DELTA-A", "A change", "some_file.py")
    closed = core.gate_close_pending("DELTA-UNKNOWN")

    assert closed == {}
    status = core.gate_status()
    # DELTA-A must still be pending
    assert len(status["pending_changes"]) == 1
    assert status["pending_changes"][0]["delta_id"] == "DELTA-A"
    # completed entry records null delta_id to signal the mismatch
    assert status["completed_changes"][-1]["delta_id"] is None


# ── Governance gate tests ───────────────────────────────────────────────

def test_gate_blocks_before_governance_read(tmp_path: Path) -> None:
    """Gate must refuse propose_delta and submit_evidence before contract is read."""
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    core.reset_gate()

    # Gate is not ready
    status = core.gate_status()
    assert status["ready"] is False
    assert len(status["blockers"]) > 0

    # propose_delta is blocked
    blocked = core.gate_require("propose_delta")
    assert blocked is not None
    assert blocked["blocked_action"] == "propose_delta"

    # submit_evidence is blocked
    blocked2 = core.gate_require("submit_evidence")
    assert blocked2 is not None

    direct_delta = core.propose_delta(repo, "Blocked change", "Blocked")
    assert direct_delta["error"] == "GOVERNANCE_GATE"
    direct_evidence = core.submit_evidence(repo, "DELTA-010", "pytest", "ok")
    assert direct_evidence["error"] == "GOVERNANCE_GATE"


def test_full_read_returns_complete_content(tmp_path: Path) -> None:
    """full=True returns the entire layer without the default response cap."""
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    repo.artifact("WHY.md").write_text("# WHY.md\n\n" + ("x" * 20000) + "\n", encoding="utf-8")

    scoped = core.read_triumvirate_layer(repo, "why")
    assert scoped["truncated"] is True
    assert scoped["complete"] is False
    assert len(scoped["content"]) == 16000
    assert scoped["total_chars"] > len(scoped["content"])

    full = core.read_triumvirate_layer(repo, "why", full=True)
    assert full["truncated"] is False
    assert full["complete"] is True
    assert len(full["content"]) == full["total_chars"]


def test_filtered_and_missing_reads_never_complete(tmp_path: Path) -> None:
    """Section queries and missing files cannot satisfy complete ingestion."""
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)

    filtered = core.read_triumvirate_layer(repo, "contract", section_query="Books", full=True)
    assert filtered["found"] is True
    assert filtered["complete"] is False
    assert "INV-BOOKS-01" in filtered["content"]

    repo.artifact("WHY.md").unlink()
    missing = core.read_triumvirate_layer(repo, "why", full=True)
    assert missing["found"] is False
    assert missing["complete"] is False
    assert missing["truncated"] is False


def test_server_records_only_complete_reads(tmp_path: Path, monkeypatch) -> None:
    """The MCP adapter records partial reads but only completes the layer on full ingestion."""
    from csc_mcp import server

    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    repo.artifact("WHY.md").write_text("# WHY.md\n\n" + ("x" * 20000) + "\n", encoding="utf-8")
    monkeypatch.setattr(server, "_REPO_PATH", str(repo_path))
    core.reset_gate()

    partial = json.loads(server.get_triumvirate("why"))
    assert partial["complete"] is False
    assert "why" in core.gate_status()["layers_read"]
    assert "why" not in core.gate_status()["complete_layers_read"]

    filtered = json.loads(server.get_triumvirate("contract", section_query="Books", full=True))
    assert filtered["complete"] is False
    assert "contract" not in core.gate_status()["complete_layers_read"]

    complete = json.loads(server.get_triumvirate("why", full=True))
    assert complete["complete"] is True
    assert "why" in core.gate_status()["complete_layers_read"]


def test_gate_opens_after_complete_startup(tmp_path: Path) -> None:
    """Gate opens after complete required reads, worker registry, scope, and verified locks."""
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    core.reset_gate()

    for layer in core.REQUIRED_STARTUP_LAYERS:
        core.read_triumvirate_layer(repo, layer, full=True)
        core.gate_record_read(layer, complete=True)

    assert core.gate_require("propose_delta") is not None

    core.gate_record_workers_listed()
    core.gate_record_locks(True)
    assert core.gate_require("propose_delta") is not None

    core.gate_record_scope("WORKER-BOOKS")
    assert core.gate_require("propose_delta") is None
    status = core.gate_status()
    assert status["ready"] is True
    assert set(core.REQUIRED_STARTUP_LAYERS) <= set(status["complete_layers_read"])
    assert status["workers_listed"] is True
    assert "WORKER-BOOKS" in status["worker_scopes_loaded"]


def test_full_chain_propose_mutate_evidence(tmp_path: Path) -> None:
    """The mandated chain: read contract → propose_delta → edit → submit_evidence."""
    repo_path = _make_sample_repo(tmp_path)
    repo = core.resolve_csc_repo(repo_path)
    core.reset_gate()

    # Step 0: read governance
    for layer in core.REQUIRED_STARTUP_LAYERS:
        core.read_triumvirate_layer(repo, layer, full=True)
        core.gate_record_read(layer, complete=True)
    core.gate_record_workers_listed()
    core.gate_record_locks(True)
    core.gate_record_scope("WORKER-BOOKS")

    # Step 1: submit_evidence is blocked — no pending change
    no_pending = core.gate_require_pending("submit_evidence")
    assert no_pending is not None
    assert no_pending["error"] == "NO_PENDING_CHANGE"

    # Step 2: propose_delta registers a pending change
    delta = core.propose_delta(repo, "Fix Ch 01b period", "TTS pause", proposer="WORKER-BOOKS")
    core.gate_record_pending(delta["delta_id"], "Fix Ch 01b period")
    status = core.gate_status()
    assert len(status["pending_changes"]) == 1

    # Step 3: pre_mutation registers another pending change
    delta2 = core.propose_delta(repo, "[app/books/routes.py] Add figures route", "YouTube link target")
    core.gate_record_pending(delta2["delta_id"], "Add figures route", "app/books/routes.py")
    status2 = core.gate_status()
    assert len(status2["pending_changes"]) == 2

    # Step 4: submit_evidence closes the matching pending change by delta_id
    ev = core.submit_evidence(repo, delta["delta_id"], "pytest", "ok")
    assert ev["passed"] is True
    closed = core.gate_close_pending(delta["delta_id"])
    assert closed["delta_id"] == delta["delta_id"]

    status3 = core.gate_status()
    assert len(status3["pending_changes"]) == 1
    assert len(status3["completed_changes"]) == 1


def test_pre_mutation_registers_pending(tmp_path: Path) -> None:
    """pre_mutation must register a pending change with file path."""
    repo_path = _make_sample_repo(tmp_path)
    _open_gate()

    core.gate_record_pending("DELTA-100", "Add figures route", "app/templates/books/figures.html")
    status = core.gate_status()
    assert len(status["pending_changes"]) == 1
    assert status["pending_changes"][0]["file"] == "app/templates/books/figures.html"


def test_governance_self_test() -> None:
    """This repository's own contract/ must be resolvable and verifiable (FUTURE.md Near-Term 2)."""
    repo_root = Path(__file__).resolve().parent.parent
    contract_dir = repo_root / "contract"
    if not contract_dir.is_dir():
        import pytest
        pytest.skip("contract/ not present (LOCAL-ONLY, absent in fresh clones)")

    repo = core.resolve_csc_repo(repo_root)
    assert repo.gov_dir == contract_dir

    locks = core.verify_locks(repo)
    assert locks["locked"] is True
    assert locks["ok"] is True
    assert len(locks["mismatches"]) == 0
    assert len(locks["missing"]) == 0

    workers = core.parse_delegation_table(repo)
    assert len(workers) > 0
    assert any(w["role"] == "CONDUCTOR-01" for w in workers)
