"""Make bold letters for the pixel fonts that have none: every dot is drawn twice, side by side.

Usage: uv run --no-project --with fonttools scripts/bold_fonts.py
Writes assets/fonts/<name>-Bold.ttf. A font made bold by the system instead has strokes of uneven width.
"""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.ttLib.tables._g_l_y_f import (
    OVERLAP_COMPOUND,
    ROUND_XY_TO_GRID,
    Glyph,
    GlyphComponent,
)

FONTS = Path(__file__).resolve().parent.parent / "assets/fonts"
DOT = 100  # font units


def part(name, x):
    made = GlyphComponent()
    made.glyphName, made.x, made.y, made.flags = name, x, 0, ROUND_XY_TO_GRID | OVERLAP_COMPOUND
    return made


def bold(name):
    font = TTFont(FONTS / f"{name}.ttf")
    glyphs, widths, order = font["glyf"], font["hmtx"], font.getGlyphOrder()
    one_width = "Mono" in name
    font["post"].formatType = 3.0  # no names of glyphs, which would take 1 MB
    for glyph in list(order):
        old, (width, side) = glyphs[glyph], widths[glyph]
        if old.numberOfContours:
            glyphs[f"{glyph}.thin"], widths[f"{glyph}.thin"] = old, (width, side)
            made = Glyph()
            made.numberOfContours, made.components = -1, [part(f"{glyph}.thin", 0), part(f"{glyph}.thin", DOT)]
            glyphs[glyph] = made
        if width:
            widths[glyph] = width if one_width else width + DOT, side
    if "fpgm" not in font:  # a program that does nothing: without any, FreeType would bend the letters to fit
        font["fpgm"] = newTable("fpgm")
        font["fpgm"].program = ttProgram.Program()
        font["fpgm"].program.fromAssembly(["PUSHB[ ]", "0", "POP[ ]"])
    font["OS/2"].usWeightClass = 700
    font["OS/2"].fsSelection = font["OS/2"].fsSelection & ~0x40 | 0x20
    font["head"].macStyle |= 1
    names = font["name"]
    for number in (16, 17, 21, 22, 25):
        names.removeNames(nameID=number)
    for number, text in {1: name, 2: "Bold", 3: f"{name}-Bold; made for Argo Notes", 4: f"{name} Bold", 6: f"{name}-Bold",
                         10: "Modified for Argo Notes: each dot of the regular font is drawn twice."}.items():
        names.removeNames(nameID=number)
        names.setName(text, number, 3, 1, 0x409)
    font.save(FONTS / f"{name}-Bold.ttf")


if __name__ == "__main__":
    with ProcessPoolExecutor(2) as pool:
        list(pool.map(bold, ("Galmuri9", "Galmuri14", "GalmuriMono11")))
