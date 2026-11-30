"""The browser extension reloads itself only when its manifest version changes.

Chrome keeps running the files it loaded until the extension reloads, and the
extension decides to reload by comparing manifest versions. A change to any
extension file without a version bump would therefore never reach users.
"""
from __future__ import annotations

import hashlib
import json

from mneva.native_host import EXTENSION_DIR

VERSION = "0.4.0"
FILES_SHA256 = "77cc9e1fab766e5219118966c8cc070c24908256c760aa9ac5f703e8d7fcc345"


def _files_sha256() -> str:
    digest = hashlib.sha256()
    # Every file, translations in _locales/ included.
    for path in sorted(p for p in EXTENSION_DIR.rglob("*") if p.is_file()):
        name = path.relative_to(EXTENSION_DIR).as_posix()
        digest.update(name.encode("utf-8") + b"\0" + path.read_bytes().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def test_extension_changes_come_with_a_version_bump() -> None:
    manifest = json.loads((EXTENSION_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert (manifest["version"], _files_sha256()) == (VERSION, FILES_SHA256), (
        "Extension files changed. Bump the version in extension/manifest.json, "
        "then set VERSION and FILES_SHA256 in this test to the new values."
    )


def test_host_permissions_cover_exactly_the_content_script_sites() -> None:
    # Needed to put the content script back into open tabs after a reload;
    # any wider and Chrome asks the user for more than the extension uses.
    manifest = json.loads((EXTENSION_DIR / "manifest.json").read_text(encoding="utf-8"))
    sites = [m for script in manifest["content_scripts"] for m in script["matches"]]
    assert manifest["host_permissions"] == sites
