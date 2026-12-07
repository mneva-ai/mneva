"""The mneva block in an AI site's account settings field.

Account-level settings (ChatGPT's custom instructions, Claude's personal
preferences) reach every chat on that account, the phone apps included. The
field also holds the user's own text, so mneva writes only between its two
markers and leaves everything around them as it was. When the markers are
broken (one missing, reversed, or doubled) it refuses instead of guessing
which part is its own: a wrong guess would delete the user's text.

Pure text work plus one call to the brief renderer; the browser extension
reads and fills the field, and the user's own Save click on the site is the
acceptance.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from mneva.brief import render_brief

START = "[mneva profile: kept up to date by the mneva extension. Edit it in mneva, not here.]"
END = "[end of mneva profile]"
_GAP = "\n\n"


class BrokenMarkers(ValueError):
    pass


def _find_block(current: str) -> tuple[int, int] | None:
    starts, ends = current.count(START), current.count(END)
    if starts == ends == 0:
        return None
    start, end = current.find(START), current.find(END)
    if starts != 1 or ends != 1 or end < start:
        raise BrokenMarkers("the mneva markers in this field are incomplete or out of order")
    return start, end + len(END)


def render_settings(current: str, profile: str) -> str:
    """*current* with the mneva block set to *profile*, the user's text untouched."""
    block = f"{START}\n{profile}\n{END}"
    span = _find_block(current)
    if span is not None:
        return current[: span[0]] + block + current[span[1] :]
    own = current.rstrip()
    return own + _GAP + block if own.strip() else block


def room_for_profile(current: str, max_chars: int) -> int:
    """How many characters the profile may take so the whole field fits *max_chars*.

    The user's text is never shortened; when it already fills the field
    there is no room.
    """
    return max(0, max_chars - len(render_settings(current, "")))


def settings_text(current: str, *, max_chars: int, home: Path | None = None) -> dict[str, Any]:
    """The native host's reply: the field's new text, or why there is none."""
    try:
        room = room_for_profile(current, max_chars)
    except BrokenMarkers as e:
        return {"ok": False, "error": "broken_markers", "message": str(e)}
    brief = render_brief(max_chars=room, home=home)
    if not brief.included:
        if brief.skipped:
            return {"ok": False, "error": "no_room", "message": "No profile record fits in this field."}
        return {"ok": False, "error": "no_profile", "message": "Your mneva profile is empty."}
    return {
        "ok": True,
        "text": render_settings(current, brief.text),
        "records": len(brief.included),
        "skipped": len(brief.skipped),
    }
