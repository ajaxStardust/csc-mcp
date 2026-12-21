"""Tests for CSC 2.0 core and MCP tool behavior."""

from pathlib import Path

from csc_mcp import core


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
        "| ID | Proposed Change | Rationale | Status | Approver |\n"
        "|---|---|---|---|---|\n"
        "| `DELTA-009` | Prior fix | Reason | `MERGED` | `CONDUCTOR-01` |\n",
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

    scope = core.get_worker_scope(repo, "WORKER-BOOKS")
    assert scope["found"] is True
    assert scope["assignment"]["scope"] == "app/books/"
    assert any("INV-BOOKS-01" in inv for inv in scope["relevant_invariants"])

    delta = core.propose_delta(repo, "Add MCP lock check", "Prevent drift", proposer="WORKER-BOOKS")
    assert delta["delta_id"] == "DELTA-010"
    assert "DELTA-010" in repo.artifact("DELTALOG.md").read_text(encoding="utf-8")

    ev = core.submit_evidence(repo, "DELTA-010", "pytest", "3 passed", passed=True)
    assert ev["passed"] is True
    assert Path(ev["path"]).is_file()


def test_server_module_loads() -> None:
    from csc_mcp import server

    assert server.mcp.name == "csc-mcp"
