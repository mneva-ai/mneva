from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from mneva import native_host

LAUNCH = ["C:/py/python.exe", "-m", "mneva.native_host"]


@pytest.fixture
def fake_registry(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    # Never touch the real HKCU from tests.
    registry: dict[str, str] = {}
    monkeypatch.setattr(native_host.sys, "platform", "win32")
    monkeypatch.setattr(native_host, "_registry_get", registry.get)
    monkeypatch.setattr(native_host, "_registry_set", registry.__setitem__)
    return registry


def test_extension_id_is_derived_from_the_committed_public_key() -> None:
    ids = native_host.extension_ids()

    assert ids[0] == "bkffkclmkcjonpablhoeoaejmkkdbchh"
    assert all(len(i) == 32 and set(i) <= set("abcdefghijklmnop") for i in ids)


def test_windows_registers_chrome_edge_and_chromium(
    tmp_mneva_home: Path, fake_registry: dict[str, str]
) -> None:
    line = native_host.register(LAUNCH)

    manifest_path = tmp_mneva_home / "native-host" / f"{native_host.HOST_NAME}.json"
    assert set(fake_registry.values()) == {str(manifest_path)}
    assert {k.split("\\")[1] for k in fake_registry} == {"Google", "Microsoft", "Chromium"}
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["allowed_origins"] == [
        f"chrome-extension://{i}/"
        for i in ("bkffkclmkcjonpablhoeoaejmkkdbchh", *native_host.STORE_EXTENSION_IDS)
    ]
    launcher = Path(manifest["path"])
    assert launcher.name.endswith(".bat")
    assert launcher.read_text(encoding="utf-8").startswith("@echo off")
    assert "C:/py/python.exe -m mneva.native_host" in launcher.read_text(encoding="utf-8")
    assert "registered for Chrome, Edge, Chromium" in line


def test_store_ids_are_well_formed() -> None:
    # A typo here fails silently: the store extension just never connects.
    assert all(re.fullmatch(r"[a-p]{32}", i) for i in native_host.STORE_EXTENSION_IDS)
    assert len(set(native_host.extension_ids())) == len(native_host.extension_ids())


@pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
def test_store_ids_reach_every_browser_manifest(
    tmp_mneva_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    store_id = "a" * 32
    monkeypatch.setattr(native_host, "STORE_EXTENSION_IDS", (store_id,))
    monkeypatch.setattr(native_host.sys, "platform", platform)
    monkeypatch.setattr(native_host, "_registry_get", {}.get)
    monkeypatch.setattr(native_host, "_registry_set", lambda *_: None)
    monkeypatch.setattr(native_host.Path, "home", lambda: tmp_path)
    dirs = native_host._MACOS_PROFILE_DIRS if platform == "darwin" else native_host._LINUX_PROFILE_DIRS
    for rel in dirs.values():
        (tmp_path / rel).mkdir(parents=True)

    native_host.register(LAUNCH)

    host_dir = tmp_mneva_home / "native-host"
    manifests = [host_dir / f"{native_host.HOST_NAME}.json"]
    if platform != "win32":
        manifests += [tmp_path / rel / "NativeMessagingHosts" / f"{native_host.HOST_NAME}.json"
                      for rel in dirs.values()]
    for manifest in manifests:
        origins = json.loads(manifest.read_text(encoding="utf-8"))["allowed_origins"]
        assert origins == [
            "chrome-extension://bkffkclmkcjonpablhoeoaejmkkdbchh/",
            f"chrome-extension://{store_id}/",
        ], manifest


def test_second_run_changes_nothing(tmp_mneva_home: Path, fake_registry: dict[str, str]) -> None:
    native_host.register(LAUNCH)

    assert "already registered" in native_host.register(LAUNCH)


def test_dry_run_writes_nothing(tmp_mneva_home: Path, fake_registry: dict[str, str]) -> None:
    line = native_host.register(LAUNCH, dry_run=True)

    assert "would register" in line
    assert fake_registry == {}
    assert not (tmp_mneva_home / "native-host").exists()


def _files(root: Path) -> list[str]:
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def test_extension_is_copied_to_a_stable_folder_and_kept_in_sync(tmp_mneva_home: Path) -> None:
    path, changed = native_host.install_extension()

    assert path == tmp_mneva_home / "extension" and changed
    shipped = _files(native_host.EXTENSION_DIR)
    # Chrome will not load the copy without the default locale's folder.
    assert "_locales/en/messages.json" in shipped
    assert _files(path) == shipped
    assert native_host.install_extension() == (path, False)

    (path / "old.js").write_text("left over from a previous version", encoding="utf-8")
    (path / "_locales" / "fr").mkdir()
    (path / "_locales" / "fr" / "messages.json").write_text("{}", encoding="utf-8")
    (path / "_locales" / "en" / "messages.json").write_text("edited", encoding="utf-8")

    assert native_host.install_extension()[1] is True
    assert _files(path) == shipped
    assert not (path / "_locales" / "fr").exists()
    assert (path / "_locales" / "en" / "messages.json").read_bytes() == (
        native_host.EXTENSION_DIR / "_locales" / "en" / "messages.json"
    ).read_bytes()


def test_extension_dry_run_copies_nothing(tmp_mneva_home: Path) -> None:
    path, changed = native_host.install_extension(dry_run=True)

    assert changed and not path.exists()


def test_linux_registers_only_installed_browsers(
    tmp_mneva_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(native_host.sys, "platform", "linux")
    monkeypatch.setattr(native_host.Path, "home", lambda: tmp_path)
    (tmp_path / ".config" / "google-chrome").mkdir(parents=True)

    line = native_host.register(LAUNCH)

    hosts = tmp_path / ".config" / "google-chrome" / "NativeMessagingHosts"
    manifest = json.loads((hosts / f"{native_host.HOST_NAME}.json").read_text(encoding="utf-8"))
    assert Path(manifest["path"]).read_text(encoding="utf-8").startswith("#!/bin/sh\nexec ")
    assert not (tmp_path / ".config" / "microsoft-edge").exists()
    assert line.endswith("for Chrome")


@pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
def test_unregister_removes_every_trace_register_left(
    tmp_mneva_home: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    registry: dict[str, str] = {}
    monkeypatch.setattr(native_host.sys, "platform", platform)
    monkeypatch.setattr(native_host, "_registry_get", registry.get)
    monkeypatch.setattr(native_host, "_registry_set", registry.__setitem__)
    monkeypatch.setattr(native_host, "_registry_delete", lambda key: registry.pop(key, None))
    monkeypatch.setattr(native_host.Path, "home", lambda: tmp_path)
    dirs = native_host._MACOS_PROFILE_DIRS if platform == "darwin" else native_host._LINUX_PROFILE_DIRS
    for rel in dirs.values():
        (tmp_path / rel).mkdir(parents=True)
    native_host.register(LAUNCH)

    line = native_host.unregister()

    assert registry == {}
    assert not (tmp_mneva_home / "native-host").exists()
    assert not list(tmp_path.rglob(f"{native_host.HOST_NAME}.json"))
    assert "removed for Chrome, Edge, Chromium" in line
    assert "nothing to remove" in native_host.unregister()


def test_unregister_dry_run_changes_nothing(
    tmp_mneva_home: Path, fake_registry: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(native_host, "_registry_delete", lambda key: fake_registry.pop(key))
    native_host.register(LAUNCH)
    before = dict(fake_registry)

    line = native_host.unregister(dry_run=True)

    assert fake_registry == before
    assert (tmp_mneva_home / "native-host").is_dir()
    assert line.startswith("Browser bridge: would remove")
