from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from mneva import setup
from mneva.cli import app


class FakeAgents:
    """Stands in for the `claude` and `codex` CLIs.

    `registered` holds the executables that already have mneva; `broken`
    holds the ones whose `mcp add` fails.
    """

    def __init__(
        self,
        installed: tuple[str, ...] = ("claude", "codex"),
        registered: tuple[str, ...] = (),
        broken: tuple[str, ...] = (),
    ) -> None:
        self.installed = installed
        self.registered = set(registered)
        self.broken = broken
        # What `claude plugin list --json` prints; None makes it fail, as on
        # a Claude Code without plugin commands.
        self.plugins: list[dict[str, Any]] | None = []
        self.remove_error: str | None = None
        self.calls: list[list[str]] = []

    def which(self, name: str) -> str | None:
        return f"/bin/{name}" if name in self.installed else None

    def run(self, argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv)
        exe = Path(argv[0]).name
        action = argv[2]
        if argv[1] == "plugin":
            if self.plugins is None:
                return subprocess.CompletedProcess(argv, 1, "", "unknown command 'plugin'\n")
            return subprocess.CompletedProcess(argv, 0, json.dumps(self.plugins), "")
        if action == "remove":
            if self.remove_error:
                return subprocess.CompletedProcess(argv, 1, "", self.remove_error)
            self.registered.discard(exe)
            return subprocess.CompletedProcess(argv, 0, "", "")
        if action == "get":
            code = 0 if exe in self.registered else 1
        elif exe in self.broken:
            return subprocess.CompletedProcess(argv, 1, "", "config file is locked\n")
        else:
            self.registered.add(exe)
            code = 0
        return subprocess.CompletedProcess(argv, code, "", "")

    def adds(self) -> list[str]:
        return [Path(c[0]).name for c in self.calls if c[2] == "add"]


@pytest.fixture
def claude_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "Claude"
    folder.mkdir()
    return folder


@pytest.fixture
def agents(monkeypatch: pytest.MonkeyPatch, claude_folder: Path) -> FakeAgents:
    fake = FakeAgents()
    monkeypatch.setattr(setup.shutil, "which", fake.which)
    monkeypatch.setattr(setup.subprocess, "run", fake.run)
    # Never write the real browser registry or Claude config from tests.
    monkeypatch.setattr(
        setup.native_host, "register", lambda argv, dry_run=False: "Browser bridge: registered"
    )
    monkeypatch.setattr(setup.claude_desktop, "config_dir", lambda: claude_folder)
    # Output checks below are in English; the Chinese test sets its own.
    monkeypatch.setattr(setup, "_system_language", lambda: "en_US")
    return fake


def test_setup_registers_claude_desktop(
    tmp_mneva_home: Path, agents: FakeAgents, claude_folder: Path
) -> None:
    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    config = json.loads((claude_folder / "claude_desktop_config.json").read_text(encoding="utf-8"))
    assert config["mcpServers"]["mneva"]["env"] == {"MNEVA_MCP_CLIENT": "claude-desktop"}
    assert "reopen it" in result.output


def test_setup_names_both_browsers_and_all_five_sites(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    result = CliRunner().invoke(app, ["setup"])

    for name in ("Chrome", "Edge", "edge://extensions", "ChatGPT", "Claude", "Gemini", "Doubao",
                 "Grok"):
        assert name in result.output


def test_setup_first_step_is_mneva_profile(tmp_mneva_home: Path, agents: FakeAgents) -> None:
    result = CliRunner().invoke(app, ["setup"])

    assert "1. Write your profile: mneva profile" in result.output


def test_setup_registers_the_browser_bridge_and_says_how_to_load_the_extension(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert "Browser bridge: registered" in result.output
    assert "chromewebstore.google.com/detail/eiefdapdimogaeanebgddbjmppjncfoe" in result.output
    assert "microsoftedge.microsoft.com/addons/detail/ongmedlfmhealgekdpdnjdmbkclkmmdd" in (
        result.output
    )
    assert "Load unpacked" in result.output
    # A stable copy, not the package folder (uvx caches get pruned).
    assert str(tmp_mneva_home / "extension") in result.output
    assert (tmp_mneva_home / "extension" / "manifest.json").exists()


def test_failing_browser_bridge_does_not_stop_the_agents(
    tmp_mneva_home: Path, agents: FakeAgents, monkeypatch: pytest.MonkeyPatch
) -> None:
    def locked(argv: list[str], dry_run: bool = False) -> str:
        raise PermissionError("registry is locked")

    monkeypatch.setattr(setup.native_host, "register", locked)

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code != 0
    assert "Browser bridge: failed (registry is locked)" in result.output
    assert "Codex: added" in result.output


def test_setup_registers_every_installed_agent(tmp_mneva_home: Path, agents: FakeAgents) -> None:
    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert agents.adds() == ["claude", "codex"]
    assert "Claude Code: added" in result.output
    assert "Codex: added" in result.output


def test_setup_twice_changes_nothing_the_second_time(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    CliRunner().invoke(app, ["setup"])
    template = tmp_mneva_home / setup.PROFILE_TEMPLATE_NAME
    template.write_text("my own edits", encoding="utf-8")
    agents.calls.clear()

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert agents.adds() == []
    assert "already registered" in result.output
    assert template.read_text(encoding="utf-8") == "my own edits"


def test_setup_skips_agents_that_are_not_installed(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    agents.installed = ("claude",)

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert agents.adds() == ["claude"]
    assert "Codex: not found" in result.output


def test_setup_dry_run_changes_nothing(tmp_mneva_home: Path, agents: FakeAgents) -> None:
    result = CliRunner().invoke(app, ["setup", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert agents.adds() == []
    assert "would run" in result.output
    assert not (tmp_mneva_home / setup.PROFILE_TEMPLATE_NAME).exists()


def test_setup_writes_profile_template(tmp_mneva_home: Path, agents: FakeAgents) -> None:
    result = CliRunner().invoke(app, ["setup"])

    template = tmp_mneva_home / setup.PROFILE_TEMPLATE_NAME
    assert result.exit_code == 0, result.output
    assert "## Who I am" in template.read_text(encoding="utf-8")
    assert str(template) in result.output


def test_setup_writes_the_chinese_template_on_a_chinese_system(
    tmp_mneva_home: Path, agents: FakeAgents, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(setup, "_system_language", lambda: "zh_CN")

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    text = (tmp_mneva_home / setup.PROFILE_TEMPLATE_NAME).read_text(encoding="utf-8")
    assert text == setup.PROFILE_TEMPLATE_ZH
    assert "1. 写你的档案：mneva profile" in result.output  # noqa: RUF001
    assert "Next steps" not in result.output


def test_setup_falls_back_to_english_when_stdout_cannot_print_chinese(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import io

    monkeypatch.setattr(setup, "_system_language", lambda: "zh_CN")
    monkeypatch.setattr(setup.sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="cp1252"))

    text = setup._next_steps(tmp_path / "t.md", tmp_path / "ext")

    assert "Next steps:" in text


def test_one_failing_agent_does_not_stop_the_other(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    agents.broken = ("claude",)

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code != 0
    assert "Claude Code: failed" in result.output
    assert "config file is locked" in result.output
    assert "Codex: added" in result.output


def test_setup_after_upgrade_refreshes_without_the_first_run_guide(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    CliRunner().invoke(app, ["setup"])
    (tmp_mneva_home / "extension" / "content.js").write_text("old", encoding="utf-8")

    result = CliRunner().invoke(app, ["setup", "--after-upgrade"])

    assert result.exit_code == 0, result.output
    assert "Next steps" not in result.output
    # The extension picks up the refreshed copy by itself.
    assert "reloads itself" in result.output
    assert (tmp_mneva_home / "extension" / "content.js").read_text(encoding="utf-8") != "old"


MNEVA_PLUGIN = {"id": "mneva@mneva", "scope": "user", "enabled": True}


def _claude_calls(agents: FakeAgents, action: str) -> list[list[str]]:
    return [c for c in agents.calls if Path(c[0]).name == "claude" and c[2] == action]


@pytest.mark.parametrize(
    "plugin",
    [
        MNEVA_PLUGIN,
        # Installed or uploaded on claude.ai; seen in a real list on 2026-12-18.
        {"id": "mneva@synced", "scope": "synced", "enabled": True},
    ],
)
def test_setup_leaves_claude_code_to_the_mneva_plugin(
    tmp_mneva_home: Path, agents: FakeAgents, plugin: dict[str, Any]
) -> None:
    # Claude Code would otherwise list every mneva tool twice (tested 2026-12-18).
    agents.plugins = [plugin]

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert agents.adds() == ["codex"]
    assert f"Claude Code: uses the mneva plugin ({plugin['id']})" in result.output


def test_setup_removes_its_earlier_claude_code_entry_once_the_plugin_is_there(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    agents.registered.add("claude")
    agents.plugins = [MNEVA_PLUGIN]

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert [c[1:] for c in _claude_calls(agents, "remove")] == [
        ["mcp", "remove", "--scope", "user", "mneva"]
    ]
    assert "removed the separate mneva entry" in result.output


def test_setup_dry_run_with_the_plugin_changes_nothing(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    agents.registered.add("claude")
    agents.plugins = [MNEVA_PLUGIN]

    result = CliRunner().invoke(app, ["setup", "--dry-run"])

    assert result.exit_code == 0, result.output
    assert _claude_calls(agents, "remove") == []
    assert "would run" in result.output and "remove --scope user mneva" in result.output


def test_setup_reports_a_claude_code_entry_it_cannot_remove(
    tmp_mneva_home: Path, agents: FakeAgents
) -> None:
    agents.registered.add("claude")
    agents.plugins = [MNEVA_PLUGIN]
    # mneva sits in another scope (a project's .mcp.json), not the user's.
    agents.remove_error = "No user-scoped MCP server found with name: mneva\n"

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code != 0
    assert "No user-scoped MCP server" in result.output
    assert "claude mcp remove mneva" in result.output


@pytest.mark.parametrize(
    "plugins",
    [
        None,  # Claude Code without plugin commands
        [{"id": "mneva@mneva", "scope": "user", "enabled": False}],
        [{"id": "mneva@mneva", "scope": "project", "enabled": True}],
        [{"id": "mneva-tools@elsewhere", "scope": "user", "enabled": True}],
    ],
)
def test_setup_registers_claude_code_without_an_enabled_user_plugin(
    tmp_mneva_home: Path, agents: FakeAgents, plugins: list[dict[str, Any]] | None
) -> None:
    agents.plugins = plugins

    result = CliRunner().invoke(app, ["setup"])

    assert result.exit_code == 0, result.output
    assert agents.adds() == ["claude", "codex"]
