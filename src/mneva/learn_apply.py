"""learn_apply.py: write learned edits to the profile, by themselves when safe, with undo.

Ordinary users do not open a review list, so a profile that waits for them
stops updating (2026-12-09 decision). An edit changes one passage (``update``),
adds lines to a section (``append``), or adds or removes a whole section; the
rest of a section stays as it was, character for character, because code puts
the passage in and not the model. An edit applies by itself only when:

1. it leaves what the user wrote alone, except for progress: in a section they
   wrote or edited, it may add lines or replace one short passage that says
   where things stand now (2026-12-13 decision). Whether a passage is progress
   is the model's call, which code cannot verify, so code bounds what a wrong
   call can do: no long passage, none that states a rule, no deletion;
2. every fact behind it has user quotes on at least two different days
   (learn_evidence.py);
3. the text it puts in passes the never-list, checked here in code and not only
   in the prompt;
4. the profile still fits a chat with it;
5. it is not a ``remove``;
6. every name and number it puts in is already in the section or in a quote
   behind it, so the model cannot add a detail of its own.

Anything else stays a proposal. Each auto-apply first copies the files it will
change to ``snapshots/<run>/``; ``undo`` restores them unless the user has
edited a file since, and the facts behind it never apply by themselves again.
Spec: .claude/specs/p1-web-users.spec.md, "Auto-apply with undo".
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from mneva.brief import PROFILE_SCOPE
from mneva.indexer import Indexer
from mneva.store import (
    Record,
    forget_record,
    iter_records,
    make_record_id,
    read_record,
    write_record,
)
from mneva.vault import mirror_if_configured

# Bookkeeping, not memory: {"written": {id: body hash}, "undone_facts": [...]}.
WRITTEN_FILE = "learn-written.json"
SNAPSHOT_DIR = "snapshots"
KEEP_SNAPSHOTS = 20
LEARN_SOURCE = "mneva learn"
MIN_DAYS = 2
# The brief packs whole sections into 4,000 characters, header included, and
# leaves out what does not fit. Growing past that would drop a section from
# every chat, so automatic edits stop short of it.
PROFILE_LIMIT_CHARS = 3600
# A longer passage in the user's own section says more than where things stand.
MAX_PROGRESS_CHARS = 200
_RULE_WORDS = re.compile(
    r"规则|必须|务必|不要|不得|不许|禁止|\b(rules?|always|never|must|do not|don't)\b", re.I)
# Latin and full-width . ! ? and line ends. Not semicolons: rules are often
# listed after one "Rules:" with semicolons between them.
_SENTENCE_END = re.compile(r"[\u3002\uff01\uff1f!?\n]|\.(?=\s)")

# Candidates for gate 6. On 12/17 an update said "公测 (Vercel)" though the
# fact it cited never mentioned Vercel; only an uncited one-day fact did.
# Chinese cannot be split into words reliably in code, so the gate checks what
# can be: Latin names (capitalised, or with a capital or digit inside) and
# numbers of two or more digits. Plain lowercase words are not details.
_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9+#]*(?:[.-][A-Za-z0-9+#]+)*")
# Where a capitalised plain word is just the first word of a sentence.
_LINE_START = re.compile(r"\s*(?:[-*+>]|\d+[.)])?\s*")
_AFTER_SENTENCE = re.compile(r"[.!?]\s+$")


def unquoted_detail(text: str, known: str) -> str | None:
    """The first name or number in *text* that *known* does not contain, or None."""
    haystack = known.casefold()
    for match in _TOKEN.finditer(text):
        token = match.group()
        inner_capital = any(c.isupper() for c in token[1:])
        if len(token) < 2 or not (token[0].isupper() or inner_capital or any(c.isdigit() for c in token)):
            continue
        line = text[text.rfind("\n", 0, match.start()) + 1 : match.start()]
        plain_word = token[0].isupper() and not inner_capital and token.isalpha()
        if plain_word and (_LINE_START.fullmatch(line) or _AFTER_SENTENCE.search(line)):
            continue
        if token.casefold() not in haystack:
            return token
    return None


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
    op: str  # update, append, add or remove
    id: str | None
    body: str | None  # the text the edit puts in
    reason: str
    # Ids of the evidence facts behind it (learn_evidence.Ledger). Defaults keep
    # proposals saved before auto-apply readable.
    facts: list[str] = field(default_factory=list)
    # Why it was not applied by itself; empty for edits that were.
    hold: str = ""
    # update: the passage *body* replaces. Empty in proposals saved by 0.11.x,
    # where body is the whole section; those only apply when the user accepts.
    old: str = ""
    # update: the model says *old* is progress, not a rule or who the user is.
    status: bool = False


def _headings(body: str) -> int:
    return sum(line.startswith("## ") for line in body.splitlines())


def edited_body(edit: Edit, body: str) -> str | None:
    """*body* with an update or append in it, or None when the edit does not fit it."""
    if edit.op == "append":
        new = f"{body.rstrip()}\n{edit.body}"
    elif not edit.old:
        return edit.body
    elif body.count(edit.old) == 1:
        new = body.replace(edit.old, edit.body or "")
    else:
        return None
    # One `## ` heading per section is how `mneva profile` tells them apart.
    return new if _headings(new) == _headings(body) else None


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
        "undone_facts": list(book.get("undone_facts") or []),
    }


def _save_book(home: Path, book: dict[str, Any]) -> None:
    (home / WRITTEN_FILE).write_text(json.dumps(book, ensure_ascii=False, indent=1), encoding="utf-8")


def _is_learned(record: Record, book: dict[str, Any]) -> bool:
    """Whether mneva wrote this section and nobody edited it since."""
    return record.source == LEARN_SOURCE and book["written"].get(record.id) == body_hash(record.body)


def _store_path(home: Path, record_id: str) -> Path:
    return home / "store" / f"{record_id}.md"


def _write(edit: Edit, home: Path, idx: Indexer, book: dict[str, Any]) -> tuple[str, str | None]:
    """Apply one edit; returns (line for the user, id of the record written or None)."""
    learned = True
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
            current = read_record(edit.id, home=home)
        except FileNotFoundError:
            return f"skipped {edit.id}: no longer exists", None
        body = edited_body(edit, current.body)
        if body is None:
            return f"skipped {edit.id}: the text to change is no longer there", None
        learned = _is_learned(current, book)
        # Same id: the brief, the index and the vault all key on it.
        record = replace(current, body=body)
        write_record(record, home=home, overwrite=True)
    if learned:
        # Only then: a section the user wrote or edited stays theirs. Hash what a
        # later read returns, not the body written: the frontmatter round trip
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


def _profile_chars(home: Path) -> int:
    return sum(len(r.body.strip()) for r in iter_records(home=home)
               if r.scope == PROFILE_SCOPE and r.lifespan == "permanent")


def _growth(edit: Edit) -> int:
    return len(edit.body or "") - len(edit.old)


def _sentences_around(passage: str, body: str) -> str:
    """*passage* grown to whole sentences of *body*, so half a rule still reads as one."""
    start = body.find(passage)
    end = start + len(passage)
    before = [m.end() for m in _SENTENCE_END.finditer(body) if m.end() <= start]
    after = [m.start() for m in _SENTENCE_END.finditer(body) if m.start() >= end]
    return body[before[-1] if before else 0 : after[0] if after else len(body)]


def _hold_own_words(edit: Edit, body: str) -> str:
    """Why an update to a passage the user wrote has to ask first; empty for plain progress."""
    if not edit.status or not edit.old:
        return "you wrote this part, and it is not just progress"
    if not (edit.body or "").strip():
        return "it would delete something you wrote"
    if _RULE_WORDS.search(_sentences_around(edit.old, body)):
        return "the text it replaces is part of a rule"
    if len(edit.old) > MAX_PROGRESS_CHARS:
        return "it would replace a long passage you wrote"
    return ""


def hold_reason(edit: Edit, home: Path, book: dict[str, Any], fact_days: Mapping[str, int], room: int,
                fact_quotes: Mapping[str, Sequence[str]] | None = None) -> str:
    """Why *edit* may not apply by itself; empty when every gate passes.

    *room* is how many characters the profile may still grow by. *fact_quotes*
    holds the user's quotes per fact; None skips gate 6 (tests of other gates).
    """
    if edit.op == "remove":
        return "it would remove a section"
    section = ""
    if edit.op in ("update", "append"):
        try:
            current = read_record(edit.id or "", home=home)
        except FileNotFoundError:
            return "the section no longer exists"
        section = current.body
        if edit.op == "update" and not _is_learned(current, book) and (why := _hold_own_words(edit, current.body)):
            return why
    if not edit.facts:
        return "no quote of yours backs it"
    if any(f in book["undone_facts"] for f in edit.facts):
        return "you undid a change based on the same facts"
    if any(fact_days.get(f, 0) < MIN_DAYS for f in edit.facts):
        return f"a fact behind it was seen on one day only (needs {MIN_DAYS})"
    hit = never_hit(edit.body or "")
    if hit:
        return f"it mentions {hit} (never-list)"
    if fact_quotes is not None:
        quotes = "\n".join(q for f in edit.facts for q in fact_quotes.get(f, ()))
        detail = unquoted_detail(edit.body or "", f"{section}\n{quotes}")
        if detail:
            return f'it adds "{detail}", which no quote of yours behind it says'
    if _growth(edit) > max(room, 0):
        return "there is no room left in the profile"
    return ""


def _run_id() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def auto_apply(edits: list[Edit], home: Path, fact_days: Mapping[str, int], *,
               fact_quotes: Mapping[str, Sequence[str]] | None = None) -> tuple[list[Edit], list[Edit]]:
    """Apply the edits that pass every gate, after a snapshot; returns (applied, held)."""
    book = _load_book(home)
    applied: list[Edit] = []
    held: list[Edit] = []
    room = PROFILE_LIMIT_CHARS - _profile_chars(home)
    for edit in edits:
        why = hold_reason(edit, home, book, fact_days, room, fact_quotes)
        if not why:
            room -= _growth(edit)
        (held if why else applied).append(replace(edit, hold=why))
    if not applied:
        return [], held

    snapshot = home / SNAPSHOT_DIR / _run_id()
    snapshot.mkdir(parents=True)
    files: dict[str, dict[str, Any]] = {}
    for edit in applied:
        if edit.op != "add" and edit.id:
            shutil.copy2(_store_path(home, edit.id), snapshot / f"{edit.id}.md")
    written: list[dict[str, Any]] = []
    try:
        with Indexer(home / "mneva.sqlite") as idx:
            for edit in applied:
                line, rid = _write(edit, home, idx, book)
                if rid is not None:
                    files[rid] = {"existed": edit.op != "add", "learned": _is_learned(read_record(rid, home=home), book),
                                  "after": _file_hash(_store_path(home, rid))}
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
                        # copyfile, not copy2: the file is newer than the user's
                        # profile draft again, so `mneva profile` picks it up.
                        shutil.copyfile(run / f"{rid}.md", path)
                        record = read_record(rid, home=home)
                        idx.add(record)
                        mirror_if_configured(record, home)
                        if entry.get("learned", True):  # 0.11.x changed no other kind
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
