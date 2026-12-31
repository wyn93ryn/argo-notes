"""Greco-Roman concept sheet. Usage: QT_QPA_PLATFORM=offscreen uv run docs/concepts/myth_concepts.py"""
import math

import logo_concepts as lc
from logo_concepts import Grid


def hippocampus():
    g = Grid()
    g.line([(17, 14), (15, 19), (16, 23), (19, 26), (18, 29), (14, 30), (11, 28), (11, 25), (14, 24)], "g", 3)
    g.oval(17, 16, 5, 6, "g")
    g.oval(18, 8, 6, 5.5, "g")
    g.box(23, 9, 29, 11, "g")
    for x, y in ((12, 4), (10, 8), (10, 12), (11, 16)):
        g.oval(x, y, 2.5, 2.5, "c")
    g.line([(16, 3), (16, 1)], "y", 2)
    g.line([(20, 3), (21, 1)], "y", 2)
    g.oval(19, 18, 2.5, 4, "w")
    g.outline()
    g.eyes((20, 7))
    return g.p


def talos():
    g = Grid()
    g.box(11, 24, 14, 29, "s")
    g.box(18, 24, 21, 29, "s")
    g.box(9, 16, 23, 23, "y")
    g.box(5, 16, 7, 23, "s")
    g.box(25, 16, 27, 23, "s")
    g.oval(16, 10, 8, 6.5, "y")
    g.box(15, 1, 17, 4, "c")
    g.box(10, 3, 22, 4, "c")
    g.box(10, 9, 22, 12, "n")
    g.oval(16, 19, 2.5, 2.5, "g")
    g.outline()
    g.set(13, 10, "w")
    g.set(19, 10, "w")
    return g.p


def owl():
    g = Grid()
    g.oval(16, 18, 10, 11, "s")
    g.line([(8, 11), (6, 4), (12, 8)], "s", 3)
    g.line([(23, 11), (25, 4), (19, 8)], "s", 3)
    g.oval(16, 22, 6, 7, "a")
    g.oval(11.5, 13, 4.5, 4.5, "w")
    g.oval(20.5, 13, 4.5, 4.5, "w")
    g.box(15, 16, 17, 18, "y")
    g.box(4, 29, 28, 30, "n")
    g.outline()
    g.eyes((11, 12), (20, 12))
    for x, y in ((14, 22), (18, 22), (16, 25)):
        g.line([(x - 1, y - 1), (x, y), (x + 1, y - 1)], "s")
    return g.p


def triton():
    g = Grid()
    g.line([(15, 19), (17, 24), (22, 27), (27, 24)], "g", 4)
    g.line([(28, 24), (30, 19)], "g", 2)
    g.line([(29, 25), (31, 29)], "g", 2)
    g.box(12, 14, 19, 20, "a")
    g.oval(15, 8, 5.5, 5.5, "a")
    g.oval(15, 4, 6, 3, "n")
    g.line([(19, 15), (23, 12)], "a", 2)
    g.oval(26, 10, 4, 3, "w")
    g.line([(5, 6), (5, 28)], "y", 2)
    g.line([(1, 3), (1, 9), (10, 9), (10, 3)], "y")
    g.line([(12, 16), (7, 17)], "a", 2)
    g.outline()
    g.eyes((12, 7), (17, 7))
    return g.p


def asclepius():
    g = Grid()
    g.line([(15, 2), (15, 30)], "s", 3)
    g.line([(20, 7), (11, 11), (21, 16), (11, 21), (19, 26)], "g", 2)
    g.oval(22, 6, 3, 2.5, "g")
    for y, x in ((13, 4), (20, 27)):
        g.line([(15, y), (x, y)], "n")
        g.oval(x, y, 2, 2, "y")
    g.outline()
    g.set(23, 5, "k")
    return g.p


def hygieia():
    g = Grid()
    g.oval(16, 15, 11, 7, "y")
    g.box(3, 6, 29, 13, ".")
    g.box(5, 13, 27, 14, "y")
    g.box(14, 21, 18, 27, "y")
    g.box(9, 28, 23, 29, "y")
    g.line([(19, 26), (12, 23), (19, 19)], "g", 2)
    g.line([(8, 12), (8, 7), (13, 4), (19, 5)], "g", 2)
    g.oval(21, 6, 3.5, 2.5, "g")
    g.outline()
    g.set(22, 5, "k")
    g.line([(25, 7), (28, 8)], "c")
    return g.p


def trident():
    g = Grid()
    g.line([(15, 4), (15, 30)], "n", 3)
    g.line([(6, 6), (6, 14), (10, 17), (22, 17), (25, 14), (25, 6)], "n", 2)
    for x, y in ((6, 5), (16, 3), (26, 5)):
        g.oval(x, y, 2.5, 2.5, "g")
    g.line([(9, 24), (12, 24), (14, 21), (17, 27), (19, 24), (23, 24)], "c")
    g.outline()
    return g.p


def argo():
    g = Grid()
    g.line([(16, 3), (16, 21)], "s", 2)
    g.box(8, 6, 25, 16, "w")
    g.box(8, 10, 25, 11, "c")
    g.line([(3, 19), (7, 25), (24, 25), (29, 17)], "s", 3)
    g.box(7, 22, 25, 26, "s")
    g.box(3, 16, 5, 19, "y")
    g.line([(2, 29), (6, 28), (10, 30), (14, 28), (18, 30), (22, 28), (26, 30), (30, 28)], "g")
    g.outline()
    g.eyes((23, 22))
    return g.p


def dioscuri():
    g = Grid()
    for cx, cy, r, c in ((10, 11, 9, "y"), (23, 21, 7, "c")):
        for i in range(4):
            a = i * math.pi / 2
            for t in range(r):
                for w in range(-((r - t) // 3), (r - t) // 3 + 1):
                    g.set(cx + t * math.cos(a) - w * math.sin(a), cy + t * math.sin(a) + w * math.cos(a), c)
    g.line([(14, 15), (19, 18)], "g")
    g.outline()
    return g.p


lc.SHEET = [("Mascots", [("G. Hippocampus", hippocampus()), ("H. Talos", talos()),
                         ("I. Athena's owl", owl()), ("J. Triton", triton())]),
            ("Logos", [("6. Asclepius", asclepius()), ("7. Hygieia", hygieia()), ("8. Trident", trident()),
                       ("9. Argo", argo()), ("10. Dioscuri", dioscuri())])]


if __name__ == "__main__":
    lc.main("myth-concepts.png")
