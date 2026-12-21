"""mneva.org (site/): what the Cloudflare Pages build must guarantee.

The install commands pipe mneva.org/install.* straight into iex and sh, so the
served scripts must be the repo's own bytes, served as text. The page must load
nothing from another host (mainland China blocks Google and GitHub hosts), and
the Chinese headline font is a subset that must cover every headline character.
"""
from __future__ import annotations

import base64
import hashlib
import importlib.util
import re
from pathlib import Path
from types import ModuleType

import pytest

REPO = Path(__file__).resolve().parents[2]
SITE = REPO / "site"
PAGES = ("en/index.html", "zh/index.html")
COMMANDS = ("irm https://mneva.org/install.ps1 | iex", "curl -LsSf https://mneva.org/install.sh | sh")
PAGE_BUDGET_BYTES = 200 * 1024  # spec: first load under 200 KB on slow mainland links


def _site_build() -> ModuleType:
    # site/ is a repo tool, not part of the package.
    spec = importlib.util.spec_from_file_location("site_build", SITE / "build.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return _site_build().build(tmp_path_factory.mktemp("site") / "dist")


def test_install_scripts_are_the_repo_bytes_served_as_text(built: Path) -> None:
    headers = (built / "_headers").read_text(encoding="utf-8")
    for name in ("install.ps1", "install.sh"):
        data = (REPO / "install" / name).read_bytes()
        assert (built / name).read_bytes() == data
        assert re.search(rf"^/{re.escape(name)}\n  Content-Type: text/plain; charset=utf-8$", headers, re.M)
        for page in PAGES:
            assert hashlib.sha256(data).hexdigest() in (built / page).read_text(encoding="utf-8")
    # Without 404.html, Cloudflare Pages serves index.html for unknown paths,
    # and a typo in the URL would pipe a web page into the shell.
    assert (built / "404.html").is_file()


def test_pages_show_the_mneva_org_commands(built: Path) -> None:
    for page in PAGES:
        html = (built / page).read_text(encoding="utf-8")
        for command in COMMANDS:
            assert command in html, (page, command)


def test_pages_quote_the_scripts_real_last_line(built: Path) -> None:
    # "Did it work?" quotes the success line; it must change with the scripts.
    line = "mneva is installed. Open a new terminal to use the mneva command."
    line_zh = "mneva 已经装好。打开一个新的终端窗口，就能使用 mneva 命令。"  # noqa: RUF001
    ps1 = (REPO / "install" / "install.ps1").read_text(encoding="utf-8")
    sh = (REPO / "install" / "install.sh").read_text(encoding="utf-8")
    assert line in ps1 and line in sh
    # install.ps1 holds its Chinese as \u escapes (see the script).
    assert line_zh.encode("ascii", "backslashreplace").decode() in ps1
    assert line_zh in sh
    for page in PAGES:
        assert line in (built / page).read_text(encoding="utf-8"), page
    assert line_zh in (built / "zh/index.html").read_text(encoding="utf-8")


def test_install_ps1_is_ascii() -> None:
    # Windows PowerShell 5.1 reads a script without a BOM, or one served
    # without charset=utf-8, as ANSI: any other character would be garbled.
    text = (REPO / "install" / "install.ps1").read_text(encoding="utf-8")
    assert text.isascii()


def test_pages_send_people_to_the_store_listings(built: Path) -> None:
    # The same listings `mneva setup` prints; developer mode is not a step.
    from mneva.setup import CHROME_STORE_URL, EDGE_STORE_URL

    for page in PAGES:
        html = (built / page).read_text(encoding="utf-8")
        assert f'href="{CHROME_STORE_URL}"' in html, page
        assert f'href="{EDGE_STORE_URL}"' in html, page
    assert "Load unpacked" not in (built / "en/index.html").read_text(encoding="utf-8")


def test_zh_page_has_a_fallback_when_the_chrome_store_is_unreachable(built: Path) -> None:
    # The Chrome Web Store is usually blocked in mainland China. The zh page
    # points there from step 2 and gives Edge plus loading the copy that
    # `mneva setup` puts in ~/.mneva/extension, whose ID the native host allows.
    html = (built / "zh/index.html").read_text(encoding="utf-8")
    assert 'href="#no-chrome-store"' in html
    assert 'id="no-chrome-store"' in html
    assert "chrome://extensions" in html
    assert r"%USERPROFILE%\.mneva\extension" in html  # Windows, pasteable
    assert "~/.mneva/extension" in html  # macOS and Linux
    assert "移除" in html  # drop the hand-loaded copy after a store install


def test_pages_load_nothing_from_other_hosts(built: Path) -> None:
    for path in built.rglob("*"):
        if path.suffix not in {".html", ".css"}:
            continue
        text = path.read_text(encoding="utf-8")
        refs = re.findall(r'<(?:script|link|img)\b[^>]*\b(?:src|href)="([^"]+)"', text) + re.findall(r'url\("([^"]+)"\)', text)
        loaded = [r for r in refs if not r.startswith("/") and not r.startswith("https://mneva.org/")]
        assert loaded == [], (path.name, loaded)
        assert "{{" not in text


def test_csp_allows_exactly_the_inline_scripts(built: Path) -> None:
    hashes = set()
    for path in built.rglob("*.html"):
        for body in re.findall(r"<script>(.*?)</script>", path.read_text(encoding="utf-8"), re.S):
            hashes.add("'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'")
    csp = re.search(r"Content-Security-Policy: (.+)", (built / "_headers").read_text(encoding="utf-8"))
    assert csp and hashes
    assert set(re.findall(r"'sha256-[^']+'", csp.group(1))) == hashes
    assert "unsafe-inline" not in csp.group(1)


def test_chinese_headline_font_covers_every_headline_character() -> None:
    html = (SITE / "src" / "zh" / "index.html").read_text(encoding="utf-8")
    covered = set((SITE / "tools" / "noto-sc-chars.txt").read_text(encoding="utf-8").strip())
    missing = _site_build().display_chars(html) - covered
    assert not missing, f"rerun site/tools/build_fonts.py, the subset lacks: {''.join(sorted(missing))}"


def test_first_load_fits_the_budget(built: Path) -> None:
    # Upper bound: every font, not just the ones a page uses.
    shared = sum(f.stat().st_size for f in [built / "site.css", built / "site.js", *built.glob("fonts/*.woff2")])
    for page in PAGES:
        assert (built / page).stat().st_size + shared < PAGE_BUDGET_BYTES, page
