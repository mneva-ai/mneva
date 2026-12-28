"""The Claude plugin in plugins/mneva: version sync and the directory's file rules.

The rules come from https://claude.com/docs/plugins/pre-submission-checklist
(read 2026-12-18); the portal blocks a submission that breaks them.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import mneva
from mneva import setup

REPO = Path(__file__).resolve().parents[2]
PLUGIN = REPO / "plugins" / "mneva"

_MAX_TEXT_BYTES = 256 * 1024
_BLOCKED_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini", "__MACOSX"}


def _json(path: Path) -> dict:  # type: ignore[type-arg]
    return json.loads(path.read_text(encoding="utf-8"))


def test_plugin_version_and_pin_follow_the_package_version() -> None:
    # __init__.py stays the single source (CLAUDE.md, mistake 1); these are
    # copies the release PR bumps, and this test catches a missed one.
    manifest = _json(PLUGIN / ".claude-plugin" / "plugin.json")
    server = _json(PLUGIN / ".mcp.json")["mcpServers"]["mneva"]

    assert manifest["version"] == mneva.__version__
    assert server["command"] == "uvx"
    # An exact pin: the checklist blocks launchers without one. `--from` is
    # required, bare `uvx mneva-mcp` fails (CLAUDE.md, mistake 2).
    assert server["args"] == ["--from", f"mneva=={mneva.__version__}", "mneva-mcp"]
    assert server["env"] == {"MNEVA_MCP_CLIENT": "claude-plugin"}


def test_plugin_name_matches_what_setup_looks_for() -> None:
    manifest = _json(PLUGIN / ".claude-plugin" / "plugin.json")
    marketplace = _json(REPO / ".claude-plugin" / "marketplace.json")

    assert manifest["name"] == setup.PLUGIN_NAME
    assert [p["name"] for p in marketplace["plugins"]] == [setup.PLUGIN_NAME]
    assert marketplace["plugins"][0]["source"] == "./plugins/mneva"
    for key in ("description", "author", "version", "license"):
        assert manifest[key], key


def test_readme_is_long_enough_and_says_what_runs() -> None:
    text = (PLUGIN / "README.md").read_text(encoding="utf-8")
    prose = re.sub(r"```.*?```", "", text, flags=re.DOTALL)

    assert len(prose.split()) >= 40
    assert f"mneva=={mneva.__version__}" in text
    # The security scan flags undisclosed destinations: name every one.
    for disclosed in ("PyPI", "MNEVA_LEARN_AUTO=0", "claude plugin uninstall mneva@mneva"):
        assert disclosed in text, disclosed


def test_directory_listing_fields_point_at_real_files() -> None:
    manifest = _json(PLUGIN / ".claude-plugin" / "plugin.json")

    assert (PLUGIN / manifest["icon"]).is_file()
    for key in ("documentationUrl", "supportUrl", "privacyPolicyUrl"):
        assert manifest[key].startswith("https://"), key
    blob = "https://github.com/mneva-ai/mneva/blob/main/"
    for key in ("documentationUrl", "privacyPolicyUrl"):
        assert manifest[key].startswith(blob), key
        assert (REPO / manifest[key].removeprefix(blob)).is_file(), key


def test_license_is_the_repository_license() -> None:
    assert (PLUGIN / "LICENSE").read_bytes() == (REPO / "LICENSE").read_bytes()


def test_plugin_files_meet_the_directory_limits() -> None:
    files = [p for p in PLUGIN.rglob("*") if p.is_file()]

    assert files
    for path in files:
        assert path.name not in _BLOCKED_NAMES, path
        assert not path.is_symlink(), path
        assert path.stat().st_size < _MAX_TEXT_BYTES, path
    # bin/ makes Chat and Cowork refuse the whole plugin.
    assert not (PLUGIN / "bin").exists()


def test_skill_has_frontmatter_and_covers_missing_tools() -> None:
    text = (PLUGIN / "skills" / "mneva" / "SKILL.md").read_text(encoding="utf-8")

    assert text.startswith("---\nname: mneva\ndescription: ")
    assert "Never say or imply that you remember" in text
    assert "https://mneva.org" in text
