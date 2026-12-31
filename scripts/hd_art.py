"""Make the pictures of the app from those of pixel_art.py, in the manner of HD-2D games (stdlib only).

Usage: uv run scripts/hd_art.py
There the figures are simple and the world around them (app/look/scene.py, app/look/theme.py) has depth and light.
So every figure keeps to the same rules: flat colors, one shade below, one small light at the upper left,
one outline, and whole dots. A PNG keeps for each dot its color and tone as a number, so that the app can
exchange the colors for those of its theme. See index() and tone().
"""
import struct
import zlib
from pathlib import Path

from pixel_art import ICONS, PALETTE, symbols

OUT = Path("assets/hd")
LETTERS = "kwasrgyb"
TONES = 7  # 3 is the color itself
SHADE, FLAT, LIGHT_DOT = 2, 3, 5
SHADOW, LIGHT = (38, 28, 74), (255, 243, 214)  # shadows turn violet, lights turn warm
MIX = (0.66, 0.42, 0.2, 0, 0.2, 0.42, 0.7)


def index(letter, tone):
    """The number of a color in the PNG; 0 is transparent."""
    return 1 + LETTERS.index(letter) * TONES + tone


def tone(color, number):
    """(red, green, blue) in one of the seven tones."""
    goal = SHADOW if number < 3 else LIGHT
    return tuple(round(x + (y - x) * MIX[number]) for x, y in zip(color, goal, strict=True))


def rgb(color):
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def symbol(rows):
    """A symbol of 16 by 16 dots with the light and shade of the mascot."""
    size = len(rows)

    def at(x, y):
        return rows[y][x] if 0 <= x < size and 0 <= y < size else "."

    def number(x, y):
        letter = at(x, y)
        if letter in ".k":
            return index("k", FLAT) if letter == "k" else 0
        above, below, left = at(x, y - 1), at(x, y + 1), at(x - 1, y)
        if below in ".k" and above == at(x, y - 2) == letter:
            return index(letter, SHADE)
        corner = above in ".k" and left in ".k" and at(x + 1, y) == below == at(x + 1, y + 1) == letter
        return index(letter, LIGHT_DOT if corner and letter != "w" else FLAT)
    return [[number(x, y) for x in range(size)] for y in range(size)]


def outlined(dots, size):
    """The numbers of a figure, given as {(x, y): (letter, tone)}, with its outline."""
    out = [[0] * size for _ in range(size)]
    for y in range(size):
        for x in range(size):
            if (x, y) in dots:
                out[y][x] = index(*dots[x, y])
            elif any((x + dx, y + dy) in dots for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                out[y][x] = index("k", FLAT)
    return out


def mascot():
    """The hippocampus, simple and round: flat colors, a big head, a big eye and a small wing."""
    size, dots = 32, {}

    def ball(x, y, rx, ry, letter):
        for py in range(size):
            for px in range(size):
                nx, ny = (px + 0.5 - x) / rx, (py + 0.5 - y) / ry
                if nx * nx + ny * ny <= 1:
                    dots[px, py] = letter, 3

    def row(x, y, text, letter, tone=3):
        """Dots drawn by hand, where the text has an x."""
        for i, line in enumerate(text.split("/")):
            for j, dot in enumerate(line):
                if dot == "x":
                    dots[x + j, y + i] = letter, tone
    # Wing and mane, behind the body
    row(2, 14, "x......../xx......./xxx...xxx/xxxxxxxxx/xxxxxxxxx/.xxxxxxxx/.x.xx.xxx/....x..xx", "y")
    for x, y in ((9, 6), (7.5, 10), (8.5, 14)):
        ball(x, y, 2.5, 2.5, "r")
    # Curled tail, body and belly
    ball(15, 26.5, 5, 3.6, "g")
    ball(14.5, 20, 5, 5.5, "g")
    row(14, 26, "xxx/x..", "k")
    row(16, 17, ".xx/xxx/xxx/xxx/xxx/.xx", "w")
    row(16, 19, "xxx/.../xxx", "y")
    # Head, snout and crown
    ball(16, 10, 7.5, 7, "g")
    row(22, 10, ".....xx/xxxxxxx/xxxxxxx/xxxxxxx/.....xx", "g")
    row(13, 1, "x...x/xx.xx/xx.xx", "y")
    # Shade below, in one step, and a small light on the head
    for (x, y), (letter, _) in list(dots.items()):
        if letter == "g" and dots.get((x, y + 1), " ")[0] not in "gwkr":
            dots[x, y] = letter, 2
    row(11, 5, ".xx/x..", "g", 5)
    # Eye with a light, and a blush
    row(17, 7, ".xx./xxxx/xxxx/xxxx/xxxx/.xx.", "k", 0)
    row(17, 8, "xx/xx", "w")
    row(14, 13, "xxx", "r", 4)

    return outlined(dots, size)


def claude(works=False):
    """The creature of Claude Code: a block with two eyes, two arms and four legs. works: in the middle of a step."""
    size, dots, up = 32, {}, 1 if works else 0

    def block(x, y, w, h, letter="a", tone=FLAT):
        for py in range(y, y + h):
            for px in range(x, x + w):
                dots[px, py] = letter, tone
    for number, x in enumerate((7, 11, 18, 22)):
        short = 2 if works and number % 2 else 0
        block(x, 23 - up, 3, 7 + up - short)
        block(x, 29 - short, 3, 1, tone=SHADE)
    for x, y in ((2, 15 - 4 * up), (26, 15)):
        block(x, y, 4, 4)
        block(x, y + 3, 4, 1, tone=SHADE)
    block(6, 8 - up, 20, 16)
    block(6, 23 - up, 20, 1, tone=SHADE)
    block(8, 10 - up, 2, 1, tone=LIGHT_DOT)
    block(7, 11 - up, 1, 1, tone=LIGHT_DOT)
    for x in (10, 19):
        block(x, 12 - up, 3, 5, "k", 0)
        block(x, 12 - up, 1, 2, "w")
    for x in (8, 21):
        block(x, 18 - up, 3, 1, "r", 4)
    return outlined(dots, size)


def pictures():
    """Every picture by its name."""
    return ({name: symbol(rows) for name, rows in (ICONS | symbols()).items()}
            | {"mascot": mascot(), "claude-rests": claude(), "claude-works": claude(works=True)})


def png(numbers):
    """An indexed PNG in the colors of pixel_art.py."""
    colors = b"\0\0\0" + b"".join(bytes(tone(rgb(PALETTE[x]), n)) for x in LETTERS for n in range(TONES))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))
    head = struct.pack(">IIBBBBB", len(numbers[0]), len(numbers), 8, 3, 0, 0, 0)
    raw = b"".join(b"\0" + bytes(row) for row in numbers)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"PLTE", colors) + chunk(b"tRNS", b"\0")
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    art = pictures()
    OUT.mkdir(parents=True, exist_ok=True)
    for name, numbers in art.items():
        (OUT / f"{name}.png").write_bytes(png(numbers))
    print(f"wrote {len(art)} PNGs to {OUT}")


if __name__ == "__main__":
    main()
