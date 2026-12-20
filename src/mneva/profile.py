"""profile.py — `mneva profile`: write your profile in a text editor.

Opens ~/.mneva/profile-template.md (the template `mneva setup` writes) and,
once the user has saved it, turns each `## ` section into one permanent
profile record. One record per section lets a short brief drop a whole
section instead of cutting one in half. A section still holding the
template's hint line counts as empty and is not imported.

Records made here carry source "profile-file#<heading>". A re-run updates a
changed section in place (same id), removes the record of a section that was
emptied, and never touches profile records from `capture`, `learn` or an AI
tool. The file stays the user's draft, so the next run opens what they wrote,
plus what changed in those records since they saved it (`mneva learn` updates
progress by itself): opening the old text would put it back on the next save.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from collections.abc import Iterator
from dataclasses import dataclass, replace
from pathlib import Path

import click

from mneva.brief import PROFILE_SCOPE
from mneva.indexer import Indexer
from mneva.paths import ensure_home
from mneva.setup import (
    PROFILE_TEMPLATE,
    PROFILE_TEMPLATE_NAME,
    PROFILE_TEMPLATE_ZH,
    profile_template,
)
from mneva.store import Record, forget_record, iter_records, make_record_id, write_record
from mneva.vault import mirror_if_configured

SOURCE_PREFIX = "profile-file#"
_HEADING = "## "


@dataclass(frozen=True)
class Section:
    heading: str
    text: str

    @property
    def body(self) -> str:
        return f"{_HEADING}{self.heading}\n{self.text}"


@dataclass
class ImportResult:
    added: int = 0
    updated: int = 0
    unchanged: int = 0
    removed: int = 0


def parse_sections(text: str) -> tuple[list[Section], str]:
    """Split Markdown into `## ` sections; also return any text above the first."""
    preamble: list[str] = []
    sections: list[tuple[str, list[str]]] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith(_HEADING):
            sections.append((line[len(_HEADING):].strip(), []))
        elif sections:
            sections[-1][1].append(line)
        else:
            preamble.append(line)
    parsed = [Section(heading, "\n".join(lines).strip()) for heading, lines in sections]
    return parsed, "\n".join(preamble).strip()


# Each template's hint under each heading, so an untouched section reads as
# empty whichever language the file was written in.
_HINTS = {
    s.heading: s.text
    for template in (PROFILE_TEMPLATE, PROFILE_TEMPLATE_ZH)
    for s in parse_sections(template)[0]
}


def _filled(sections: list[Section]) -> Iterator[tuple[int, Section]]:
    """(position, section) for each one the user wrote something in. A repeated
    heading is kept once per occurrence, numbered, so each still maps to its
    own record."""
    seen: dict[str, int] = {}
    for position, section in enumerate(sections):
        if not section.heading or not section.text or section.text == _HINTS.get(section.heading):
            continue
        seen[section.heading] = seen.get(section.heading, 0) + 1
        if seen[section.heading] > 1:
            section = replace(section, heading=f"{section.heading} ({seen[section.heading]})")
        yield position, section


def filled_sections(text: str) -> list[Section]:
    return [section for _, section in _filled(parse_sections(text)[0])]


def in_file_order(records: list[Record], home: Path) -> list[Record]:
    """*records* with the profile file's sections first, in the file's order.

    Record ids are hashes, so the store's own order is random. Records the
    file does not hold (learned, captured) follow in their old order.
    """
    try:
        text = (home / PROFILE_TEMPLATE_NAME).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError):
        return records
    rank = {SOURCE_PREFIX + s.heading: i for i, s in enumerate(filled_sections(text))}
    return sorted(records, key=lambda r: rank.get(r.source or "", len(rank)))


def refresh_draft(path: Path, home: Path) -> int:
    """Copy sections whose record changed after *path* was saved into it; return how many.

    A draft saved later than the record wins: the user may have stopped the
    command before the import. The replaced file is kept next to it as .bak.
    """
    saved = path.stat().st_mtime
    changed = {
        r.source: r.body
        for r in iter_records(home=home)
        if r.scope == PROFILE_SCOPE and r.source and r.source.startswith(SOURCE_PREFIX)
        and (home / "store" / f"{r.id}.md").stat().st_mtime > saved
    }
    text = path.read_text(encoding="utf-8-sig")
    # The text above the first heading, then each section as it stands in the
    # file: only the changed ones are replaced, the rest keeps its spacing.
    chunks = re.split(rf"^(?={_HEADING})", text, flags=re.M)
    count = 0
    for position, section in _filled(parse_sections(text)[0]):
        body = changed.get(SOURCE_PREFIX + section.heading)
        if body is not None and body != section.body:
            old = chunks[position + 1]
            chunks[position + 1] = body.rstrip() + old[len(old.rstrip()):]
            count += 1
    if count:
        shutil.copy2(path, path.with_name(f"{path.name}.bak"))
        path.write_text("".join(chunks), encoding="utf-8")
    return count


def import_sections(sections: list[Section], home: Path) -> ImportResult:
    """Make the file's records match *sections*; other profile records stay."""
    profile = [r for r in iter_records(home=home) if r.scope == PROFILE_SCOPE]
    mine = {r.source: r for r in profile if r.source and r.source.startswith(SOURCE_PREFIX)}
    others = {r.body.strip() for r in profile if r.source not in mine}
    result = ImportResult()
    with Indexer(home / "mneva.sqlite") as idx:
        for section in sections:
            key = SOURCE_PREFIX + section.heading
            old = mine.pop(key, None)
            if old is not None and old.body == section.body:
                result.unchanged += 1
                continue
            if old is not None:
                # Same id: the brief, the index and the vault all key on it.
                record = replace(old, body=section.body)
                write_record(record, home=home, overwrite=True)
                result.updated += 1
            elif section.body in others:
                # Already saved some other way, for example by an AI tool
                # following the old setup instructions.
                result.unchanged += 1
                continue
            else:
                record = Record(
                    id=make_record_id(PROFILE_SCOPE, section.body),
                    scope=PROFILE_SCOPE,
                    lifespan="permanent",
                    tool="mneva-profile",
                    body=section.body,
                    source=key,
                )
                write_record(record, home=home)
                result.added += 1
            idx.add(record)
            mirror_if_configured(record, home)
        for stale in mine.values():
            forget_record(stale.id, home=home)
            idx.remove(stale.id)
            result.removed += 1
    return result


def import_from_browser(markdown: str, home: Path | None = None) -> dict[str, object]:
    """Turn the profile a user wrote in the browser extension into records.

    Only into an empty profile: the two copies are never merged, so a click
    in the extension can never overwrite what the user has here. The text
    also becomes the draft `mneva profile` opens, which keeps the sections in
    the order the user wrote them.
    """
    resolved = home if home is not None else ensure_home()
    sections = filled_sections(markdown)
    if not sections:
        return {"ok": False, "error": "bad_request", "message": "The profile to import is empty."}
    draft = resolved / PROFILE_TEMPLATE_NAME
    try:
        drafted = draft.is_file() and bool(filled_sections(draft.read_text(encoding="utf-8-sig")))
    except (OSError, UnicodeDecodeError):
        drafted = True
    if drafted or any(r.scope == PROFILE_SCOPE for r in iter_records(home=resolved)):
        return {"ok": False, "error": "not_empty", "message": "mneva already has a profile; nothing was changed."}
    draft.write_text(markdown, encoding="utf-8")
    return {"ok": True, "added": import_sections(sections, resolved).added}


def _launch(path: Path) -> None:
    """Open *path* in a plain text editor without waiting for it."""
    if sys.platform == "win32":
        # Not the .md file association: many PCs have none, or an app that
        # cannot save. Notepad is always there.
        subprocess.Popen(["notepad.exe", str(path)])  # noqa: S603, S607
    elif sys.platform == "darwin":
        subprocess.Popen(["open", "-t", str(path)])  # noqa: S603, S607
    else:
        click.launch(str(path))


def _edit(path: Path) -> None:
    """Let the user edit *path*; return once they say they have saved it."""
    if os.environ.get("VISUAL") or os.environ.get("EDITOR"):
        # A terminal editor blocks until it exits, so no prompt is needed.
        click.edit(filename=str(path))
        return
    # Waiting on the editor process is not reliable: Windows 11 Notepad and
    # most GUI editors hand the file to a running window and exit at once.
    click.echo(f"Opening {path}")
    try:
        _launch(path)
    except OSError:
        click.echo("Could not open an editor. Open that file in any text editor.")
    click.prompt(
        "Fill in each section, save the file, then press Enter here",
        default="",
        show_default=False,
    )


@click.command("profile")
def profile_command() -> None:
    """Write your profile in a text editor and save it into mneva."""
    home = ensure_home()
    path = home / PROFILE_TEMPLATE_NAME
    if not path.exists():
        path.write_text(profile_template(), encoding="utf-8")
    elif count := refresh_draft(path, home):
        click.echo(f"Updated {count} section(s) in the file with what changed in your profile since you saved it.")
    _edit(path)
    # utf-8-sig: Notepad may save with a byte order mark.
    text = path.read_text(encoding="utf-8-sig")
    if parse_sections(text)[1]:
        click.echo("Text above the first '## ' heading was not imported.")
    sections = filled_sections(text)
    result = import_sections(sections, home)
    if not sections and not result.removed:
        click.echo("Nothing to import yet: write under at least one heading and save.")
        return
    click.echo(
        f"Profile saved: added {result.added}, updated {result.updated}, "
        f"unchanged {result.unchanged}, removed {result.removed}."
    )
    click.echo("Run `mneva brief` to see what your AI tools will get.")
