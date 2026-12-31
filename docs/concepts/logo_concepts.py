"""Pixel-art concept sheet for mascots and logos. Usage: QT_QPA_PLATFORM=offscreen uv run docs/concepts/logo_concepts.py"""
import itertools
import math
import sys
from pathlib import Path

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter

C = {"k": "#4a4e69", "w": "#f4f1de", "n": "#264653", "g": "#2a9d8f", "c": "#e76f51",
     "y": "#edae49", "a": "#f2b880", "s": "#d8895b", "r": "#d1495b", ".": None}
N = 32


class Grid:
    def __init__(self):
        self.p = [["."] * N for _ in range(N)]

    def set(self, x, y, c):
        if 0 <= round(x) < N and 0 <= round(y) < N:
            self.p[round(y)][round(x)] = c

    def oval(self, cx, cy, rx, ry, c):
        for y in range(N):
            for x in range(N):
                if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                    self.p[y][x] = c

    def box(self, x0, y0, x1, y1, c):
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.set(x, y, c)

    def line(self, pts, c, t=1):
        for (x0, y0), (x1, y1) in itertools.pairwise(pts):
            n = int(max(abs(x1 - x0), abs(y1 - y0))) or 1
            for i in range(n + 1):
                x, y = x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n
                for dx in range(t):
                    for dy in range(t):
                        self.set(x + dx, y + dy, c)

    def ring(self, cx, cy, r, c, t=1.6):
        for y in range(N):
            for x in range(N):
                if r - t < math.hypot(x - cx, y - cy) <= r:
                    self.p[y][x] = c

    def outline(self):
        edge = [(x, y) for y in range(N) for x in range(N) if self.p[y][x] == "." and any(
            0 <= x + a < N and 0 <= y + b < N and self.p[y + b][x + a] not in ".k"
            for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))]
        for x, y in edge:
            self.p[y][x] = "k"

    def eyes(self, *spots):
        for x, y in spots:
            self.box(x, y, x + 1, y + 1, "k")
            self.set(x, y, "w")


def octopus():
    g = Grid()
    for pts in ([(10, 18), (5, 22), (2, 21)], [(12, 19), (9, 26), (5, 27)], [(14, 20), (13, 28)],
                [(17, 20), (18, 28)], [(19, 19), (22, 26), (26, 27)], [(21, 18), (26, 22), (29, 21)]):
        g.line(pts, "c", 2)
    g.oval(16, 13, 8.5, 8, "c")
    g.box(10, 3, 22, 6, "w")
    g.box(9, 7, 23, 8, "n")
    g.set(16, 5, "y")
    g.outline()
    g.eyes((12, 12), (19, 12))
    g.line([(14, 17), (16, 18), (18, 17)], "k")
    return g.p


def turtle():
    g = Grid()
    g.oval(7, 23, 3.5, 2.5, "g")
    g.oval(19, 23, 3.5, 2.5, "g")
    g.oval(13, 18, 11, 7, "n")
    g.oval(13, 16, 8, 4, "g")
    g.oval(25, 14, 5, 5, "g")
    g.line([(25, 9), (25, 5)], "y")
    g.oval(25, 4, 1.5, 1.5, "c")
    g.outline()
    g.eyes((26, 12))
    g.line([(9, 14), (9, 19)], "k")
    g.line([(16, 14), (16, 19)], "k")
    return g.p


def beacon():
    g = Grid()
    g.box(10, 15, 22, 28, "w")
    g.box(10, 18, 22, 20, "c")
    g.box(10, 25, 22, 26, "c")
    g.box(11, 7, 21, 13, "y")
    g.box(9, 14, 23, 15, "n")
    g.box(12, 4, 20, 6, "n")
    g.line([(16, 1), (16, 3)], "n")
    g.line([(3, 8), (8, 9)], "y")
    g.line([(24, 9), (29, 8)], "y")
    g.outline()
    g.eyes((13, 9), (18, 9))
    g.line([(12, 22), (14, 22), (15, 20), (17, 24), (18, 22), (20, 22)], "g")
    return g.p


def dolphin():
    g = Grid()
    g.line([(6, 20), (2, 16)], "g", 3)
    g.line([(6, 21), (2, 26)], "g", 3)
    g.oval(14, 19, 10, 6, "g")
    g.oval(21, 16, 6, 5.5, "g")
    g.box(25, 17, 29, 19, "g")
    g.line([(12, 13), (14, 9), (17, 14)], "g", 2)
    g.oval(17, 22, 7, 2.5, "w")
    g.outline()
    g.eyes((22, 14))
    for r in (4, 7):
        for d in range(-50, 51, 10):
            g.set(23 + r * math.cos(math.radians(d - 45)), 10 + r * math.sin(math.radians(d - 45)), "y")
    return g.p


def nautilus():
    g = Grid()
    g.oval(14, 15, 11, 11, "a")
    for i in range(8):
        g.box(int(14 + 12.5 * math.cos(i * 0.8 + 2)) - 1, int(15 + 12.5 * math.sin(i * 0.8 + 2)) - 1,
              int(14 + 12.5 * math.cos(i * 0.8 + 2)), int(15 + 12.5 * math.sin(i * 0.8 + 2)), "a")
    pts = [(14 + t * 0.62 * math.cos(t / 2.4), 15 + t * 0.62 * math.sin(t / 2.4)) for t in range(18)]
    g.line(pts, "s", 2)
    g.oval(24, 21, 5, 5, "w")
    for y in (25, 27):
        g.line([(25, 23), (30, y)], "c")
    g.outline()
    g.eyes((24, 19))
    return g.p


def wheel():
    g = Grid()
    ends = [(16 + 14 * math.cos(i * math.pi / 4), 16 + 14 * math.sin(i * math.pi / 4)) for i in range(8)]
    for end in ends:
        g.line([(16, 16), end], "n")
    g.ring(16, 16, 11, "n", 2.2)
    for x, y in ends:
        g.oval(x, y, 1.8, 1.8, "g")
    g.oval(16, 16, 6.5, 6.5, "w")
    g.outline()
    g.line([(10, 16), (13, 16), (15, 12), (17, 20), (19, 16), (22, 16)], "c")
    return g.p


def compass():
    g = Grid()
    g.ring(16, 16, 13, "n")
    for i in range(7):
        g.box(16 - i // 3, 4 + i, 16 + i // 3, 4 + i, "c")
        g.box(16 - i // 3, 28 - i, 16 + i // 3, 28 - i, "n")
    g.line([(1, 16), (10, 16), (13, 11), (18, 21), (21, 16), (31, 16)], "g", 2)
    g.outline()
    return g.p


def anchor():
    g = Grid()
    g.ring(16, 5, 3.6, "n")
    g.line([(15, 8), (15, 27)], "n", 3)
    g.line([(9, 11), (23, 11)], "n", 2)
    g.line([(6, 19), (8, 25), (15, 28)], "n", 2)
    g.line([(26, 19), (24, 25), (17, 28)], "n", 2)
    for x, y in ((6, 18), (26, 18), (8, 11), (24, 11)):
        g.oval(x, y, 2.2, 2.2, "g")
    g.outline()
    return g.p


def lighthouse():
    g = Grid()
    for y in range(12, 29):
        half = 3 + (y - 12) // 5
        g.box(10 - half, y, 10 + half, y, "c" if (y // 4) % 2 else "w")
    g.box(8, 8, 12, 11, "y")
    g.box(7, 6, 13, 7, "n")
    nodes = [(21, 4), (21, 14), (28, 9), (28, 19)]
    for a, b in (((13, 9), nodes[0]), ((13, 9), nodes[1]), (nodes[0], nodes[2]),
                 (nodes[1], nodes[2]), (nodes[1], nodes[3])):
        g.line([a, b], "y")
    for x, y in nodes:
        g.oval(x, y, 2, 2, "g")
    g.outline()
    return g.p


def spiral():
    g = Grid()
    pts = [(16, 16)]
    x, y = 16, 16
    for i, step in enumerate([3, 3, 7, 7, 12, 12, 18, 18, 24, 24]):
        dx, dy = ((1, 0), (0, 1), (-1, 0), (0, -1))[i % 4]
        x, y = x + dx * step, y + dy * step
        pts.append((x, y))
    g.line(pts, "g", 2)
    for x, y in (pts[0], pts[-1]):
        g.oval(x + 0.5, y + 0.5, 2.5, 2.5, "c")
    g.outline()
    return g.p


SHEET = [("Mascots", [("A. Inky", octopus()), ("B. Magnus", turtle()), ("C. Beacon", beacon()),
                      ("D. Echo", dolphin()), ("E. Nemi", nautilus())]),
         ("Logos", [("1. Wheel", wheel()), ("2. Compass", compass()), ("3. Anchor", anchor()),
                    ("4. Lighthouse", lighthouse()), ("5. Spiral", spiral())])]


def main(filename="logo-concepts.png"):
    app = QGuiApplication(sys.argv)
    scale, cell, row = 5, 190, 240
    image = QImage(cell * 6, row * len(SHEET), QImage.Format_RGB32)
    image.fill(QColor("#ffffff"))
    paint = QPainter(image)
    for r, (heading, items) in enumerate(SHEET):
        paint.setPen(QColor("#264653"))
        paint.setFont(QFont("Ubuntu", 15, QFont.Bold))
        paint.drawText(15, r * row + 28, heading)
        for i, (name, grid) in enumerate(items):
            left, top = i * cell + 15, r * row + 42
            for y, line in enumerate(grid):
                for x, c in enumerate(line):
                    if C[c]:
                        paint.fillRect(left + x * scale, top + y * scale, scale, scale, QColor(C[c]))
            paint.setPen(QColor("#264653"))
            paint.setFont(QFont("Ubuntu", 12))
            paint.drawText(QRect(left, top + N * scale + 4, N * scale, 24), Qt.AlignCenter, name)
    paint.end()
    target = Path(__file__).with_name(filename)
    if not image.save(str(target)):
        sys.exit(f"could not save {target}")
    print(target)
    del app


if __name__ == "__main__":
    main()
