"""learn.py: keep the profile current from what the user typed into their AI tools.

``mneva learn`` reads new prompts from local Claude Code and Codex history
(``history.py``), extracts facts about the user chunk by chunk on a cheaper
model, each with the user's own words as quotes (``learn_evidence.py``), then
asks a stronger model for edits to the existing profile records. In the default
``auto`` mode, edits that pass every gate in ``learn_apply.py`` apply by
themselves with a snapshot that ``mneva learn --undo`` rolls back; the rest are
saved as a proposal for the user to accept. In ``review`` mode every edit waits
for acceptance. Specs: .claude/specs/p1-history-import.spec.md, and
p1-web-users.spec.md ("Auto-apply with undo", 2026-12-09).
"""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import click

from mneva import history
from mneva.brief import PROFILE_SCOPE
from mneva.config import Config, ConfigError, generate_token, load_config, save_config
from mneva.distill import chunk_text
from mneva.learn_apply import PROFILE_LIMIT_CHARS, Edit, apply_edits, auto_apply, edited_body, undo
from mneva.learn_evidence import Ledger
from mneva.paths import ensure_home
from mneva.providers import Provider, ProviderError, get_provider
from mneva.store import Record, iter_records, read_record

__all__ = ["Edit", "apply_edits"]  # re-exported: callers and tests import them from here

# Bookkeeping, not memory: deleting either file loses no record.
STATE_FILE = "learn-state.json"
PROPOSAL_FILE = "learn-proposal.json"

EXTRACT_MODEL = "sonnet"  # many calls over raw prompts
MERGE_MODEL = "opus"  # one call that decides what the profile says
_CHUNK_CHARS = 40_000
_MAX_TOKENS = 8000
PROFILE_MARKER = "=== PROFILE ==="
MODES = ("auto", "review")
# Both steps carry this: the profile is inserted into every chat, in every
# tool, so what one step lets through the other must still stop.
_NEVER = (
    "Never include passwords, keys, health, money, immigration or other legal matters, or anything about other "
    "people: no names of family, friends, coworkers or a client's staff; say \"a client\" or \"the product lead\"."
)

_EXTRACT_PROMPT = """Below are prompts one person typed into AI tools, oldest first, each with its date and tool.
Extract durable facts about this person that would help any AI assistant work with them: who they are (role,
background, languages), how they want AI to work with them (style, format, rules they keep repeating), the tools
and services they use, their projects and each project's current state, their priorities and decisions.

Rules:
- Only facts the prompts support. Do not guess.
- One sentence per fact, in the language the person writes in.
- Every fact carries "quotes": one to three short pieces of the person's own words from the prompts that show it,
  copied character for character (at least a few words each). A fact you cannot quote is not a fact.
- If a fact says the same as one under KNOWN FACTS, set "same_as" to that id, else null.
- Skip one-off task details, code and error messages.
- {never}
- A preference repeated many times is one fact.
- At most 40 facts.

Answer with JSON only: {{"facts": [{{"fact": "...", "quotes": ["..."], "same_as": "F12" | null}}, ...]}}

=== KNOWN FACTS ===
{known}

=== PROMPTS ===
"""

_MERGE_PROMPT = """You maintain one person's profile: a few Markdown sections inserted at the start of their AI chats.
Below are the current sections, each with its id, and facts learned from what the person typed, oldest first.

Propose small edits so the profile is accurate as of the newest fact:
- "update" replaces one passage of a section. "old" is the shortest passage that is out of date, copied from the
  section character for character, and it must appear there exactly once; "new" is what takes its place. Everything
  around it stays as it is, so never reword, shorten or repeat text that is still true.
- "append" puts "new", one line in the style of the lines above it, at the end of a section that misses something
  important.
- "add" a whole section only for a kind of information no section covers.
- "remove" a section only if all of it is obsolete.
One change per edit. Make separate edits for separate changes, also inside one section.
Set "status" to true on an update only when "old" does nothing but say where things stand now and goes stale by itself:
a project's current phase or next step, the order of this month's priorities, the month a list is for. It is false for
a rule, a preference, a project's name or goal, who the person is, and anything else. When a line holds both, take
only the progress part as "old".

Newer facts win over older ones and over the current text. Finished or abandoned work leaves "what I am doing".
Each project there gets one short entry: its goal, current phase and next milestone. No individual tasks, tickets
or UI changes; they are stale within a week.
A rule that applies to one project or client goes inside that project's entry, never into a general section.
A request or permission for one task is not a standing rule: only what the person states as how they always want it is.
{never} Take such details out if the current text has them.
Keep the person's language, voice and heading style. Add nothing the facts do not support. Leave out what needs no
change. The profile has {chars} of {limit} characters: keep each "new" about as short as its "old".

Every edit lists in "facts" the ids of the facts it relies on, and only those. Do not mix a fact seen on one day with
others in the same edit.

Answer with JSON only:
{{"edits": [{{"op": "update" | "append" | "add" | "remove", "id": "<section id, except for add>",
"old": "<for update>", "new": "<the text to put in; for add, the whole section with its ## heading>",
"status": true | false, "reason": "<one short line in the person's language>", "facts": ["F3", ...]}}]}}

"""


def make_providers(backend: str, *, allow_api_key: bool = True) -> tuple[Provider, Provider]:
    """(extractor, merger). Claude Code needs no key; the others read theirs from the env."""
    if backend == "claude-code":
        from mneva.providers.claude_cli import ClaudeCliProvider

        return (
            ClaudeCliProvider(model=EXTRACT_MODEL, allow_api_key=allow_api_key),
            ClaudeCliProvider(model=MERGE_MODEL, allow_api_key=allow_api_key),
        )
    provider = get_provider(backend)
    return provider, provider


def _json_object(raw: str) -> dict[str, Any]:
    start, end = raw.find("{"), raw.rfind("}")
    try:
        value = json.loads(raw[start : end + 1]) if start >= 0 else None
    except ValueError:
        value = None
    if not isinstance(value, dict):
        raise ProviderError(f"model did not answer with JSON: {raw[:200]!r}")
    return value


def extract_facts(
    provider: Provider, prompts: list[history.Prompt], *, ledger: Ledger, progress: Any = None
) -> list[str]:
    """Add the facts the user's own words back to *ledger*; returns their ids, once each.

    Each chunk sees the ledger as it stands, so a fact repeated in a later
    chunk or on a later day joins its earlier entry instead of starting over.
    """
    # AI replies (web recordings) are context for reading the user's words;
    # Ledger.add takes quotes from the user's own prompts only.
    text = "\n\n".join(
        f"[{p.when:%Y-%m-%d} {p.source}{'' if p.role == 'user' else ', AI reply'}] {p.text}" for p in prompts
    )
    chunks = chunk_text(text, _CHUNK_CHARS)
    touched: list[str] = []
    for n, chunk in enumerate(chunks, 1):
        if progress is not None:
            progress(f"  extracting facts: part {n} of {len(chunks)}")
        prompt = _EXTRACT_PROMPT.format(never=_NEVER, known=ledger.known() or "(none yet)") + chunk
        found = _json_object(provider.complete(prompt, max_tokens=_MAX_TOKENS)).get("facts")
        touched.extend(f for f in ledger.add(found if isinstance(found, list) else [], prompts) if f not in touched)
    return touched


def propose_edits(provider: Provider, records: list[Record], facts: list[str]) -> list[Edit]:
    sections = "\n\n".join(f"[{r.id}]\n{r.body.strip()}" for r in records)
    prompt = (
        _MERGE_PROMPT.format(chars=sum(len(r.body.strip()) for r in records), limit=PROFILE_LIMIT_CHARS, never=_NEVER)
        + f"{PROFILE_MARKER}\n{sections}\n\n=== FACTS ===\n"
        + "\n".join(facts)
    )
    raw_edits = _json_object(provider.complete(prompt, max_tokens=_MAX_TOKENS)).get("edits") or []
    current = {r.id: r.body for r in records}
    edits = [e for raw in raw_edits if (e := _parse_edit(raw, current)) is not None]
    if len(edits) < len(raw_edits):
        click.echo(f"Dropped {len(raw_edits) - len(edits)} suggested change(s) that did not fit the text of your profile.")
    return edits


def _parse_edit(raw: Any, current: dict[str, str]) -> Edit | None:
    """One edit of the model's answer, or None when it does not fit the *current* sections."""
    if not isinstance(raw, dict):
        return None
    op, rid, old, new = raw.get("op"), raw.get("id"), raw.get("old"), raw.get("new")
    old, new = old if isinstance(old, str) else "", new if isinstance(new, str) else ""
    reason = str(raw.get("reason") or "").strip()
    facts = raw.get("facts")
    cited = [f for f in facts if isinstance(f, str)] if isinstance(facts, list) else []
    if op == "add":
        return Edit(op=op, id=None, body=new.strip(), reason=reason, facts=cited) if new.strip() else None
    if not isinstance(rid, str) or rid not in current:
        return None
    if op == "remove":
        return Edit(op=op, id=rid, body=None, reason=reason, facts=cited)
    if op == "append" and new.strip():
        edit = Edit(op=op, id=rid, body=new.strip(), reason=reason, facts=cited)
    elif op == "update" and old.strip() and new != old:
        edit = Edit(op=op, id=rid, body=new, reason=reason, facts=cited, old=old, status=raw.get("status") is True)
    else:
        return None
    return edit if edited_body(edit, current[rid]) is not None else None


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_state(home: Path) -> dict[str, datetime]:
    state: dict[str, datetime] = {}
    for source, raw in (_read_json(home / STATE_FILE) or {}).items():
        try:
            state[source] = datetime.fromisoformat(raw)
        except (TypeError, ValueError):
            continue
    return state


def learn_mode(home: Path) -> str:
    """"auto" unless the user switched to "review"; no config yet means the default."""
    try:
        mode = load_config(home).learn_mode
    except ConfigError:
        return "auto"
    return mode if mode in MODES else "auto"


def set_learn_mode(home: Path, mode: str) -> None:
    try:
        config = load_config(home)
    except ConfigError:
        config = Config(token=generate_token())
    save_config(replace(config, learn_mode=mode), home)


def _indent(text: str) -> str:
    return "\n".join(f"     {line}" for line in text.strip().splitlines())


def _show(edits: list[Edit], home: Path) -> None:
    click.echo(f"\nProposed changes to your profile ({len(edits)}):")
    for n, edit in enumerate(edits, 1):
        try:
            section = read_record(edit.id, home=home).body.strip() if edit.id else ""
        except FileNotFoundError:
            section = "(record no longer exists)"
        title = section.splitlines()[0] if section else "new section"
        click.echo(f"\n{n}. {edit.op}: {title}  ({edit.reason})")
        if edit.hold:
            click.echo(f"   not applied by itself: {edit.hold}")
        if edit.op in ("update", "remove"):
            click.echo("   now:\n" + _indent(edit.old or section))
        if edit.body:
            click.echo(("   add:\n" if edit.op == "append" else "   proposed:\n") + _indent(edit.body))


def _pick(choice: str, count: int) -> list[int]:
    choice = choice.strip().lower()
    if choice == "all":
        return list(range(count))
    if choice in ("", "none"):
        return []
    try:
        picked = sorted({int(part) - 1 for part in choice.replace(",", " ").split()})
    except ValueError as exc:
        raise click.ClickException(f"--accept takes numbers like 1,3 or 'all', not {choice!r}") from exc
    if any(n < 0 or n >= count for n in picked):
        raise click.ClickException(f"--accept: numbers must be between 1 and {count}")
    return picked


def _finish(proposal_path: Path, edits: list[Edit], picked: list[int], home: Path) -> None:
    for line in apply_edits([edits[n] for n in picked], home):
        click.echo(f"  {line}")
    proposal_path.unlink(missing_ok=True)
    click.echo(f"Applied {len(picked)} of {len(edits)} changes. New chats get the updated profile.")


@click.command("learn")
@click.option(
    "--backend",
    default="claude-code",
    show_default=True,
    type=click.Choice(["claude-code", "anthropic", "openai", "google", "openrouter"]),
    help="Who extracts the facts. claude-code runs your local Claude Code and needs no API key.",
)
@click.option("--all", "from_start", is_flag=True, help="Read all history again, not just what is new.")
@click.option("--accept", help="Apply the pending proposal's changes by number (1,3) or 'all'.")
@click.option("--discard", is_flag=True, help="Drop the pending proposal without applying it.")
@click.option("--undo", "undo_last", is_flag=True, help="Roll back the newest update mneva applied by itself.")
@click.option(
    "--mode",
    type=click.Choice(MODES),
    help="auto (default): well-evidenced edits apply by themselves, with --undo. review: nothing changes until you accept.",
)
def learn_command(
    backend: str, from_start: bool, accept: str | None, discard: bool, undo_last: bool, mode: str | None
) -> None:
    """Update your profile from what you typed into Claude Code and Codex."""
    home = ensure_home()
    if mode is not None:
        set_learn_mode(home, mode)
        click.echo(
            "Learned edits now apply by themselves when well evidenced; undo with `mneva learn --undo`."
            if mode == "auto"
            else "Learned edits now wait for you: `mneva learn --accept`."
        )
        return
    if undo_last:
        for line in undo(home):
            click.echo(f"  {line}" if line != "Nothing to undo." else line)
        return
    proposal_path = home / PROPOSAL_FILE
    proposal = _read_json(proposal_path)
    if discard or accept is not None:
        if proposal is None:
            raise click.ClickException("no pending proposal; run `mneva learn` first")
        if discard:
            proposal_path.unlink(missing_ok=True)
            click.echo("Proposal discarded.")
            return
    if proposal is None:
        proposal = new_proposal(home, backend=backend, from_start=from_start)
        if proposal is None or not proposal.get("edits"):
            return
    edits = [Edit(**e) for e in proposal.get("edits", [])]
    if accept is not None:
        _finish(proposal_path, edits, _pick(accept, len(edits)), home)
        return
    _show(edits, home)
    # Ask only when a person is at both ends: a run whose output goes to a
    # file can still inherit a console stdin, and the prompt then reads EOF.
    if sys.stdin.isatty() and sys.stdout.isatty():
        try:
            choice = click.prompt("\nAccept which? (numbers like 1 3, 'all' or 'none')", default="none")
        except click.Abort:
            choice = None
        if choice is not None:
            _finish(proposal_path, edits, _pick(choice, len(edits)), home)
            return
    example = ",".join(str(n) for n in range(1, min(len(edits), 2) + 1))
    click.echo(
        f"\nThe proposal is saved. To apply: mneva learn --accept {example} (or all). "
        "To drop: mneva learn --discard"
    )


def _newest(prompts: list[history.Prompt], max_chars: int) -> list[history.Prompt]:
    kept: list[history.Prompt] = []
    total = 0
    for prompt in reversed(prompts):
        total += len(prompt.text)
        if total > max_chars and kept:
            break
        kept.append(prompt)
    return kept[::-1]


def new_proposal(
    home: Path,
    *,
    backend: str,
    from_start: bool,
    max_chars: int | None = None,
    min_prompts: int = 1,
    allow_api_key: bool = True,
) -> dict[str, Any] | None:
    """Read new prompts, ask the models, apply what may apply by itself, save the rest.

    Returns None when the models proposed no edits; otherwise a dict whose
    "edits" are the held ones (saved as the proposal) and "applied" the ones
    written. Below *min_prompts* nothing is sent and the watermark stays, so
    those prompts count toward the next run. *max_chars* keeps only the newest
    prompts; the older ones are passed over for good.
    """
    state = {} if from_start else _load_state(home)
    prompts = history.collect(state)
    if not prompts:
        click.echo("Nothing new to learn from since the last run.")
        return None
    if len(prompts) < min_prompts:
        click.echo(f"Only {len(prompts)} new prompts; waiting for {min_prompts}.")
        return None
    if max_chars is not None:
        prompts = _newest(prompts, max_chars)
    counts = {s: sum(p.source == s for p in prompts) for s in history.SOURCES}
    click.echo(
        "Read "
        + ", ".join(f"{n} prompts from {s}" for s, n in counts.items() if n)
        + f". Sending them to {backend} to extract facts (this can take a while)."
    )
    ledger = Ledger.load(home)
    ledger.prune(datetime.now().astimezone().date())
    try:
        extractor, merger = make_providers(backend, allow_api_key=allow_api_key)
        touched = extract_facts(extractor, prompts, ledger=ledger, progress=lambda m: click.echo(m, err=True))
        facts = ledger.lines(touched)
        records = [r for r in iter_records(home=home) if r.scope == PROFILE_SCOPE]
        edits = propose_edits(merger, records, facts) if facts else []
    except ProviderError as exc:
        raise click.ClickException(str(exc)) from exc
    ledger.save(home)
    cost = sum(getattr(p, "cost_usd", 0.0) for p in {id(extractor): extractor, id(merger): merger}.values())
    click.echo(f"{len(facts)} facts backed by your own words. Model cost estimate: ${cost:.2f}.")

    for source in history.SOURCES:
        newest = max((p.when for p in prompts if p.source == source), default=None)
        if newest is not None and (source not in state or newest > state[source]):
            state[source] = newest
    _write_json(home / STATE_FILE, {s: w.isoformat() for s, w in state.items()})
    if not edits:
        click.echo("No changes to your profile proposed.")
        return None
    if learn_mode(home) == "auto":
        cited = {f for e in edits for f in e.facts}
        applied, held = auto_apply(edits, home, ledger.day_counts(cited), fact_quotes=ledger.quotes(cited))
    else:
        applied, held = [], edits
    proposal = {
        "created": datetime.now(UTC).isoformat(),
        "prompts": counts,
        "facts": facts,
        "cost_usd": round(cost, 4),
        "applied": [asdict(e) for e in applied],
        "edits": [asdict(e) for e in held],
    }
    # Saved before the report below: a failed print must not lose the held edits.
    if held:
        # The newest run replaces an older proposal: its edits were written
        # against an older profile, and its facts are kept in the ledger.
        _write_json(home / PROPOSAL_FILE, proposal)
    elif applied:
        (home / PROPOSAL_FILE).unlink(missing_ok=True)
    if applied:
        click.echo(f"Made {len(applied)} change(s) to your profile by itself:")
        for edit in applied:
            click.echo(f"  {edit.op} {edit.id or 'new section'}: {edit.reason}")
            if edit.old:
                click.echo("   was:\n" + _indent(edit.old))
            click.echo("   now:\n" + _indent(edit.body or "(deleted)"))
        click.echo("New chats get the updated profile. To roll this back: mneva learn --undo")
    return proposal
