"""What the user can choose in Settings: the themes, each for light and for dark, and how letters look."""
import functools
import re
import sys
from dataclasses import dataclass, fields
from pathlib import Path

from PySide6.QtGui import QFontDatabase

DAWN = {"base": "#faf4ed", "surface": "#fffaf3", "overlay": "#f2e9e1", "muted": "#9893a5", "subtle": "#797593",
        "text": "#575279", "love": "#b4637a", "gold": "#ea9d34", "rose": "#d7827e", "pine": "#286983",
        "foam": "#56949f", "iris": "#907aa9", "low": "#f4ede8", "med": "#dfdad9", "high": "#cecacd"}
MOON = {"base": "#232136", "surface": "#2a273f", "overlay": "#393552", "muted": "#6e6a86", "subtle": "#908caa",
        "text": "#e0def4", "love": "#eb6f92", "gold": "#f6c177", "rose": "#ea9a97", "pine": "#3e8fb0",
        "foam": "#9ccfd8", "iris": "#c4a7e7", "low": "#2a283e", "med": "#44415a", "high": "#56526e"}
# The names are those of Rosé Pine. In light, links are pine and the mascot is foam; in dark it is the other way round.
LATTE = {"base": "#e6e9ef", "surface": "#eff1f5", "overlay": "#dce0e8", "muted": "#9ca0b0", "subtle": "#6c6f85",
         "text": "#4c4f69", "love": "#d20f39", "gold": "#df8e1d", "rose": "#dd7878", "pine": "#1a5ae0",
         "foam": "#179299", "iris": "#8839ef", "low": "#e6e9ef", "med": "#ccd0da", "high": "#bcc0cc"}
MOCHA = {"base": "#181825", "surface": "#1e1e2e", "overlay": "#313244", "muted": "#6c7086", "subtle": "#9399b2",
         "text": "#cdd6f4", "love": "#f38ba8", "gold": "#f9e2af", "rose": "#fab387", "pine": "#74c7ec",
         "foam": "#94e2d5", "iris": "#cba6f7", "low": "#262637", "med": "#45475a", "high": "#585b70"}
GRUVBOX_LIGHT = {"base": "#f2e5bc", "surface": "#fbf1c7", "overlay": "#ebdbb2", "muted": "#a89984", "subtle": "#7c6f64",
                 "text": "#3c3836", "love": "#cc241d", "gold": "#d79921", "rose": "#d65d0e", "pine": "#076678",
                 "foam": "#689d6a", "iris": "#8f3f71", "low": "#f2e5bc", "med": "#ebdbb2", "high": "#d5c4a1"}
GRUVBOX_DARK = {"base": "#1d2021", "surface": "#282828", "overlay": "#3c3836", "muted": "#7c6f64", "subtle": "#a89984",
                "text": "#ebdbb2", "love": "#fb4934", "gold": "#fabd2f", "rose": "#fe8019", "pine": "#689d6a",
                "foam": "#83a598", "iris": "#d3869b", "low": "#32302f", "med": "#504945", "high": "#665c54"}
# Plain grays; theme.py puts the system's accent color in place of rose and of the links.
PLAIN_DARK = {"base": "#222226", "surface": "#2e2e32", "overlay": "#3d3d42", "muted": "#77767b", "subtle": "#a5a4aa",
              "text": "#f0f0f0", "love": "#ff7b63", "gold": "#f5c211", "rose": "#3584e4", "pine": "#2190a4",
              "foam": "#78aeed", "iris": "#c061cb", "low": "#363639", "med": "#4a4a50", "high": "#5e5c64"}
THEMES = {"rose-pine": ("Rosé Pine", DAWN, MOON), "catppuccin": ("Catppuccin", LATTE, MOCHA),
          "gruvbox": ("Gruvbox", GRUVBOX_LIGHT, GRUVBOX_DARK), "system": ("System colors", DAWN, PLAIN_DARK)}
SHADES = {"system": "Match system", "light": "Light", "dark": "Dark"}
SIZES = (10, 11, 12, 13, 14, 15, 16, 18, 20, 22, 24, 28)
STYLES = {"regular": "Regular", "italic": "Italic", "bold": "Bold", "bold-italic": "Bold italic"}
LETTERS = {"pixel": "Pixel (Galmuri)", "smooth": "Smooth"}
WEIGHTS = re.compile(r" (Thin|Hairline|ExtraLight|Light|DemiLight|Medium|SemiBold|Semibold|ExtraBold|Heavy|Black)$")

# Pixel letters are sharp only at the size they are drawn for, or at whole multiples of it.
# Size in pixels -> (font, the size of an ordinary font that looks as large).
PIXEL = {10: ("Galmuri9", 8.5), 12: ("Galmuri11", 13.5), 15: ("Galmuri14", 16.5), 20: ("Galmuri9", 21),
         24: ("Galmuri11", 27), 30: ("Galmuri14", 33), 36: ("Galmuri11", 40)}
PIXEL_CODE = {12: ("GalmuriMono11", 13.5), 24: ("GalmuriMono11", 27)}


@functools.cache
def pixel_fonts():
    """The families in assets/fonts, once they can be used; empty if any is missing."""
    found = set()
    for path in sorted((Path(__file__).resolve().parents[2] / "assets/fonts").glob("*.ttf")):
        found.update(QFontDatabase.applicationFontFamilies(QFontDatabase.addApplicationFont(str(path))))
    return found if {x for x, _ in (PIXEL | PIXEL_CODE).values()} <= found else set()


def pixel_font(size, bold=False, code=False):
    """(font, size) of the pixel letters that look most like this size; of two, the larger."""
    # Bold, the letters of 20 have dots so wide that they run together.
    sizes = PIXEL_CODE if code else {x: y for x, y in PIXEL.items() if not (bold and x == 20)}
    best = min(sizes, key=lambda x: (abs(sizes[x][1] - size), -x))
    return sizes[best][0], best


def system_font():
    return QFontDatabase.systemFont(QFontDatabase.GeneralFont).family()


def families():
    """The fonts for Latin or Korean text; not each weight of a font that is there itself."""
    every = [x for x in QFontDatabase.families() if x not in pixel_fonts()]
    found = {}
    for name in every:
        if {QFontDatabase.Latin, QFontDatabase.Korean}.isdisjoint(QFontDatabase.writingSystems(name)):
            continue
        if WEIGHTS.search(name) and WEIGHTS.sub("", name) in every:
            continue
        found.setdefault(name.partition(" [")[0], name)  # some have their maker in brackets, and are there twice
    return list(found.values())


@dataclass(frozen=True)
class Look:
    theme: str = "rose-pine"
    shade: str = "system"
    font: str = "DejaVu Sans" if sys.platform.startswith("linux") else ""  # "" is that of the system
    size: int = 14  # of the text of pages and notes, in pixels
    style: str = "regular"
    letters: str = "pixel"

    @classmethod
    def read(cls, kept):
        """From the settings. What is missing or cannot be is as at first."""
        usual = cls()
        allowed = {"theme": THEMES, "shade": SHADES, "size": SIZES, "style": STYLES, "letters": LETTERS}

        def fits(name, value):
            if type(value) is not type(getattr(usual, name)):
                return False
            return value in allowed[name] if name in allowed else not value or value in QFontDatabase.families()
        return cls(**{x.name: kept[x.name] for x in fields(cls) if x.name in kept and fits(x.name, kept[x.name])})
