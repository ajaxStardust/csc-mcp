"""Core CSC 2.0 repository discovery, lock verification, scoping, and delta logging."""

from __future__ import annotations

import hashlib
import json
import re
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
LOCKED_CANDIDATES = ("CONTRACT.md", "WHY.md", "QUICKSTART.md", "ASSETS.md", "FUTURE.md", "DELEGATION.md")
LOCKS_FILENAME = ".csc-locks.json"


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


def read_triumvirate_layer(repo: CSCRepo, layer: str, section_query: str | None = None, max_chars: int = 16000) -> dict[str, Any]:
    """Read a governance layer (`contract`, `why`, `quickstart`, `assets`, or `future`), optionally filtered by heading/keyword."""
    key = layer.lower().strip()
    if key not in TRIUMVIRATE_FILES:
        raise ValueError(f"Unknown layer '{layer}'. Choose one of: {list(TRIUMVIRATE_FILES)}")

    p = repo.artifact(TRIUMVIRATE_FILES[key])
    if not p.is_file():
        return {"found": False, "file": str(p)}

    text = p.read_text(encoding="utf-8")
    if section_query:
        q = section_query.lower()
        sections = re.split(r"(?=^#{1,3}\s+)", text, flags=re.MULTILINE)
        hits = [s.strip() for s in sections if q in s.lower()]
        content = "\n\n---\n\n".join(hits) if hits else f"No sections matching '{section_query}'."
    else:
        content = text

    truncated = len(content) > max_chars
    return {
        "found": True,
        "file": TRIUMVIRATE_FILES[key],
        "sha256": file_sha256(p)[:12],
        "truncated": truncated,
        "content": content[:max_chars],
    }


def next_delta_id(deltalog_text: str) -> str:
    """Compute the next sequential `DELTA-NNN` identifier from `DELTALOG.md`."""
    nums = [int(m) for m in re.findall(r"\bDELTA-(\d+)\b", deltalog_text)]
    nxt = (max(nums) + 1) if nums else 1
    return f"DELTA-{nxt:03d}"


def propose_delta(repo: CSCRepo, proposed_change: str, rationale: str, proposer: str = "WORKER") -> dict[str, Any]:
    """Append a structured `PROPOSED` row to `DELTALOG.md`."""
    p = repo.artifact("DELTALOG.md")
    if not p.is_file():
        raise FileNotFoundError(f"DELTALOG.md not found at {p}")

    text = p.read_text(encoding="utf-8")
    delta_id = next_delta_id(text)
    clean_change = proposed_change.replace("|", "\\|").replace("\n", " ").strip()
    clean_rationale = rationale.replace("|", "\\|").replace("\n", " ").strip()
    row = f"| `{delta_id}` | {clean_change} | {clean_rationale} | `PROPOSED` | `{proposer}` |\n"

    if not text.endswith("\n"):
        text += "\n"
    p.write_text(text + row, encoding="utf-8")
    return {"delta_id": delta_id, "status": "PROPOSED", "deltalog": str(p)}


def submit_evidence(repo: CSCRepo, task_id: str, command: str, output: str, passed: bool = True) -> dict[str, Any]:
    """Persist reproducible Proof-of-Work evidence under `<repo>/evidence/`."""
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
