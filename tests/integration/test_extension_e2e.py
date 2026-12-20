"""The real extension, the real native host, a real browser.

Opt-in (MNEVA_E2E_EXTENSION=1) because it needs Playwright's Chromium and a
host registered for Chromium on this machine by `mneva setup`. Page content
is served by Playwright under the real hostnames, so the content script's
match patterns, the service worker and native messaging all run for real
while no account or network is involved. The browser passes MNEVA_HOME on
to the host it starts, so the brief comes from a throwaway profile.
"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from mneva import native_host
from mneva.store import Record, forget_record, write_record

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        os.environ.get("MNEVA_E2E_EXTENSION") != "1", reason="set MNEVA_E2E_EXTENSION=1"
    ),
]

COMPOSER_PAGE = """<!doctype html><html><body>
<form><div class="ProseMirror" contenteditable="true" style="width:600px;height:80px">{text}</div></form>
</body></html>"""
# The first request starts the host: about 8 s on Windows with Python 3.14.
WAIT_MS = 20000


@pytest.fixture
def extension_dir(request: pytest.FixtureRequest, tmp_path: Path, tmp_mneva_home: Path) -> Path:
    variant = getattr(request, "param", None)
    if variant in ("unregistered", "other-id"):
        copy = tmp_path / variant
        shutil.copytree(native_host.EXTENSION_DIR, copy)
        if variant == "unregistered":
            # A host name nobody registered: Chrome's "not found", as on a
            # computer where mneva was never set up. Leaves the real
            # registration alone.
            script = copy / "background.js"
            text = script.read_text(encoding="utf-8")
            script.write_text(text.replace(f'"{native_host.HOST_NAME}"', '"org.mneva.e2e_missing"'), "utf-8")
        else:
            # Without its key the copy gets an ID the host does not allow.
            manifest = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
            del manifest["key"]
            (copy / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        return copy
    if variant != "outdated":
        return native_host.EXTENSION_DIR
    # The browser runs one copy while `mneva setup` has put a newer one where
    # the host reports from.
    loaded = tmp_path / "loaded-extension"
    shutil.copytree(native_host.EXTENSION_DIR, loaded)
    newer = tmp_mneva_home / "extension"
    shutil.copytree(native_host.EXTENSION_DIR, newer)
    manifest = json.loads((newer / "manifest.json").read_text(encoding="utf-8"))
    (newer / "manifest.json").write_text(
        json.dumps({**manifest, "version": "99.0.0"}), encoding="utf-8"
    )
    return loaded


@pytest.fixture
def browser(tmp_path: Path, tmp_mneva_home: Path, extension_dir: Path) -> Iterator[Any]:
    sync_api = pytest.importorskip("playwright.sync_api")
    write_record(
        Record(id="e2e1", scope="profile", lifespan="permanent", tool="cli", body="E2E-PROFILE-我"),
        home=tmp_mneva_home,
    )
    ext = str(extension_dir)
    with sync_api.sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(tmp_path / "chrome-profile"),
            channel="chromium",
            headless=True,
            # English UI whatever the OS language, so the popup text is known.
            args=[f"--disable-extensions-except={ext}", f"--load-extension={ext}", "--lang=en-US"],
            env={**os.environ, "MNEVA_HOME": str(tmp_mneva_home)},
        )
        # As for a real "Load unpacked" user. Without it Chromium disables a
        # command-line extension the moment it reloads itself.
        settings = context.new_page()
        settings.goto("chrome://extensions")
        settings.evaluate(
            "() => new Promise(done => chrome.developerPrivate"
            ".updateProfileConfiguration({inDeveloperMode: true}, done))"
        )
        settings.close()
        yield context
        context.close()


HIDDEN_FIRST_PAGE = """<!doctype html><html><body>
<form><div class="ProseMirror" contenteditable="true" style="display:none"></div></form>
<form><div class="ProseMirror" id="visible" contenteditable="true" style="width:600px;height:80px"></div></form>
</body></html>"""


def _composer_text(
    context: Any, url: str, prefilled: str = "", page_html: str = "", selector: str = ".ProseMirror"
) -> str:
    page = context.new_page()
    body = page_html or COMPOSER_PAGE.format(text=prefilled)
    origin = "/".join(url.split("/")[:3])
    page.route(
        f"{origin}/**",
        lambda route: route.fulfill(content_type="text/html", body=body),
    )
    page.goto(url)
    # Absence is the expected outcome in two of the tests, so a timeout is fine.
    with contextlib.suppress(Exception):
        page.wait_for_function(
            f"() => document.querySelector('{selector}').innerText.includes('E2E-PROFILE')",
            timeout=WAIT_MS,
        )
    text: str = page.inner_text(selector)
    page.close()
    return text


def test_hidden_composer_ahead_of_the_visible_one_is_skipped(browser: Any) -> None:
    # Found in real ChatGPT on 2026-10-16: after "New chat" a zero-size copy
    # of the composer precedes the visible one, and the profile never arrived.
    text = _composer_text(
        browser, "https://chatgpt.com/", page_html=HIDDEN_FIRST_PAGE, selector="#visible"
    )

    assert text.count("E2E-PROFILE-我") == 1


def test_new_chat_gets_the_profile_through_native_messaging(browser: Any) -> None:
    text = _composer_text(browser, "https://chatgpt.com/")

    assert text.count("E2E-PROFILE-我") == 1


def test_existing_chat_is_left_alone(browser: Any) -> None:
    assert "E2E-PROFILE" not in _composer_text(browser, "https://chatgpt.com/c/some-chat")


def test_composer_with_text_is_left_alone(browser: Any) -> None:
    text = _composer_text(browser, "https://chatgpt.com/", prefilled="my own question")

    assert text == "my own question"


TEXTAREA_PAGE = """<!doctype html><html><body>
<textarea id="box" style="width:600px;height:80px"></textarea></body></html>"""
# Kimi's editor (Lexical) takes a line break only as a beforeinput event;
# a plain contenteditable ignores a synthetic one, so this fixture plays the
# editor's part. Without the event the lines would run together.
KIMI_PAGE = """<!doctype html><html><body>
<div class="chat-input-editor" id="box" contenteditable="true" style="width:600px;height:80px"></div>
<script>
document.getElementById("box").addEventListener("beforeinput", (e) => {
  if (e.inputType === "insertLineBreak" && !e.isTrusted) document.execCommand("insertLineBreak");
});
</script></body></html>"""
# Doubao's composer as seen on 2026-12-10 (logged in): a tiptap editor inside
# data-testid="chat_input_input". The larger decoy field stands in for any
# other text box the page may add, which the old largest-field guess would pick.
DOUBAO_PAGE = """<!doctype html><html><body>
<textarea style="width:900px;height:400px"></textarea>
<div data-testid="chat_input_input"><div class="tiptap ProseMirror" id="box"
 contenteditable="true" style="width:600px;height:80px"></div></div></body></html>"""
MAINLAND_SITES = [
    ("https://chat.deepseek.com/", "https://chat.deepseek.com/a/chat/s/1234", TEXTAREA_PAGE),
    ("https://www.doubao.com/chat/", "https://www.doubao.com/chat/1234", DOUBAO_PAGE),
    ("https://www.kimi.com/", "https://www.kimi.com/chat/1234", KIMI_PAGE),
    ("https://www.kimi.ai/", "https://www.kimi.ai/chat/1234", KIMI_PAGE),
]


def _box_text(context: Any, url: str, html: str) -> str:
    page = context.new_page()
    origin = "/".join(url.split("/")[:3])
    page.route(f"{origin}/**", lambda route: route.fulfill(content_type="text/html", body=html))
    page.goto(url)
    read = "() => { const b = document.getElementById('box'); return b.value ?? b.innerText; }"
    with contextlib.suppress(Exception):
        page.wait_for_function(f"() => ({read})().includes('E2E-PROFILE')", timeout=WAIT_MS)
    text: str = page.evaluate(read)
    page.close()
    return text


def test_signed_out_chatgpt_textarea_gets_the_profile(browser: Any) -> None:
    # Found in real ChatGPT on 2026-12-01: signed out, the chat box is a
    # plain textarea, not the ProseMirror editor a signed-in user gets.
    page = '<!doctype html><html><body><form><textarea id="box"></textarea></form></body></html>'

    assert _box_text(browser, "https://chatgpt.com/", page).count("E2E-PROFILE-我") == 1


@pytest.mark.parametrize(("new_chat", "old_chat", "html"), MAINLAND_SITES)
def test_mainland_sites_get_the_profile_once_with_its_line_breaks(
    browser: Any, new_chat: str, old_chat: str, html: str
) -> None:
    text = _box_text(browser, new_chat, html)

    assert text.count("E2E-PROFILE-我") == 1
    # The brief is a heading plus the record; joined lines would mean the
    # editor dropped every "\n".
    assert len([line for line in text.splitlines() if line.strip()]) >= 2, text
    assert "E2E-PROFILE" not in _box_text(browser, old_chat, html)


def _extension_url(context: Any, path: str) -> str:
    worker = _service_worker(context)
    return worker.url.rsplit("/", 1)[0] + "/" + path


def test_popup_says_connected_and_shows_the_last_insert(browser: Any) -> None:
    assert _composer_text(browser, "https://chatgpt.com/").count("E2E-PROFILE") == 1
    popup = browser.new_page()
    popup.goto(_extension_url(browser, "popup.html"))
    popup.wait_for_function("() => document.getElementById('status').className === 'ok'", timeout=WAIT_MS)

    assert popup.inner_text("#status").startswith("Connected to mneva ")
    assert "Profile added" in popup.inner_text("#sites")


def test_missing_chat_box_shows_in_the_popup(browser: Any) -> None:
    page = browser.new_page()
    page.route("https://claude.ai/**", lambda r: r.fulfill(content_type="text/html", body="<p>changed</p>"))
    page.goto("https://claude.ai/new")
    page.wait_for_timeout(23000)  # the content script waits 20 s after load for a chat box
    popup = browser.new_page()
    popup.goto(_extension_url(browser, "popup.html"))
    popup.wait_for_selector("#sites small.bad", timeout=WAIT_MS)

    assert "Chat box not found" in popup.inner_text("#sites")


def _save_browser_profile(context: Any, page: Any, text: str) -> None:
    page.fill("#section-0", text)
    page.click("#save")
    page.wait_for_selector("#result:not([hidden])", timeout=WAIT_MS)


@pytest.mark.parametrize("extension_dir", ["unregistered"], indirect=True)
def test_without_mneva_the_profile_page_opens_and_its_profile_reaches_new_chats(browser: Any) -> None:
    page = next((p for p in browser.pages if p.url.endswith("/profile.html")), None)
    if page is None:
        page = browser.wait_for_event("page", timeout=WAIT_MS)
    page.wait_for_selector("#section-5", timeout=WAIT_MS)
    assert page.inner_text("h1") == "Your profile"
    assert page.inner_text("label[for=section-0]") == "Who I am"
    assert "irm https://mneva.org/install.ps1 | iex" in page.inner_text("body")

    popup = browser.new_page()
    popup.goto(_extension_url(browser, "popup.html"))
    popup.wait_for_selector("#browser-profile:not([hidden])", timeout=WAIT_MS)
    assert popup.inner_text("#edit") == "Write your profile"
    popup.close()

    _save_browser_profile(browser, page, "E2E-PROFILE-browser, written in the extension")
    assert page.is_visible("#pin")

    text = _composer_text(browser, "https://chatgpt.com/")
    assert text.count("E2E-PROFILE-browser") == 1
    assert text.startswith("About me (from my mneva profile).")
    # Sections left at their hint are not sent.
    assert "Current priorities" not in text

    popup = browser.new_page()
    popup.goto(_extension_url(browser, "popup.html"))
    popup.wait_for_selector("#browser-profile:not([hidden])", timeout=WAIT_MS)
    assert popup.inner_text("#status") == "Using the profile saved in this browser."
    assert popup.get_attribute("#status", "class") == ""
    assert popup.is_visible("#export")


def test_export_downloads_the_saved_profile(browser: Any) -> None:
    page = browser.new_page()
    page.goto(_extension_url(browser, "profile.html"))
    page.wait_for_selector("#section-5", timeout=WAIT_MS)
    _save_browser_profile(browser, page, "E2E-PROFILE-export 我")
    with page.expect_download(timeout=WAIT_MS) as download:
        page.click("#export")

    assert download.value.suggested_filename == "mneva-profile.md"
    text = Path(download.value.path()).read_text(encoding="utf-8")
    assert text.startswith("## Who I am\nE2E-PROFILE-export 我\n\n## What I'm working on")


def test_a_just_installed_program_with_no_profile_keeps_the_browser_one(
    browser: Any, tmp_mneva_home: Path
) -> None:
    # The program answers, but its profile is empty: chats must not go blank
    # before the user saves the browser profile as Markdown files.
    forget_record("e2e1", home=tmp_mneva_home)
    page = browser.new_page()
    page.goto(_extension_url(browser, "profile.html"))
    page.wait_for_selector("#section-5", timeout=WAIT_MS)
    _save_browser_profile(browser, page, "E2E-PROFILE-browser")
    assert page.is_hidden("#host-note")

    text = _composer_text(browser, "https://chatgpt.com/")

    assert text.count("E2E-PROFILE-browser") == 1


def test_the_programs_profile_wins_over_one_saved_in_the_browser(browser: Any) -> None:
    page = browser.new_page()
    page.goto(_extension_url(browser, "profile.html"))
    page.wait_for_selector("#host-note:not([hidden])", timeout=WAIT_MS)
    _save_browser_profile(browser, page, "E2E-PROFILE-browser")

    text = _composer_text(browser, "https://chatgpt.com/")

    assert text.count("E2E-PROFILE-我") == 1
    assert "E2E-PROFILE-browser" not in text


@pytest.mark.parametrize("extension_dir", ["other-id"], indirect=True)
def test_extension_the_host_does_not_allow_is_told_to_upgrade(browser: Any) -> None:
    # What a store install meets on a computer with an older mneva: the
    # registered host lists only the IDs that version knew.
    popup = browser.new_page()
    popup.goto(_extension_url(browser, "popup.html"))
    popup.wait_for_function("() => document.getElementById('status').className === 'bad'", timeout=WAIT_MS)

    assert "mneva upgrade" in popup.inner_text("#status")
    assert not [p for p in browser.pages if p.url.endswith("/profile.html")]


def _service_worker(context: Any) -> Any:
    if context.service_workers:
        return context.service_workers[0]
    return context.wait_for_event("serviceworker", timeout=WAIT_MS)


@pytest.mark.parametrize("extension_dir", ["outdated"], indirect=True)
def test_outdated_extension_reloads_once_and_open_tabs_keep_working(browser: Any) -> None:
    page = browser.new_page()
    page.route(
        "https://chatgpt.com/**",
        lambda route: route.fulfill(content_type="text/html", body=COMPOSER_PAGE.format(text="")),
    )
    page.goto("https://chatgpt.com/")
    page.wait_for_function(
        "() => document.querySelector('.ProseMirror').innerText.includes('E2E-PROFILE')",
        timeout=WAIT_MS,
    )
    old_worker = _service_worker(browser)
    # The brief arrived, so the reply carried 99.0.0 and a reload follows.
    for _ in range(WAIT_MS // 250):
        if browser.service_workers and browser.service_workers[0] is not old_worker:
            break
        page.wait_for_timeout(250)
    worker = _service_worker(browser)
    assert worker is not old_worker, "the extension did not reload"
    assert worker.evaluate("chrome.storage.local.get('reloadedFor')") == {"reloadedFor": "99.0.0"}

    # Same tab, "New chat" without a page load: the reloaded extension must
    # still put the profile in.
    page.evaluate(
        """() => {
            history.pushState({}, "", "/c/old-chat");
            setTimeout(() => {
                document.querySelector('.ProseMirror').innerText = "";
                history.pushState({}, "", "/");
            }, 1200);
        }"""
    )
    page.wait_for_function(
        "() => location.pathname === '/'"
        " && document.querySelector('.ProseMirror').innerText.includes('E2E-PROFILE')",
        timeout=WAIT_MS,
    )
    # The loaded copy still is not 99.0.0, and it must not reload again.
    page.wait_for_timeout(3000)
    assert browser.service_workers == [worker]


# ChatGPT's personalization page as measured on 2026-12-06, reduced to the
# field the extension fills. The field arrives after the load event, as in
# the real single-page app.
SETTINGS_PAGE = """<!doctype html><html><body><script>
setTimeout(() => {
  const box = document.createElement("textarea");
  box.id = "chatgpt-personalization-more-about-you";
  box.value = "My own rules.";
  document.body.append(box);
}, 1000);
</script></body></html>"""


def _popup(context: Any) -> Any:
    page = context.new_page()
    page.goto(f"chrome-extension://{native_host.extension_ids()[0]}/popup.html")
    page.wait_for_selector("#settings:not([hidden])", timeout=WAIT_MS)
    return page


def test_settings_fill_keeps_the_users_text_on_chatgpt(browser: Any) -> None:
    # A tab the extension opens itself escapes Playwright's routing and would
    # load the real site, so the test serves the page in its own tab and runs
    # the fill step on it; opening the tab is the only part left out.
    page = browser.new_page()
    page.route(
        "https://chatgpt.com/**",
        lambda route: route.fulfill(content_type="text/html", body=SETTINGS_PAGE),
    )
    page.goto("https://chatgpt.com/settings/personalization?instructions=chatgpt")
    worker = browser.service_workers[0] if browser.service_workers else browser.wait_for_event("serviceworker")
    reply = worker.evaluate(
        """async () => {
          const [tab] = await chrome.tabs.query({ url: "https://chatgpt.com/settings/*" });
          return fillTab(SETTINGS.chatgpt, tab.id);
        }"""
    )
    text: str = page.input_value("#chatgpt-personalization-more-about-you")

    assert reply["ok"] is True and reply["records"] == 1
    assert text.startswith("My own rules.\n\n")
    assert text.count("E2E-PROFILE-我") == 1
    assert text.rstrip().endswith("[end of mneva profile]")


def test_settings_button_for_claude_hands_over_the_text(browser: Any) -> None:
    browser.route("https://claude.ai/**", lambda route: route.fulfill(content_type="text/html", body=""))
    popup = _popup(browser)
    popup.click("#settings button[data-site=claude]")
    popup.wait_for_function(
        "() => !['', 'Opening the settings page…'].includes(document.getElementById('settings-result').innerText)",
        timeout=WAIT_MS,
    )
    result = popup.locator("#settings-result")

    # Headless Chromium may refuse the clipboard; then the text is shown to copy.
    assert result.get_attribute("class") != "bad"
    if result.locator("textarea").count():
        assert "E2E-PROFILE-我" in result.locator("textarea").input_value()
    else:
        assert result.inner_text().startswith("Copied.")
