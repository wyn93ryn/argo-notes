"""For the tests of the planner: a page of it, and a hand on its sheet of cells."""
from datetime import date

from planner import model
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

DAY = date(2026, 12, 30)
FILE = "notes/Planner/2026/2026-12-30.md"
HEAD = """---
title: "2026-12-30 Wednesday"
created: 2026-12-30
library: medicine
---

# 2026-12-30 Wednesday

"""
PAGE = HEAD + """## Grid

- [x] **A1** call the lab
- **C1** ![[assets/pixel/coffee.svg|16]] 09:30 with **Kim**
- [ ] **A2** 논문 읽기
- **AB3:AD4** merged
- **B6:C6**

## Lines

- **AB3:AD3** above, thick, red
- **B9:C9** above, thin, ink
- **D9** above, dashed, ink
- **A201** above, dotted, teal
- **B2:B4** left, double, gold
- **BA1** left, thin, blue
"""


def put(root, text=PAGE, file=FILE):
    (root / file).parent.mkdir(parents=True, exist_ok=True)
    (root / file).write_text(text, encoding="utf-8")
    return root / file


def key(paper, *keys, shift=False, control=False):
    for one in keys:
        QTest.keyClick(paper.writer, one, (Qt.ShiftModifier if shift else Qt.NoModifier) | (Qt.ControlModifier if control else Qt.NoModifier))


def middle(paper, at):
    row, column = model.place(at)
    return paper.rect_of((row, column, row, column)).center()


def drag(paper, first, last):
    screen = paper.viewport()
    QTest.mousePress(screen, Qt.LeftButton, pos=middle(paper, first))
    QTest.mouseMove(screen, middle(paper, last))
    QTest.mouseRelease(screen, Qt.LeftButton, pos=middle(paper, last))


def area(paper):
    return model.area(*paper.box())


def entries(menu):
    found = {}
    for action in menu.actions():
        if action.menu():
            inside = entries(action.menu())
            found |= inside | {f"{action.text().partition(':')[0]}>{x}": y for x, y in inside.items() if ">" not in x}
        else:
            found[action.text().partition("\t")[0]] = action
    return found
