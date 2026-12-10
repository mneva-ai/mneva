from __future__ import annotations

import sys

import pytest

from mneva import setup

# Imported before conftest's autouse fixture replaces it, so these tests see
# the real lookup.
real_system_language = setup._system_language

_LOCALE_VARS = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")


@pytest.fixture
def posix(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.setattr(sys, "platform", "linux")
    for name in _LOCALE_VARS:
        monkeypatch.delenv(name, raising=False)
    return monkeypatch


@pytest.mark.parametrize(
    ("env", "expected"),
    [
        ({"LANG": "zh_CN.UTF-8"}, "zh_CN.UTF-8"),
        ({"LANGUAGE": "zh_TW:en", "LANG": "en_US.UTF-8"}, "zh_TW:en"),
        ({"LC_ALL": "en_US.UTF-8", "LANG": "zh_CN.UTF-8"}, "en_US.UTF-8"),
        ({"LC_MESSAGES": "zh_CN.UTF-8", "LANG": "en_US.UTF-8"}, "zh_CN.UTF-8"),
        ({}, ""),
    ],
)
def test_posix_reads_the_locale_variables_in_priority_order(
    posix: pytest.MonkeyPatch, env: dict[str, str], expected: str
) -> None:
    for name, value in env.items():
        posix.setenv(name, value)

    assert real_system_language() == expected


@pytest.mark.parametrize(
    ("language", "chinese"),
    [
        ("zh_CN", True),
        ("zh_TW", True),
        ("zh-Hans-CN", True),
        ("ZH_cn.UTF-8", True),
        ("en_US", False),
        ("C.UTF-8", False),
        ("", False),
    ],
)
def test_template_follows_the_system_language(
    monkeypatch: pytest.MonkeyPatch, language: str, chinese: bool
) -> None:
    monkeypatch.setattr(setup, "_system_language", lambda: language)

    expected = setup.PROFILE_TEMPLATE_ZH if chinese else setup.PROFILE_TEMPLATE
    assert setup.profile_template() == expected


def test_chinese_template_mirrors_the_english_one() -> None:
    def headings(text: str) -> list[str]:
        return [line for line in text.splitlines() if line.startswith("## ")]

    zh = headings(setup.PROFILE_TEMPLATE_ZH)
    assert zh[0] == "## 我是谁"
    assert len(zh) == len(headings(setup.PROFILE_TEMPLATE)) == 6
    assert len(setup.PROFILE_TEMPLATE_ZH.splitlines()) == len(
        setup.PROFILE_TEMPLATE.splitlines()
    )


@pytest.mark.skipif(sys.platform != "win32", reason="reads the Windows UI language")
def test_windows_returns_a_locale_name() -> None:
    language = real_system_language()

    assert language == "" or "_" in language
