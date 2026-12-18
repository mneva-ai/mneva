from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from mneva import native_host, setup, uninstall
from mneva.cli import app
from mneva.upgrade import UV_TOOL

LAUNCH = ["C:/py/python.exe", "-m", "mneva.native_host"]
OTHER_SERVER = {"command": "other", "args": []}


class FakeAgents:
    """Stands in for the `claude` and `codex` CLIs.

    `registered` holds the executables that have mneva; `sticky` holds the
    ones whose `mcp remove` reports success but leaves the entry in place
    (Claude Code with mneva in a second scope).
    """

    def __init__(self, registered: tuple[str, ...] = ("claude", "codex")) -> None:
        self.registered = set(registered)
        self.sticky: set[str] = set()
        # What `claude plugin list --json` prints.
        self.plugins: list[dict[str, Any]] = []
        self.calls: list[list[str]] = []

    def which(self, name: str) -> str | None:
        return f"/bin/{name}" if name in ("claude", "codex") else None

    def run(self, argv: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
        self.calls.append(argv)
        exe = Path(argv[0]).name
        if argv[1] == "plugin":
            return subprocess.CompletedProcess(argv, 0, json.dumps(self.plugins), "")
        if argv[2] == "get":
            return subprocess.CompletedProcess(argv, 0 if exe in self.registered else 1, "", "")
        if argv[2] == "remove" and exe not in self.sticky:
            self.registered.discard(exe)
        return subprocess.CompletedProcess(argv, 0, "", "")

    def removes(self) -> list[list[str]]:
        return [c for c in self.calls if c[2] == "remove"]


@pytest.fixture
def agents(monkeypatch: pytest.MonkeyPatch) -> FakeAgents:
    fake = FakeAgents()
    monkeypatch.setattr(setup.shutil, "which", fake.which)
    monkeypatch.setattr(setup.subprocess, "run", fake.run)
    return fake


@pytest.fixture
def registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    # Never touch the real HKCU from tests.
    fake: dict[str, str] = {}
    monkeypatch.setattr(native_host.sys, "platform", "win32")
    monkeypatch.setattr(native_host, "_registry_get", fake.get)
    monkeypatch.setattr(native_host, "_registry_set", fake.__setitem__)
    monkeypatch.setattr(native_host, "_registry_delete", lambda key: fake.pop(key, None))
    return fake


@pytest.fixture
def claude_config(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    folder = tmp_path / "Claude"
    folder.mkdir()
    monkeypatch.setattr(uninstall.claude_desktop, "config_dir", lambda: folder)
    path = folder / "claude_desktop_config.json"
    path.write_text(
        json.dumps({"mcpServers": {"mneva": {"command": "py"}, "other": OTHER_SERVER}, "theme": "dark"}),
        encoding="utf-8",
    )
    return path


@pytest.fixture
def installed(
    tmp_mneva_home: Path,
    agents: FakeAgents,
    registry: dict[str, str],
    claude_config: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Path:
    """A home as `mneva setup` leaves it, plus one memory."""
    monkeypatch.setattr(uninstall, "detect_install_method", lambda: UV_TOOL)
    native_host.register(LAUNCH)
    native_host.install_extension()
    (tmp_mneva_home / "store").mkdir(exist_ok=True)
    (tmp_mneva_home / "store" / "m1.md").write_text("---\nid: m1\n---\nhello\n", encoding="utf-8")
    (tmp_mneva_home / "profile-template.md").write_text("## Who I am\n", encoding="utf-8")
    return tmp_mneva_home


def test_uninstall_removes_what_setup_added_and_keeps_the_store(
    installed: Path, agents: FakeAgents, registry: dict[str, str], claude_config: Path
) -> None:
    result = CliRunner().invoke(app, ["uninstall"])

    assert result.exit_code == 0, result.output
    assert agents.registered == set()
    assert agents.removes() == [
        ["/bin/claude", "mcp", "remove", "--scope", "user", "mneva"],
        ["/bin/codex", "mcp", "remove", "mneva"],
    ]
    config = json.loads(claude_config.read_text(encoding="utf-8"))
    assert config == {"mcpServers": {"other": OTHER_SERVER}, "theme": "dark"}
    assert registry == {}
    assert not (installed / "native-host").exists()
    assert not (installed / "extension").exists()
    assert (installed / "store" / "m1.md").exists()
    assert (installed / "profile-template.md").exists()
    assert "uv tool uninstall mneva" in result.output
    assert "chrome://extensions" in result.output
    assert "mneva uninstall --purge" in result.output


def test_second_run_finds_nothing_to_remove(installed: Path) -> None:
    CliRunner().invoke(app, ["uninstall"])

    result = CliRunner().invoke(app, ["uninstall"])

    assert result.exit_code == 0, result.output
    assert result.output.count("nothing to remove") >= 4


def test_entry_that_survives_remove_is_reported(installed: Path, agents: FakeAgents) -> None:
    agents.sticky.add("claude")

    result = CliRunner().invoke(app, ["uninstall"])

    assert result.exit_code != 0
    assert "Claude Code: still registered; remove it yourself: claude mcp remove mneva\n" in (
        result.output
    )


def test_unreadable_claude_config_is_left_alone(installed: Path, claude_config: Path) -> None:
    claude_config.write_text("{oops", encoding="utf-8")

    result = CliRunner().invoke(app, ["uninstall"])

    assert result.exit_code != 0
    assert claude_config.read_text(encoding="utf-8") == "{oops"
    assert not (installed / "extension").exists()  # the other steps still ran


def test_purge_without_the_typed_word_changes_nothing(
    installed: Path, agents: FakeAgents, registry: dict[str, str]
) -> None:
    result = CliRunner().invoke(app, ["uninstall", "--purge"], input="yes\n")

    assert result.exit_code != 0
    assert str(installed) in result.output
    assert "nothing was changed" in result.output
    assert agents.removes() == []
    assert registry
    assert (installed / "extension").is_dir()


def test_purge_deletes_the_whole_home(installed: Path, registry: dict[str, str]) -> None:
    result = CliRunner().invoke(app, ["uninstall", "--purge"], input="delete\n")

    assert result.exit_code == 0, result.output
    assert not installed.exists()
    assert registry == {}
    assert "--purge" not in result.output.split("Still to do")[-1]


def test_locked_home_tells_the_user_to_close_the_apps(
    installed: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_rmtree = shutil.rmtree

    def rmtree(path: Path, *args: Any, **kwargs: Any) -> None:
        if Path(path) == installed:
            raise PermissionError(32, "The process cannot access the file", str(path))
        real_rmtree(path, *args, **kwargs)

    monkeypatch.setattr(uninstall.shutil, "rmtree", rmtree)

    result = CliRunner().invoke(app, ["uninstall", "--purge"], input="delete\n")

    assert result.exit_code != 0
    assert "Close Claude Code, Codex and the Claude desktop app" in result.output
    assert installed.exists()


def test_dry_run_changes_nothing(
    installed: Path, agents: FakeAgents, registry: dict[str, str], claude_config: Path
) -> None:
    before = claude_config.read_text(encoding="utf-8")

    result = CliRunner().invoke(app, ["uninstall", "--dry-run", "--purge"])

    assert result.exit_code == 0, result.output
    assert agents.removes() == []
    assert agents.registered == {"claude", "codex"}
    assert claude_config.read_text(encoding="utf-8") == before
    assert registry
    assert (installed / "extension").is_dir()
    assert f"would delete {installed}" in result.output


@pytest.mark.parametrize("args", [["uninstall"], ["uninstall", "--dry-run"]])
def test_uninstall_names_the_claude_plugin_but_leaves_it_to_the_user(
    installed: Path, agents: FakeAgents, args: list[str]
) -> None:
    agents.plugins = [{"id": "mneva@mneva", "scope": "user", "enabled": True}]

    result = CliRunner().invoke(app, args)

    assert result.exit_code == 0, result.output
    assert "claude plugin uninstall mneva@mneva" in result.output
    assert not [c for c in agents.calls if c[1:3] == ["plugin", "uninstall"]]


def test_uninstall_without_the_plugin_does_not_mention_it(installed: Path) -> None:
    result = CliRunner().invoke(app, ["uninstall"])

    assert "claude plugin uninstall" not in result.output
