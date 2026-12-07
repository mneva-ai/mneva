"""The mneva block inside a site's account settings field.

The field also holds the user's own text. mneva may only ever touch the part
between its markers, and must refuse rather than guess when they are broken.
"""
from __future__ import annotations

import pytest

from mneva.settings_block import END, START, BrokenMarkers, render_settings, room_for_profile
from mneva.store import Record, write_record


def _block(profile: str) -> str:
    return f"{START}\n{profile}\n{END}"


def test_no_markers_appends_the_block_after_the_users_text() -> None:
    assert render_settings("Keep answers brief.", "PROFILE") == f"Keep answers brief.\n\n{_block('PROFILE')}"


def test_empty_field_gets_only_the_block() -> None:
    assert render_settings("  \n", "PROFILE") == _block("PROFILE")


def test_existing_block_is_replaced_and_the_users_text_around_it_kept() -> None:
    current = f"Before.\n\n{_block('OLD')}\n\nAfter."

    assert render_settings(current, "NEW") == f"Before.\n\n{_block('NEW')}\n\nAfter."


@pytest.mark.parametrize(
    "current",
    [
        f"{START}\nno end",
        f"no start\n{END}",
        f"{END}\nreversed\n{START}",
        f"{_block('A')}\n{_block('B')}",
    ],
)
def test_broken_markers_are_refused(current: str) -> None:
    with pytest.raises(BrokenMarkers):
        render_settings(current, "NEW")
    with pytest.raises(BrokenMarkers):
        room_for_profile(current, 1500)


def test_room_leaves_the_users_text_whole() -> None:
    user = "x" * 1000
    room = room_for_profile(user, 1500)

    assert len(render_settings(user, "p" * room)) == 1500
    # The old block does not count against the room: it is replaced.
    assert room_for_profile(f"{user}\n\n{_block('o' * 400)}", 1500) == room


def test_room_is_zero_when_the_users_text_fills_the_field() -> None:
    assert room_for_profile("x" * 1500, 1500) == 0


def _profile(home, rid: str, body: str) -> None:  # type: ignore[no-untyped-def]
    write_record(Record(id=rid, scope="profile", lifespan="permanent", tool="cli", body=body), home=home)


def test_settings_text_packs_whole_records_into_the_room(tmp_mneva_home) -> None:  # type: ignore[no-untyped-def]
    from mneva.settings_block import settings_text

    _profile(tmp_mneva_home, "a1", "short fact")
    _profile(tmp_mneva_home, "b2", "y" * 2000)

    reply = settings_text("Mine.", max_chars=1500, home=tmp_mneva_home)

    assert reply["ok"] is True
    assert reply["text"].startswith("Mine.\n\n")
    assert "short fact" in reply["text"] and "yyy" not in reply["text"]
    assert len(reply["text"]) <= 1500
    assert reply["skipped"] == 1


def test_settings_text_without_room_or_profile_says_why(tmp_mneva_home) -> None:  # type: ignore[no-untyped-def]
    from mneva.settings_block import settings_text

    assert settings_text("", max_chars=1500, home=tmp_mneva_home)["error"] == "no_profile"
    _profile(tmp_mneva_home, "a1", "short fact")
    assert settings_text("x" * 1490, max_chars=1500, home=tmp_mneva_home)["error"] == "no_room"
    assert settings_text(f"{START}\n", max_chars=1500, home=tmp_mneva_home)["error"] == "broken_markers"
