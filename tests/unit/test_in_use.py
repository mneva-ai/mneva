"""Tests for moving files that Windows holds open out of an upgrade's way."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from mneva import in_use, upgrade
from mneva.in_use import FileInUseError, moved_aside
from mneva.upgrade import PIP, PIPX, UV_TOOL, UVX, files_to_move, source_checkout

windows_only = pytest.mark.skipif(os.name != "nt", reason="only Windows locks running files")


def _leftovers(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if in_use.ASIDE in p.name]


# --- moved_aside ----------------------------------------------------------


def test_replaced_file_keeps_the_new_content(tmp_path: Path) -> None:
    path = tmp_path / "mneva.exe"
    path.write_text("old")
    with moved_aside([path]):
        assert not path.exists()
        path.write_text("new")
    assert path.read_text() == "new"


def test_file_the_tool_did_not_replace_comes_back(tmp_path: Path) -> None:
    path = tmp_path / "rpds.pyd"
    path.write_text("old")
    with moved_aside([path]):
        pass
    assert path.read_text() == "old"
    assert _leftovers(tmp_path) == []


def test_files_come_back_when_the_tool_fails(tmp_path: Path) -> None:
    path = tmp_path / "mneva.exe"
    path.write_text("old")
    with pytest.raises(RuntimeError), moved_aside([path]):
        raise RuntimeError
    assert path.read_text() == "old"


def test_one_unmovable_file_puts_the_others_back(tmp_path: Path) -> None:
    path = tmp_path / "a.pyd"
    path.write_text("old")
    stuck = tmp_path / "missing.exe"
    with pytest.raises(FileInUseError) as caught, moved_aside([path, stuck]):
        raise AssertionError("the tool must not run")
    assert str(stuck) in str(caught.value)
    assert path.read_text() == "old"


# --- files_to_move --------------------------------------------------------


@pytest.fixture
def install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A tool environment plus the folder its launchers are in."""
    for name in ("bin/mneva.exe", "bin/mneva-mcp.exe", "bin/other.exe",
                 "env/Lib/site-packages/a/a.pyd", "env/Lib/site-packages/b.libs/b.dll",
                 "env/Lib/site-packages/c/c.py", "env/Scripts/python.exe"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    monkeypatch.setattr(in_use, "WINDOWS", True)
    monkeypatch.setattr(in_use, "_is_in_use", lambda _path: True)
    monkeypatch.setattr(sys, "prefix", str(tmp_path / "env"))
    # The generated launchers strip ".exe" from argv[0].
    monkeypatch.setattr(sys, "argv", [str(tmp_path / "bin" / "mneva"), "upgrade"])
    return tmp_path


def _names(paths: list[Path]) -> set[str]:
    return {p.name for p in paths}


def test_uv_tool_covers_launchers_and_loaded_libraries(install: Path) -> None:
    assert _names(files_to_move(UV_TOOL)) == {"mneva.exe", "mneva-mcp.exe", "a.pyd", "b.dll"}


def test_pip_covers_only_the_launchers(install: Path) -> None:
    # Its site-packages can belong to other programs, and pip moves loaded
    # libraries out of the way itself.
    assert _names(files_to_move(PIP)) == {"mneva.exe", "mneva-mcp.exe"}


@pytest.mark.parametrize("method", [PIPX, UVX])
def test_pipx_and_uvx_need_no_help(install: Path, method: str) -> None:
    assert files_to_move(method) == []


def test_nothing_to_move_off_windows(install: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(in_use, "WINDOWS", False)
    assert files_to_move(UV_TOOL) == []


def test_run_as_a_module_has_no_launcher(install: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", [str(install / "bin" / "cli.py"), "upgrade"])
    assert files_to_move(PIP) == []


def test_files_an_earlier_upgrade_left_are_deleted(install: Path) -> None:
    for folder in ("bin", "env/Lib/site-packages/a"):
        (install / folder / f"old.exe{in_use.ASIDE}123").write_text("x")
    files_to_move(UV_TOOL)
    assert _leftovers(install) == []


@windows_only
def test_a_running_program_is_in_use_and_can_be_moved(tmp_path: Path) -> None:
    exe = tmp_path / "mneva.exe"
    shutil.copy(Path(os.environ["SYSTEMROOT"]) / "System32" / "ping.exe", exe)
    assert not in_use._is_in_use(exe)
    running = subprocess.Popen(  # noqa: S603
        [exe, "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL
    )
    try:
        assert in_use._is_in_use(exe)
        with pytest.raises(PermissionError):
            exe.write_text("new")
        with moved_aside([exe]):
            exe.write_text("new")
        assert exe.read_text() == "new"
    finally:
        running.kill()
        running.wait()


def test_a_file_that_is_gone_is_not_in_use(tmp_path: Path) -> None:
    assert not in_use._is_in_use(tmp_path / "gone.pyd")


# --- source_checkout ------------------------------------------------------


def test_source_checkout_is_found_by_its_pyproject(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = tmp_path / "src" / "mneva" / "upgrade.py"
    monkeypatch.setattr(upgrade, "__file__", str(module))
    assert source_checkout() is None
    (tmp_path / "pyproject.toml").write_text("")
    assert source_checkout() == tmp_path
