from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

import pytest
from click.testing import CliRunner

from mneva import profile, setup
from mneva.cli import app
from mneva.learn_apply import Edit, auto_apply, undo
from mneva.replay import render_replay
from mneva.setup import PROFILE_TEMPLATE, PROFILE_TEMPLATE_NAME, PROFILE_TEMPLATE_ZH
from mneva.store import Record, iter_records, write_record

ZH_WHO_HINT = "职业、所在行业、希望 AI 用什么语言回答。"
WHO_HINT = "Role, field, the languages you want answers in."
HOW_HINT = "Tone, how much to explain, what it should never do."


def _filled(**answers: str) -> str:
    """The template with some hint lines replaced by the user's answers."""
    text = PROFILE_TEMPLATE
    for hint, answer in answers.items():
        text = text.replace({"who": WHO_HINT, "how": HOW_HINT}[hint], answer)
    return text


@pytest.fixture
def editor(monkeypatch: pytest.MonkeyPatch) -> Callable[[str], None]:
    """Make the next `mneva profile` see *content* as what the user saved."""

    def use(content: str, *, encoding: str = "utf-8") -> None:
        def fake_edit(path: Path) -> None:
            path.write_bytes(content.encode(encoding))

        monkeypatch.setattr(profile, "_edit", fake_edit)

    return use


def _profile_records(home: Path) -> list[Record]:
    return [r for r in iter_records(home=home) if r.scope == "profile"]


def _brief() -> str:
    result = CliRunner().invoke(app, ["brief"])
    assert result.exit_code == 0, result.output
    return result.output


def test_profile_imports_filled_sections_and_skips_empty_ones(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    editor(_filled(who="I teach maths in Shanghai.", how="Short answers, concrete steps."))

    result = CliRunner().invoke(app, ["profile"])

    assert result.exit_code == 0, result.output
    assert "added 2" in result.output
    brief = _brief()
    assert "I teach maths in Shanghai." in brief
    assert "Short answers, concrete steps." in brief
    assert "Current projects, one line each." not in brief
    records = _profile_records(tmp_mneva_home)
    assert len(records) == 2
    assert all(r.lifespan == "permanent" for r in records)


def test_profile_writes_the_template_when_it_is_missing(
    tmp_mneva_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    monkeypatch.setattr(profile, "_edit", lambda path: seen.append(path.read_text("utf-8")))

    result = CliRunner().invoke(app, ["profile"])

    assert result.exit_code == 0, result.output
    assert seen == [PROFILE_TEMPLATE]
    assert _profile_records(tmp_mneva_home) == []
    assert "Nothing to import" in result.output


def test_rerun_updates_a_changed_section_in_place(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    editor(_filled(who="I teach maths."))
    CliRunner().invoke(app, ["profile"])
    first = _profile_records(tmp_mneva_home)

    editor(_filled(who="I teach physics."))
    result = CliRunner().invoke(app, ["profile"])

    assert result.exit_code == 0, result.output
    assert "updated 1" in result.output
    records = _profile_records(tmp_mneva_home)
    assert [r.id for r in records] == [r.id for r in first]
    brief = _brief()
    assert brief.count("I teach physics.") == 1
    assert "I teach maths." not in brief


def test_rerun_without_changes_imports_nothing(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    editor(_filled(who="I teach maths."))
    CliRunner().invoke(app, ["profile"])

    result = CliRunner().invoke(app, ["profile"])

    assert "unchanged 1" in result.output
    assert len(_profile_records(tmp_mneva_home)) == 1


def test_emptied_section_removes_its_record(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    editor(_filled(who="I teach maths.", how="Be brief."))
    CliRunner().invoke(app, ["profile"])

    editor(_filled(how="Be brief."))
    result = CliRunner().invoke(app, ["profile"])

    assert "removed 1" in result.output
    assert "I teach maths." not in _brief()
    assert len(_profile_records(tmp_mneva_home)) == 1


def test_records_from_other_tools_are_left_alone(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    write_record(
        Record(id="from-capture", scope="profile", lifespan="permanent", tool="cli",
               body="I prefer dark mode."),
        home=tmp_mneva_home,
    )
    editor(_filled(who="I teach maths."))
    CliRunner().invoke(app, ["profile"])
    editor(PROFILE_TEMPLATE)

    CliRunner().invoke(app, ["profile"])

    assert [r.id for r in _profile_records(tmp_mneva_home)] == ["from-capture"]


def test_section_already_in_the_profile_is_not_duplicated(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    write_record(
        Record(id="from-claude", scope="profile", lifespan="permanent", tool="claude-code",
               body="## Who I am\nI teach maths."),
        home=tmp_mneva_home,
    )
    editor(_filled(who="I teach maths."))

    result = CliRunner().invoke(app, ["profile"])

    assert "unchanged 1" in result.output
    assert len(_profile_records(tmp_mneva_home)) == 1


def test_notepad_file_with_bom_crlf_and_chinese_imports_cleanly(
    tmp_mneva_home: Path, editor: Callable[..., None]
) -> None:
    content = _filled(who="我在上海教数学。\n回答用中文。").replace("\n", "\r\n")
    editor(content, encoding="utf-8-sig")

    result = CliRunner().invoke(app, ["profile"])

    assert result.exit_code == 0, result.output
    (record,) = _profile_records(tmp_mneva_home)
    assert record.body == "## Who I am\n我在上海教数学。\n回答用中文。"


def test_chinese_system_gets_the_chinese_template_and_its_hints_count_as_empty(
    tmp_mneva_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(setup, "_system_language", lambda: "zh_CN")
    seen: list[str] = []
    monkeypatch.setattr(profile, "_edit", lambda path: seen.append(path.read_text("utf-8")))

    result = CliRunner().invoke(app, ["profile"])

    assert result.exit_code == 0, result.output
    assert seen == [PROFILE_TEMPLATE_ZH]
    assert "Nothing to import" in result.output


def test_chinese_template_imports_only_what_the_user_wrote(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    editor(PROFILE_TEMPLATE_ZH.replace(ZH_WHO_HINT, "我在上海教数学。"))

    result = CliRunner().invoke(app, ["profile"])

    assert result.exit_code == 0, result.output
    (record,) = _profile_records(tmp_mneva_home)
    assert record.body == "## 我是谁\n我在上海教数学。"


def test_without_an_editor_variable_it_opens_the_file_and_waits_for_enter(
    tmp_mneva_home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.delenv("EDITOR", raising=False)
    opened: list[Path] = []

    def fake_launch(path: Path) -> None:
        opened.append(path)
        path.write_text(_filled(who="I teach maths."), encoding="utf-8")

    monkeypatch.setattr(profile, "_launch", fake_launch)

    result = CliRunner().invoke(app, ["profile"], input="\n")

    assert result.exit_code == 0, result.output
    assert opened == [tmp_mneva_home / PROFILE_TEMPLATE_NAME]
    assert "press Enter" in result.output
    assert "added 1" in result.output


def test_a_learned_update_survives_the_next_mneva_profile_and_so_does_its_undo(
    tmp_mneva_home: Path, editor: Callable[[str], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    draft = tmp_mneva_home / PROFILE_TEMPLATE_NAME
    editor(_filled(who="I teach maths.\nNow: preparing the spring course.", how="\nBe brief.\n\n"))
    CliRunner().invoke(app, ["profile"])
    record = next(r for r in _profile_records(tmp_mneva_home) if "maths" in r.body)
    # As if the user saved the file a day ago.
    os.utime(draft, (draft.stat().st_mtime - 86400,) * 2)
    edit = Edit(op="update", id=record.id, body="Now: marking exams.", reason="r", facts=["F1"],
                old="Now: preparing the spring course.", status=True)
    assert auto_apply([edit], tmp_mneva_home, {"F1": 2})[1] == []
    monkeypatch.setattr(profile, "_edit", lambda path: None)

    result = CliRunner().invoke(app, ["profile"])

    assert "unchanged 2" in result.output
    text = draft.read_text("utf-8")
    assert "Now: marking exams." in text and "spring course" not in text
    assert "Current projects, one line each." in text  # hints of empty sections stay
    assert "\n\nBe brief.\n\n\n" in text  # and so does the user's own spacing
    assert "spring course" in (tmp_mneva_home / f"{PROFILE_TEMPLATE_NAME}.bak").read_text("utf-8")

    os.utime(draft, (draft.stat().st_mtime - 60,) * 2)
    undo(tmp_mneva_home)
    CliRunner().invoke(app, ["profile"])
    assert "spring course" in _brief() and "marking exams" not in _brief()


def test_an_unsaved_draft_newer_than_the_record_is_kept(
    tmp_mneva_home: Path, editor: Callable[[str], None], monkeypatch: pytest.MonkeyPatch
) -> None:
    editor(_filled(who="I teach maths."))
    CliRunner().invoke(app, ["profile"])
    # Saved in the editor, but the command was stopped before the import.
    draft = tmp_mneva_home / PROFILE_TEMPLATE_NAME
    draft.write_text(_filled(who="I teach physics."), encoding="utf-8")
    os.utime(draft, (draft.stat().st_mtime + 60,) * 2)
    monkeypatch.setattr(profile, "_edit", lambda path: None)

    CliRunner().invoke(app, ["profile"])

    assert "I teach physics." in _brief()


def _every_section_filled() -> str:
    """The template with each hint replaced by SECTION-1, SECTION-2, ... in file order."""
    lines = PROFILE_TEMPLATE.splitlines()
    hints = [i for i, line in enumerate(lines) if line.strip() and not line.startswith("#")]
    for n, i in enumerate(hints, start=1):
        lines[i] = f"SECTION-{n}"
    return "\n".join(lines) + "\n"


def _positions(text: str, markers: list[str]) -> list[int]:
    return [text.index(m) for m in markers]


def test_brief_keeps_the_order_of_the_sections_in_the_file(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    # Record ids are hashes, so store order is random: "Who I am" came out
    # fourth for a tester on 2026-12-16.
    editor(_every_section_filled())
    CliRunner().invoke(app, ["profile"])
    markers = [f"SECTION-{n}" for n in range(1, 7)]

    brief = _brief()

    assert _positions(brief, markers) == sorted(_positions(brief, markers))


def test_records_from_other_tools_follow_the_file_sections(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    write_record(
        Record(id="0000aaaa", scope="profile", lifespan="permanent", tool="cli",
               body="I prefer dark mode."),
        home=tmp_mneva_home,
    )
    editor(_filled(who="I teach maths."))
    CliRunner().invoke(app, ["profile"])

    brief = _brief()

    assert brief.index("I teach maths.") < brief.index("I prefer dark mode.")


def test_replay_keeps_the_order_of_the_sections_in_the_file(
    tmp_mneva_home: Path, editor: Callable[[str], None]
) -> None:
    editor(_every_section_filled())
    CliRunner().invoke(app, ["profile"])
    markers = [f"SECTION-{n}" for n in range(1, 7)]

    replay = render_replay("generic", scope="profile", home=tmp_mneva_home)

    assert _positions(replay, markers) == sorted(_positions(replay, markers))
