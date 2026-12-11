"""learn_apply.py: write learned edits to the profile, by themselves when safe, with undo.

Ordinary users do not open a review list, so a profile that waits for them
stops updating (2026-12-09 decision). An edit applies by itself only when:

1. it adds a section, or updates a section mneva learned (``source: mneva
   learn``) whose body still matches the hash stored when learn last wrote it.
   A section the user wrote or edited is never replaced by itself: an update
   replaces the whole body and would overwrite their words;
2. every fact behind it has user quotes on at least two different days
   (learn_evidence.py);
3. its text passes the never-list, checked here in code and not only in the
   prompt;
4. it is not a ``remove``.

Anything else stays a proposal. Each auto-apply first copies the files it will
change to ``snapshots/<run>/``; ``undo`` restores them unless the user has
edited a file since, and the edits it undid never apply by themselves again.
Spec: .claude/specs/p1-web-users.spec.md, "Auto-apply with undo".
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mneva.brief import PROFILE_SCOPE
from mneva.indexer import Indexer
from mneva.store import Record, forget_record, make_record_id, read_record, write_record
from mneva.vault import mirror_if_configured

# Bookkeeping, not memory: {"written": {id: body hash}, "undone_records": [...], "undone_facts": [...]}.
WRITTEN_FILE = "learn-written.json"
SNAPSHOT_DIR = "snapshots"
KEEP_SNAPSHOTS = 20
LEARN_SOURCE = "mneva learn"
MIN_DAYS = 2

# What the prompt already forbids, checked again on the final text. A hit only
# keeps the edit as a proposal, so the list errs wide. "Other people" cannot be
# caught reliably in code; the prompt and the quote check carry that one.
_NEVER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("a password or key", re.compile(
        r"sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{30,}"
        r"|PRIVATE KEY|password|passwd|passcode|api[ _-]?key|secret key|密码|口令|密钥", re.I)),
    ("health", re.compile(
        r"diagnos|illness|disease|therapy|therapist|medication|antidepress|depression|pregnan|cancer|surgery"
        r"|生病|疾病|病情|病史|诊断|医院|吃药|药物|抑郁|焦虑症|怀孕|癌|手术|心理咨询", re.I)),
    ("money", re.compile(
        r"salary|savings|\bdebt\b|\bloan\b|mortgage|net worth|bank account|credit card|tax return"
        r"|工资|薪水|月薪|年薪|存款|贷款|房贷|负债|欠款|银行卡|信用卡|报税", re.I)),
    ("legal matters", re.compile(
        r"\bvisa\b|immigration|green card|H-?1B|lawsuit|attorney|lawyer|divorce|arrest|court case"
        r"|签证|移民|绿卡|诉讼|起诉|律师|离婚|官司|被捕", re.I)),
    ("other people", re.compile(
        r"my (wife|husband|girlfriend|boyfriend|son|daughter|mother|father|mom|dad)\b"
        r"|我(的)?(老婆|妻子|老公|丈夫|女朋友|男朋友|儿子|女儿|妈妈|爸爸)", re.I)),
)


@dataclass(frozen=True, slots=True)
class Edit:
    op: str
    id: str | None
    body: str | None
    reason: str
    # Ids of the evidence facts behind it (learn_evidence.Ledger). Defaults keep
    # proposals saved before auto-apply readable.
    facts: list[str] = field(default_factory=list)
    # Why it was not applied by itself; empty for edits that were.
    hold: str = ""


def body_hash(body: str) -> str:
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def _file_hash(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except FileNotFoundError:
        return None


def never_hit(text: str) -> str | None:
    """The never-list category *text* touches, or None."""
    for name, pattern in _NEVER_PATTERNS:
        if pattern.search(text):
            return name
    return None


def _load_book(home: Path) -> dict[str, Any]:
    try:
        raw = json.loads((home / WRITTEN_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raw = None
    book = raw if isinstance(raw, dict) else {}
    return {
        "written": book.get("written") if isinstance(book.get("written"), dict) else {},
        "undone_records": list(book.get("undone_records") or []),
        "undone_facts": list(book.get("undone_facts") or []),
    }


def _save_book(home: Path, book: dict[str, Any]) -> None:
    (home / WRITTEN_FILE).write_text(json.dumps(book, ensure_ascii=False, indent=1), encoding="utf-8")


def _store_path(home: Path, record_id: str) -> Path:
    return home / "store" / f"{record_id}.md"


def _write(edit: Edit, home: Path, idx: Indexer, book: dict[str, Any]) -> tuple[str, str | None]:
    """Apply one edit; returns (line for the user, id of the record written or None)."""
    if edit.op == "add" and edit.body:
        record = Record(
            id=make_record_id(PROFILE_SCOPE, edit.body),
            scope=PROFILE_SCOPE,
            lifespan="permanent",
            tool="mneva-learn",
            body=edit.body,
            source=LEARN_SOURCE,
        )
        try:
            write_record(record, home=home)
        except FileExistsError:
            return "skipped: a section with the same id already exists", None
    elif edit.id is None:
        return "skipped: no section", None
    elif edit.op == "remove":
        forget_record(edit.id, home=home)
        idx.remove(edit.id)
        book["written"].pop(edit.id, None)
        return f"removed {edit.id}", None
    else:
        try:
            # Same id: the brief, the index and the vault all key on it.
            record = replace(read_record(edit.id, home=home), body=edit.body or "")
        except FileNotFoundError:
            return f"skipped {edit.id}: no longer exists", None
        write_record(record, home=home, overwrite=True)
    # Hash what a later read returns, not edit.body: the frontmatter round trip
    # may change the whitespace.
    book["written"][record.id] = body_hash(read_record(record.id, home=home).body)
    idx.add(record)
    mirror_if_configured(record, home)
    return f"{'added' if edit.op == 'add' else 'updated'} {record.id}", record.id


def apply_edits(edits: list[Edit], home: Path) -> list[str]:
    """Write edits the user accepted through the normal store path; one line per edit."""
    book = _load_book(home)
    with Indexer(home / "mneva.sqlite") as idx:
        done = [_write(edit, home, idx, book)[0] for edit in edits]
    _save_book(home, book)
    return done


def hold_reason(edit: Edit, home: Path, book: dict[str, Any], fact_days: Mapping[str, int]) -> str:
    """Why *edit* may not apply by itself; empty when every gate passes."""
    if edit.op == "remove":
        return "it would remove a section"
    if edit.op == "update":
        try:
            current = read_record(edit.id or "", home=home)
        except FileNotFoundError:
            return "the section no longer exists"
        if current.source != LEARN_SOURCE:
            return "you wrote this section"
        if book["written"].get(current.id) != body_hash(current.body):
            return "the section was edited since mneva wrote it"
        if current.id in book["undone_records"]:
            return "you undid a change to this section"
    if not edit.facts:
        return "no quote of yours backs it"
    if any(f in book["undone_facts"] for f in edit.facts):
        return "you undid a change based on the same facts"
    if any(fact_days.get(f, 0) < MIN_DAYS for f in edit.facts):
        return f"a fact behind it was seen on one day only (needs {MIN_DAYS})"
    hit = never_hit(edit.body or "")
    if hit:
        return f"it mentions {hit} (never-list)"
    return ""


def _run_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def auto_apply(edits: list[Edit], home: Path, fact_days: Mapping[str, int]) -> tuple[list[Edit], list[Edit]]:
    """Apply the edits that pass every gate, after a snapshot; returns (applied, held)."""
    book = _load_book(home)
    applied: list[Edit] = []
    held: list[Edit] = []
    for edit in edits:
        why = hold_reason(edit, home, book, fact_days)
        (held if why else applied).append(replace(edit, hold=why))
    if not applied:
        return [], held

    snapshot = home / SNAPSHOT_DIR / _run_id()
    snapshot.mkdir(parents=True)
    files: dict[str, dict[str, Any]] = {}
    for edit in applied:
        if edit.op == "update" and edit.id:
            shutil.copy2(_store_path(home, edit.id), snapshot / f"{edit.id}.md")
    written: list[dict[str, Any]] = []
    try:
        with Indexer(home / "mneva.sqlite") as idx:
            for edit in applied:
                line, rid = _write(edit, home, idx, book)
                if rid is not None:
                    files[rid] = {"existed": edit.op == "update", "after": _file_hash(_store_path(home, rid))}
                written.append({**asdict(edit), "record": rid, "line": line})
    finally:
        # Even when a write fails partway, what did reach the store stays undoable.
        manifest = {"run": snapshot.name, "created": datetime.now(UTC).isoformat(), "edits": written,
                    "files": files, "undone": False}
        (snapshot / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        _save_book(home, book)
    applied = [e for e, w in zip(applied, written, strict=False) if w["record"] is not None]

    runs = sorted(p for p in (home / SNAPSHOT_DIR).iterdir() if p.is_dir())
    for old in runs[:-KEEP_SNAPSHOTS]:
        shutil.rmtree(old, ignore_errors=True)
    return applied, held


def _manifest(run: Path) -> dict[str, Any] | None:
    try:
        value = json.loads((run / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def last_update(home: Path) -> dict[str, Any] | None:
    """The newest automatic update not undone yet, as its manifest."""
    root = home / SNAPSHOT_DIR
    if not root.is_dir():
        return None
    for run in sorted((p for p in root.iterdir() if p.is_dir()), reverse=True):
        manifest = _manifest(run)
        if manifest is not None and not manifest.get("undone"):
            return manifest
    return None


def undo(home: Path) -> list[str]:
    """Roll back the newest automatic update; one line per file."""
    manifest = last_update(home)
    if manifest is None:
        return ["Nothing to undo."]
    run = home / SNAPSHOT_DIR / manifest["run"]
    book = _load_book(home)
    lines: list[str] = []
    # Marked first: the user asked to undo this run, so none of it applies by
    # itself again, whatever happens to each file below.
    for rid in manifest.get("files", {}):
        if rid not in book["undone_records"]:
            book["undone_records"].append(rid)
    for edit in manifest.get("edits", []):
        for fid in edit.get("facts") or []:
            if fid not in book["undone_facts"]:
                book["undone_facts"].append(fid)
    try:
        with Indexer(home / "mneva.sqlite") as idx:
            for rid, entry in manifest.get("files", {}).items():
                path = _store_path(home, rid)
                if _file_hash(path) != entry.get("after"):
                    lines.append(f"left {rid} alone: it changed after the update")
                    continue
                try:
                    if entry.get("existed"):
                        shutil.copy2(run / f"{rid}.md", path)
                        record = read_record(rid, home=home)
                        idx.add(record)
                        mirror_if_configured(record, home)
                        book["written"][rid] = body_hash(record.body)
                        lines.append(f"restored {rid}")
                    else:
                        forget_record(rid, home=home)
                        idx.remove(rid)
                        book["written"].pop(rid, None)
                        lines.append(f"removed {rid}, which the update added")
                except OSError as exc:
                    lines.append(f"could not restore {rid}: {exc}")
    finally:
        # A file restored before a failure must not be offered for undo again:
        # its hash no longer matches and it would read as "changed after".
        manifest["undone"] = True
        (run / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        _save_book(home, book)
    return lines
