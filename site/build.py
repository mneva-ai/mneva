"""Build mneva.org into site/dist (Cloudflare Pages output directory).

Standard library only, so the Cloudflare build image needs nothing installed:
    python site/build.py            # writes site/dist
    python site/build.py --out DIR

What it does beyond copying site/src:
- copies install/install.ps1 and install/install.sh byte for byte, so `install/`
  stays the only source of the scripts (spec E-ARCH-3) and fills each script's
  sha256 into the pages;
- adds ?v=<content hash> to font URLs, because fonts are cached as immutable;
- writes the sha256 of every inline <script> into the CSP in _headers.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

SITE = Path(__file__).resolve().parent
SRC = SITE / "src"
INSTALL = SITE.parent / "install"
SCRIPTS = ("install.ps1", "install.sh")
TEXT_SUFFIXES = {".html", ".css"}

# Elements set in the Chinese display face on the zh page (site.css,
# html:lang(zh-CN) rules). The Noto Sans SC subset must cover their text.
DISPLAY_TAGS = {"h1", "h2", "h3"}
DISPLAY_CLASSES = {"works", "empty-note"}
_VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
_INLINE_SCRIPT = re.compile(r"<script>(.*?)</script>", re.S)


class _DisplayText(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.open: list[bool] = []
        self.chars: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _VOID:
            return
        classes = set((dict(attrs).get("class") or "").split())
        self.open.append(tag in DISPLAY_TAGS or bool(classes & DISPLAY_CLASSES))

    def handle_endtag(self, tag: str) -> None:
        if tag not in _VOID and self.open:
            self.open.pop()

    def handle_data(self, data: str) -> None:
        if any(self.open):
            self.chars.update(ch for ch in data if not ch.isspace())


def display_chars(html: str) -> set[str]:
    """Characters inside display elements, for the Chinese headline font subset."""
    parser = _DisplayText()
    parser.feed(html)
    return parser.chars


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build(out: Path = SITE / "dist") -> Path:
    # Empty the folder rather than delete it: Windows refuses to remove a folder
    # that a process (a local preview server, a shell) has open.
    out.mkdir(parents=True, exist_ok=True)
    for child in out.iterdir():
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()
    shutil.copytree(SRC, out, dirs_exist_ok=True)

    script_sha = {}
    for name in SCRIPTS:
        data = (INSTALL / name).read_bytes()
        (out / name).write_bytes(data)
        script_sha[name] = _digest(data)

    font_urls = {
        f"/fonts/{font.name}": f"/fonts/{font.name}?v={_digest(font.read_bytes())[:10]}"
        for font in (out / "fonts").glob("*.woff2")
    }

    inline_hashes: set[str] = set()
    for page in out.rglob("*"):
        if page.suffix not in TEXT_SUFFIXES:
            continue
        text = page.read_text(encoding="utf-8")
        for name, sha in script_sha.items():
            text = text.replace(f"{{{{sha256:{name}}}}}", sha)
        for plain, versioned in font_urls.items():
            text = text.replace(f'"{plain}"', f'"{versioned}"')
        if "{{" in text:
            raise ValueError(f"unfilled placeholder in {page.relative_to(out)}")
        for body in _INLINE_SCRIPT.findall(text):
            digest = base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode()
            inline_hashes.add(f"'sha256-{digest}'")
        page.write_text(text, encoding="utf-8", newline="\n")

    headers = out / "_headers"
    text = headers.read_text(encoding="utf-8")
    text = text.replace("{{csp_script_hashes}}", " ".join(sorted(inline_hashes)))
    headers.write_text(text, encoding="utf-8", newline="\n")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=SITE / "dist")
    out = build(parser.parse_args().out)
    size = sum(f.stat().st_size for f in out.rglob("*") if f.is_file())
    print(f"built {out} ({size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
