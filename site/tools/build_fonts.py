"""Subset the site's fonts into site/src/fonts (run by hand, output is committed).

Needs fonttools and brotli, kept out of mneva's own dependencies:
    python -m venv <scratch>/venv && <scratch>/venv/Scripts/pip install fonttools brotli
    <scratch>/venv/Scripts/python site/tools/build_fonts.py --src <dir>

<dir> mirrors github.com/google/fonts/tree/main/ofl for four families, each
font file next to its OFL.txt:
    bricolagegrotesque/BricolageGrotesque[opsz,wdth,wght].ttf
    sourcesans3/SourceSans3[wght].ttf
    jetbrainsmono/JetBrainsMono[wght].ttf
    notosanssc/NotoSansSC[wght].ttf

Rerun whenever the zh headlines change: the Chinese display subset holds only
the characters those headlines use (tests/unit/test_site.py checks this).
"""

from __future__ import annotations

import argparse
import io
import shutil
import sys
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

SITE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SITE))
from build import display_chars  # noqa: E402

OUT = SITE / "src" / "fonts"
ZH_CHARS = SITE / "tools" / "noto-sc-chars.txt"

LATIN = (
    list(range(0x20, 0x7F)) + list(range(0xA0, 0x100))
    + list(range(0x2018, 0x2020)) + [0x2026, 0x2122, 0x2190, 0x2191, 0x2192, 0x2713]
)
# The display face sets only fixed headline copy, so it needs no accented letters.
DISPLAY_LATIN = [*range(0x20, 0x7F), 0xB7, 0x2018, 0x2019, 0x201C, 0x201D, 0x2026]
# Name records that carry the family name. Source Sans 3 reserves "Source" for
# modified versions (OFL 1.1, Reserved Font Name), so the subset is renamed.
FAMILY_NAME_IDS = {1, 3, 4, 6, 16, 17, 18, 21, 22, 25}


def _instance(path: Path, axes: dict[str, float | tuple[float, float]]) -> TTFont:
    font = instancer.instantiateVariableFont(TTFont(path), axes)
    buffer = io.BytesIO()  # save and reload: the subsetter trips on lazily loaded gvar data otherwise
    font.save(buffer)
    buffer.seek(0)
    return TTFont(buffer)


def _subset(font: TTFont, unicodes: list[int], out: Path) -> None:
    options = subset.Options()
    options.flavor = "woff2"
    options.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.hinting = False
    subsetter = subset.Subsetter(options)
    subsetter.populate(unicodes=unicodes)
    subsetter.subset(font)
    font.flavor = "woff2"
    font.save(out)
    print(f"{out.name}: {out.stat().st_size / 1024:.1f} KB")


def _rename(font: TTFont, old: str, new: str) -> None:
    for record in font["name"].names:
        text = record.toUnicode()
        renamed = text.replace(old, new).replace(old.replace(" ", ""), new.replace(" ", ""))
        if renamed != text:
            record.string = renamed
    for record in font["name"].names:
        if (record.nameID in FAMILY_NAME_IDS or record.nameID >= 256) and "Source" in record.toUnicode():
            raise SystemExit(f"name record {record.nameID} still says Source: {record.toUnicode()}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--src", type=Path, required=True)
    src = parser.parse_args().src
    OUT.mkdir(parents=True, exist_ok=True)

    font = _instance(src / "bricolagegrotesque" / "BricolageGrotesque[opsz,wdth,wght].ttf", {"wght": (700, 800), "wdth": (75, 90), "opsz": 96})
    _subset(font, DISPLAY_LATIN, OUT / "bricolage-latin.woff2")

    font = _instance(src / "sourcesans3" / "SourceSans3[wght].ttf", {"wght": (400, 600)})
    _rename(font, "Source Sans 3", "mneva Text")
    _subset(font, LATIN, OUT / "mneva-text-latin.woff2")

    font = _instance(src / "jetbrainsmono" / "JetBrainsMono[wght].ttf", {"wght": 400})
    _subset(font, LATIN, OUT / "jetbrains-mono-latin.woff2")

    chars = display_chars((SITE / "src" / "zh" / "index.html").read_text(encoding="utf-8"))
    font = _instance(src / "notosanssc" / "NotoSansSC[wght].ttf", {"wght": 900})
    _subset(font, sorted(ord(c) for c in chars), OUT / "noto-sc-display.woff2")
    ZH_CHARS.write_text("".join(sorted(chars)) + "\n", encoding="utf-8")

    for family, name in [("bricolagegrotesque", "BricolageGrotesque"), ("sourcesans3", "SourceSans3"),
                         ("jetbrainsmono", "JetBrainsMono"), ("notosanssc", "NotoSansSC")]:
        shutil.copyfile(src / family / "OFL.txt", OUT / f"OFL-{name}.txt")


if __name__ == "__main__":
    main()
