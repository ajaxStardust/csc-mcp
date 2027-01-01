"""Core CSC 2.0 repository discovery, lock verification, scoping, delta logging, and governance gate."""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TRIUMVIRATE_FILES = {
    "contract": "CONTRACT.md",
    "why": "WHY.md",
    "quickstart": "QUICKSTART.md",
    "assets": "ASSETS.md",
    "future": "FUTURE.md",
}
REQUIRED_STARTUP_LAYERS = ("contract", "why", "quickstart")
LOCKED_CANDIDATES = ("CONTRACT.md", "WHY.md", "QUICKSTART.md", "ASSETS.md", "FUTURE.md", "DELEGATION.md")
LOCKS_FILENAME = ".csc-locks.json"

# ── Governance gate: session state ──────────────────────────────────────
_gate_lock = threading.RLock()
_gate: dict[str, Any] = {
    "layers_read": set(),
    "complete_layers_read": set(),
    "worker_scope_loaded": set(),
    "workers_listed": False,
    "locks_verified": False,
    "pending_changes": [],
    "completed_changes": [],
}


def reset_gate() -> None:
    """Reset session gate state (for tests or new sessions)."""
    with _gate_lock:
        _gate["layers_read"] = set()
        _gate["complete_layers_read"] = set()
        _gate["worker_scope_loaded"] = set()
        _gate["workers_listed"] = False
        _gate["locks_verified"] = False
        _gate["pending_changes"] = []
        _gate["completed_changes"] = []


def gate_status() -> dict[str, Any]:
    """Return current governance gate state."""
    with _gate_lock:
        missing_layers = [
            layer for layer in REQUIRED_STARTUP_LAYERS if layer not in _gate["complete_layers_read"]
        ]
        triumvirate_read = not missing_layers
        ready = (
            triumvirate_read
            and _gate["workers_listed"]
            and len(_gate["worker_scope_loaded"]) > 0
            and _gate["locks_verified"]
        )
        blockers = []
        if missing_layers:
            blockers.append(
                "Complete reads required for: "
                + ", ".join(missing_layers)
                + ". Call get_triumvirate('<layer>', full=True)."
            )
        if not _gate["workers_listed"]:
            blockers.append("Call list_workers() before proposing or submitting evidence.")
        if not _gate["worker_scope_loaded"]:
            blockers.append("Call get_worker_scope(role) for the worker whose scope you are touching.")
        if not _gate["locks_verified"]:
            blockers.append("Call verify_locks() and require ok=true before proposing or submitting evidence.")
        return {
            "ready": ready,
            "triumvirate_read": triumvirate_read,
            "layers_read": sorted(_gate["layers_read"]),
            "complete_layers_read": sorted(_gate["complete_layers_read"]),
            "workers_listed": _gate["workers_listed"],
            "worker_scopes_loaded": sorted(_gate["worker_scope_loaded"]),
            "locks_verified": _gate["locks_verified"],
            "pending_changes": list(_gate["pending_changes"]),
            "completed_changes": list(_gate["completed_changes"]),
            "blockers": blockers,
        }


def gate_require(action: str) -> dict[str, Any] | None:
    """Return gate_status if NOT ready (blocked), else None (proceed)."""
    status = gate_status()
    if not status["ready"]:
        status["blocked_action"] = action
        return status
    return None


def gate_require_pending(action: str) -> dict[str, Any] | None:
    """Return error dict if no pending change exists (for submit_evidence)."""
    with _gate_lock:
        if not _gate["pending_changes"]:
            return {
                "error": "NO_PENDING_CHANGE",
                "message": "Call propose_delta or pre_mutation before submit_evidence. The chain is: read contract → propose_delta → edit → submit_evidence.",
                "gate": gate_status(),
            }
    return None


def _require_gate(action: str) -> dict[str, Any] | None:
    """Return a structured gate error for direct core callers."""
    blocked = gate_require(action)
    if blocked is not None:
        return {"error": "GOVERNANCE_GATE", **blocked}
    return None


def _require_pending_change(action: str) -> dict[str, Any] | None:
    """Return a structured pending-change error for direct core callers."""
    return gate_require_pending(action)


def gate_record_read(layer: str, complete: bool = False) -> None:
    """Mark a governance layer as read, optionally marking complete ingestion."""
    key = layer.lower().strip()
    with _gate_lock:
        _gate["layers_read"].add(key)
        if complete:
            _gate["complete_layers_read"].add(key)


def gate_record_workers_listed() -> None:
    """Mark the worker registry as listed."""
    with _gate_lock:
        _gate["workers_listed"] = True


def gate_record_scope(role: str) -> None:
    """Mark a worker scope as loaded."""
    with _gate_lock:
        _gate["worker_scope_loaded"].add(role.upper())


def gate_record_locks(ok: bool) -> None:
    """Record lock verification result."""
    with _gate_lock:
        _gate["locks_verified"] = bool(ok)


def gate_record_pending(delta_id: str, change: str, file_path: str | None = None) -> None:
    """Record a pending change awaiting evidence."""
    with _gate_lock:
        entry: dict[str, str] = {"delta_id": delta_id, "change": change[:120]}
        if file_path:
            entry["file"] = file_path
        _gate["pending_changes"].append(entry)


def gate_close_pending(task_id: str) -> dict[str, str]:
    """Close the pending change whose delta_id matches task_id. Returns the closed entry.

    Falls back to the oldest pending change only when no exact match exists, and
    records ``closed_delta=null`` in that case so callers can detect the mismatch.
    """
    with _gate_lock:
        # Prefer an exact match on delta_id so evidence is always attributed correctly.
        match_idx = next(
            (i for i, e in enumerate(_gate["pending_changes"]) if e["delta_id"] == task_id),
            None,
        )
        if match_idx is not None:
            closed = _gate["pending_changes"].pop(match_idx)
            _gate["completed_changes"].append({"task_id": task_id, "delta_id": closed["delta_id"]})
        else:
            # No matching delta — record evidence but don't close an unrelated pending change.
            closed = {}
            _gate["completed_changes"].append({"task_id": task_id, "delta_id": None})
    return closed


@dataclass(frozen=True)
class CSCRepo:
    """Resolved paths for a Contract-Style Comments repository."""

    root: Path
    gov_dir: Path

    def artifact(self, name: str) -> Path:
        return self.gov_dir / name

    @property
    def locks_path(self) -> Path:
        return self.gov_dir / LOCKS_FILENAME


def resolve_csc_repo(repo_path: str | Path) -> CSCRepo:
    """Locate governance directory (`<repo>/contract/` or `<repo>/`)."""
    root = Path(repo_path).expanduser().resolve()
    if not root.is_dir():
        raise FileNotFoundError(f"Repository path does not exist: {root}")

    sub = root / "contract"
    if sub.is_dir() and (sub / "CONTRACT.md").is_file():
        return CSCRepo(root=root, gov_dir=sub)
    if (root / "CONTRACT.md").is_file():
        return CSCRepo(root=root, gov_dir=root)
    if sub.is_dir():
        return CSCRepo(root=root, gov_dir=sub)
    raise FileNotFoundError(f"No CONTRACT.md found in {root} or {sub}")


def file_sha256(path: Path) -> str:
    """Compute SHA-256 hex digest of a file's UTF-8 normalized text."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lock_specs(repo: CSCRepo, files: list[str] | None = None) -> dict[str, Any]:
    """Snapshot SHA-256 hashes of governance artifacts into `.csc-locks.json`."""
    targets = files or list(LOCKED_CANDIDATES)
    hashes: dict[str, str] = {}
    for name in targets:
        p = repo.artifact(name)
        if p.is_file():
            hashes[name] = file_sha256(p)

    payload = {
        "locked_at": datetime.now(timezone.utc).isoformat(),
        "gov_dir": str(repo.gov_dir),
        "hashes": hashes,
    }
    repo.locks_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def verify_locks(repo: CSCRepo) -> dict[str, Any]:
    """Verify governance artifacts against `.csc-locks.json`."""
    if not repo.locks_path.is_file():
        return {
            "locked": False,
            "ok": False,
            "message": f"No {LOCKS_FILENAME} found. Run lock_specs (human action) to establish lock baseline.",
            "mismatches": [],
            "missing": [],
        }

    data = json.loads(repo.locks_path.read_text(encoding="utf-8"))
    expected: dict[str, str] = data.get("hashes", {})
    mismatches: list[dict[str, str]] = []
    missing: list[str] = []
    verified: list[str] = []

    for name, exp_hash in expected.items():
        p = repo.artifact(name)
        if not p.is_file():
            missing.append(name)
            continue
        actual = file_sha256(p)
        if actual != exp_hash:
            mismatches.append({"file": name, "expected": exp_hash[:12], "actual": actual[:12]})
        else:
            verified.append(name)

    return {
        "locked": True,
        "ok": not mismatches and not missing,
        "locked_at": data.get("locked_at"),
        "verified": verified,
        "mismatches": mismatches,
        "missing": missing,
    }


def parse_delegation_table(repo: CSCRepo) -> list[dict[str, str]]:
    """Parse the Markdown assignment table in `DELEGATION.md`."""
    p = repo.artifact("DELEGATION.md")
    if not p.is_file():
        return []

    rows: list[dict[str, str]] = []
    for line in p.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|") or s.startswith("|---") or "Agent Identity" in s:
            continue
        cells = [c.strip().replace("`", "") for c in s.strip("|").split("|")]
        if len(cells) >= 5:
            rows.append(
                {
                    "role": cells[0],
                    "responsibility": cells[1],
                    "scope": cells[2],
                    "timestamp": cells[3],
                    "status": cells[4],
                }
            )
    return rows


def extract_relevant_invariants(repo: CSCRepo, scope_text: str, max_chars: int = 8000) -> list[str]:
    """Extract invariant sections from `CONTRACT.md` matching keywords in `scope_text`."""
    p = repo.artifact("CONTRACT.md")
    if not p.is_file():
        return []

    text = p.read_text(encoding="utf-8")
    sections = re.split(r"(?=^#{2,3}\s+)", text, flags=re.MULTILINE)
    tokens = {
        tok.lower()
        for tok in re.findall(r"[a-zA-Z0-9_]{3,}", scope_text)
        if tok.lower() not in {"app", "templates", "scripts", "static", "models", "active", "the", "and"}
    }

    matched: list[str] = []
    total = 0
    for sec in sections:
        sec_low = sec.lower()
        is_core = "orchestration invariant" in sec_low or "mandatory" in sec_low
        if is_core or any(t in sec_low for t in tokens):
            chunk = sec.strip()
            if total + len(chunk) > max_chars and matched:
                break
            matched.append(chunk)
            total += len(chunk)
    return matched


def get_worker_scope(repo: CSCRepo, role: str) -> dict[str, Any]:
    """Return a Worker's scoped assignment and relevant invariants without full-repo bloat."""
    assignments = parse_delegation_table(repo)
    match = next((a for a in assignments if a["role"].lower() == role.lower()), None)
    if not match:
        available = [a["role"] for a in assignments]
        return {
            "found": False,
            "role": role,
            "available_roles": available,
        }

    invariants = extract_relevant_invariants(
        repo, f"{match['role']} {match['responsibility']} {match['scope']}"
    )
    return {
        "found": True,
        "assignment": match,
        "lock_status": verify_locks(repo),
        "relevant_invariants": invariants,
    }


def read_triumvirate_layer(
    repo: CSCRepo,
    layer: str,
    section_query: str | None = None,
    max_chars: int = 16000,
    full: bool = False,
) -> dict[str, Any]:
    """Read a governance layer with scoped defaults or explicit complete ingestion."""
    key = layer.lower().strip()
    if key not in TRIUMVIRATE_FILES:
        raise ValueError(f"Unknown layer '{layer}'. Choose one of: {list(TRIUMVIRATE_FILES)}")

    p = repo.artifact(TRIUMVIRATE_FILES[key])
    if not p.is_file():
        return {
            "found": False,
            "file": str(p),
            "complete": False,
            "truncated": False,
            "total_chars": 0,
        }

    text = p.read_text(encoding="utf-8")
    if section_query:
        q = section_query.lower()
        sections = re.split(r"(?=^#{1,3}\s+)", text, flags=re.MULTILINE)
        hits = [s.strip() for s in sections if q in s.lower()]
        content = "\n\n---\n\n".join(hits) if hits else f"No sections matching '{section_query}'."
    else:
        content = text

    total_chars = len(content)
    truncated = not full and total_chars > max_chars
    returned = content if full else content[:max_chars]
    return {
        "found": True,
        "file": TRIUMVIRATE_FILES[key],
        "sha256": file_sha256(p)[:12],
        "complete": not section_query and not truncated,
        "truncated": truncated,
        "total_chars": total_chars,
        "content": returned,
    }


def next_delta_id(deltalog_text: str) -> str:
    """Compute the next sequential `DELTA-NNN` identifier from `DELTALOG.md`."""
    nums = [int(m) for m in re.findall(r"\bDELTA-(\d+)\b", deltalog_text)]
    nxt = (max(nums) + 1) if nums else 1
    return f"DELTA-{nxt:03d}"


def _insert_delta_row(text: str, row: str) -> str:
    """Insert a delta row into the Proposal Queue table when one exists."""
    lines = text.splitlines(keepends=True)
    queue_header = next(
        (i for i, line in enumerate(lines) if line.strip() == "## Proposal Queue"),
        None,
    )
    if queue_header is not None:
        table_header = next(
            (
                i
                for i in range(queue_header + 1, len(lines))
                if not lines[i].startswith("## ")
                and re.match(r"^\s*\|\s*ID\s*\|", lines[i])
            ),
            None,
        )
        if table_header is not None and table_header + 1 < len(lines):
            separator = lines[table_header + 1]
            if re.match(r"^\s*\|(?:\s*:?-+:?\s*\|)+", separator):
                insert_at = table_header + 2
                while insert_at < len(lines) and lines[insert_at].lstrip().startswith("|"):
                    insert_at += 1

                if insert_at == table_header + 2:
                    next_content = insert_at
                    while next_content < len(lines) and not lines[next_content].strip():
                        next_content += 1
                    if next_content < len(lines) and re.search(
                        r"queue is empty|no proposals", lines[next_content], re.IGNORECASE
                    ):
                        del lines[next_content]

                lines.insert(insert_at, row)
                return "".join(lines)

    # Preserve compatibility with legacy logs that have no Proposal Queue table.
    if not text.endswith("\n"):
        text += "\n"
    return text + row


def propose_delta(repo: CSCRepo, proposed_change: str, rationale: str, proposer: str = "WORKER") -> dict[str, Any]:
    """Insert a structured PROPOSED row into the DELTALOG Proposal Queue."""
    blocked = _require_gate("propose_delta")
    if blocked is not None:
        return blocked

    p = repo.artifact("DELTALOG.md")
    if not p.is_file():
        raise FileNotFoundError(f"DELTALOG.md not found at {p}")

    text = p.read_text(encoding="utf-8")
    delta_id = next_delta_id(text)
    clean_change = proposed_change.replace("|", "\\|").replace("\n", " ").strip()
    clean_rationale = rationale.replace("|", "\\|").replace("\n", " ").strip()
    row = f"| `{delta_id}` | {clean_change} | {clean_rationale} | `PROPOSED` | `{proposer}` |\n"
    p.write_text(_insert_delta_row(text, row), encoding="utf-8")
    return {"delta_id": delta_id, "status": "PROPOSED", "deltalog": str(p)}


def submit_evidence(repo: CSCRepo, task_id: str, command: str, output: str, passed: bool = True) -> dict[str, Any]:
    """Persist reproducible Proof-of-Work evidence under `<repo>/evidence/`."""
    blocked = _require_gate("submit_evidence")
    if blocked is not None:
        return blocked
    no_pending = _require_pending_change("submit_evidence")
    if no_pending is not None:
        return no_pending

    ev_dir = repo.root / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^a-zA-Z0-9_.-]+", "_", task_id).strip("_") or "task"
    out_path = ev_dir / f"{safe_id}.json"

    payload = {
        "task_id": task_id,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "passed": passed,
        "command": command,
        "output": output,
    }
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return {"recorded": True, "path": str(out_path), "passed": passed}
