"""The extension's site list is written out in six places; they must agree.

The manifest grants the permissions, content.js knows how to insert on each
site, the popup lists them, and the privacy policy and store listing tell
reviewers and users which sites the extension touches. A site missing from
content.js does nothing silently; one missing from the docs fails review.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from mneva.native_host import EXTENSION_DIR

REPO = Path(__file__).resolve().parents[2]
LOCALES = EXTENSION_DIR / "_locales"


def _manifest() -> dict:
    return json.loads((EXTENSION_DIR / "manifest.json").read_text(encoding="utf-8"))


def _manifest_hosts() -> set[str]:
    return {re.fullmatch(r"https://([^/]+)/\*", m).group(1) for m in _manifest()["host_permissions"]}  # type: ignore[union-attr]


def _quoted_hosts(path: Path) -> set[str]:
    # Keys of the SITES tables: "host": {...}, "host": "Name", SITES["host"] = ...
    text = path.read_text(encoding="utf-8")
    return set(re.findall(r'"([a-z0-9-]+(?:\.[a-z0-9-]+)+)"\s*(?::|\]\s*=)', text))


def test_content_script_and_popup_cover_exactly_the_manifest_sites() -> None:
    hosts = _manifest_hosts()
    assert {"chat.deepseek.com", "www.kimi.com", "www.doubao.com"} <= hosts
    assert _quoted_hosts(EXTENSION_DIR / "content.js") == hosts
    assert _quoted_hosts(EXTENSION_DIR / "popup.js") == hosts


def test_privacy_policy_and_store_listing_name_every_site() -> None:
    for doc in (REPO / "docs" / "privacy.md", REPO / "store" / "listing.md"):
        text = doc.read_text(encoding="utf-8")
        missing = [h for h in sorted(_manifest_hosts()) if h not in text]
        assert not missing, (doc.name, missing)


def _messages(lang: str) -> dict[str, dict]:
    return json.loads((LOCALES / lang / "messages.json").read_text(encoding="utf-8"))


def test_chinese_translation_has_the_same_messages_and_placeholders() -> None:
    en, zh = _messages("en"), _messages("zh_CN")
    assert set(zh) == set(en)
    for key, entry in en.items():
        assert set(entry.get("placeholders", {})) == set(zh[key].get("placeholders", {})), key
        for name in entry.get("placeholders", {}):
            assert f"${name.upper()}$" in zh[key]["message"], key


def test_every_message_the_extension_uses_exists() -> None:
    used = set(re.findall(r"__MSG_(\w+)__", json.dumps(_manifest())))
    for path in EXTENSION_DIR.glob("*.js"):
        text = path.read_text(encoding="utf-8")
        used |= set(re.findall(r'(?:getMessage|\bt)\("(\w+)"', text))
        # background.js maps error codes to message names in a table.
        used |= set(re.findall(r':\s*"(status\w+)"', text))
    for path in EXTENSION_DIR.glob("*.html"):
        used |= set(re.findall(r'data-i18n="(\w+)"', path.read_text(encoding="utf-8")))
    assert {"statusNotInstalled", "statusTooOld", "statusConnected", "profileTitle", "importDone"} <= used
    assert used <= set(_messages("en")), used - set(_messages("en"))
