"""The extension builds the brief itself when the mneva program is missing.

brief.js copies the header, the two profile templates and the packing rules
of brief.py and profile.py. If the copies drift, a user who moves from the
extension to the program gets a different profile in their chats.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from mneva.brief import HEADER, render_brief
from mneva.native_host import EXTENSION_DIR
from mneva.profile import import_from_browser
from mneva.setup import PROFILE_TEMPLATE, PROFILE_TEMPLATE_ZH

BRIEF_JS = EXTENSION_DIR / "brief.js"


def _js_string(name: str) -> str:
    text = BRIEF_JS.read_text(encoding="utf-8")
    match = re.search(rf'^\s*(?:const )?{name}(?: =|:) (".*")[;,]$', text, re.MULTILINE)
    assert match, name
    value: str = json.loads(match.group(1))
    return value


def test_header_and_templates_match_the_program() -> None:
    assert _js_string("BRIEF_HEADER") == HEADER
    assert _js_string("en") == PROFILE_TEMPLATE
    assert _js_string("zh") == PROFILE_TEMPLATE_ZH


PROFILES = {
    "filled and hint-only sections": PROFILE_TEMPLATE.replace(
        "Role, field, the languages you want answers in.", "Designer in Shanghai. Answer in Chinese."
    ).replace("What matters this month.", "Ship the portfolio site."),
    "chinese, emoji and a repeated heading": "## 我是谁\n设计师 🎨 在上海。\n\n## 我是谁\n第二段\n\n## 空的\n\n",
    "text above the first heading is dropped": "intro line\n## Notes\r\nline one\r\n\r\nline two\r\n",
    "a section too big to fit is skipped, a later one still fits": (
        "## Big\n" + "x" * 3990 + "\n\n## Small\nfits\n"
    ),
}


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
@pytest.mark.parametrize("name", sorted(PROFILES))
def test_brief_from_the_browser_equals_the_brief_after_import(name: str, tmp_path: Path) -> None:
    markdown = PROFILES[name]
    script = (
        BRIEF_JS.read_text(encoding="utf-8")
        + "\nprocess.stdout.write(JSON.stringify(renderBrief(require('fs').readFileSync(0, 'utf8'))));\n"
    )
    js = subprocess.run(  # noqa: S603
        [shutil.which("node") or "node", "-e", script],
        input=markdown.encode("utf-8"),
        capture_output=True,
        check=True,
        timeout=60,
    )
    from_browser = json.loads(js.stdout.decode("utf-8"))

    assert import_from_browser(markdown, home=tmp_path)["ok"] is True
    after_import = render_brief(max_chars=4000, home=tmp_path).text

    assert from_browser == after_import
    assert from_browser.startswith(HEADER)


def test_import_refuses_a_profile_that_already_exists(tmp_path: Path) -> None:
    first = "## Who I am\nfirst\n"
    assert import_from_browser(first, home=tmp_path) == {"ok": True, "added": 1}

    again = import_from_browser("## Who I am\nsecond\n", home=tmp_path)

    assert again["error"] == "not_empty"
    assert "first" in render_brief(max_chars=4000, home=tmp_path).text


def test_import_of_an_empty_profile_is_refused(tmp_path: Path) -> None:
    assert import_from_browser(PROFILE_TEMPLATE, home=tmp_path)["error"] == "bad_request"
