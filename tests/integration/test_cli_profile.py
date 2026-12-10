from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from click.testing import CliRunner

from mneva import profile, setup
from mneva.cli import app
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
