"""The sheet of cells: choosing, writing, boxes, symbols, merging, lines and copying."""
import random

from look.looks import Look
from planner import editing, model, painting, sheet
from planner.model import Cell, Sheet
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QInputMethodEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from sheets import area, drag, key, middle


def test_choosing_with_the_mouse(paper):
    drag(paper, "D6", "B3")
    assert area(paper) == "B3:D6"
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, Qt.ShiftModifier, middle(paper, "F8"))
    assert area(paper) == "D6:F8"
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=middle(paper, "C2"))
    assert area(paper) == "C2"
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=QPoint(middle(paper, "C1").x(), 5))
    assert area(paper) == "C1:C200"
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=QPoint(5, middle(paper, "A4").y()))
    assert area(paper) == "A4:AZ4"


def test_choosing_with_the_keyboard(paper):
    key(paper, Qt.Key_Right, Qt.Key_Down)
    key(paper, Qt.Key_Right, Qt.Key_Right, Qt.Key_Down, shift=True)
    assert area(paper) == "B2:D3"
    key(paper, Qt.Key_Left, Qt.Key_Left, Qt.Key_Left, shift=True)
    assert area(paper) == "A2:B3"
    key(paper, Qt.Key_Tab)
    assert area(paper) == "C2"
    key(paper, Qt.Key_Up, Qt.Key_Up, Qt.Key_Up)
    assert area(paper) == "C1"
    key(paper, Qt.Key_PageDown)
    assert paper.active[0] > 10 and paper.verticalScrollBar().value() > 0
    key(paper, Qt.Key_Home, control=True)
    assert area(paper) == "A1" and paper.verticalScrollBar().value() == 0
    key(paper, Qt.Key_A, control=True)
    assert area(paper) == "A1:AZ200"


def test_the_keyboard_can_leave_the_sheet(paper):
    assert paper.window().focusWidget() is paper.writer
    key(paper, Qt.Key_Backtab)
    assert paper.window().focusWidget() is not paper.writer


def test_writing(paper):
    QTest.keyClicks(paper.writer, "one")
    key(paper, Qt.Key_Tab)
    QTest.keyClicks(paper.writer, "two")
    key(paper, Qt.Key_Return)
    assert paper.sheet.cells == {(0, 0): Cell("one"), (0, 1): Cell("two")} and paper.active == (1, 1)
    key(paper, Qt.Key_Up, Qt.Key_F2)
    QTest.keyClicks(paper.writer, " more")
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=middle(paper, "D9"))
    assert paper.sheet.cells[0, 1].text == "two more" and area(paper) == "D9"
    QTest.mouseDClick(paper.viewport(), Qt.LeftButton, pos=middle(paper, "A1"))
    QTest.keyClicks(paper.writer, "x")
    key(paper, Qt.Key_Escape)
    assert paper.sheet.cells[0, 0].text == "one"
    key(paper, Qt.Key_Delete)
    assert (0, 0) not in paper.sheet.cells
    key(paper, Qt.Key_Z, control=True)
    assert paper.sheet.cells[0, 0].text == "one"
    key(paper, Qt.Key_Y, control=True)
    assert (0, 0) not in paper.sheet.cells


def test_korean_is_not_lost_at_the_first_letter(paper):
    for text, done in (("ㅎ", ""), ("하", ""), ("한", ""), ("ㄱ", "한"), ("글", ""), ("", "글")):
        event = QInputMethodEvent(text, [])
        event.setCommitString(done)
        QApplication.sendEvent(paper.writer, event)
        assert paper.writer.writing
    key(paper, Qt.Key_Return)
    assert paper.sheet.cells[0, 0].text == "한글"


def test_boxes_to_tick(paper):
    drag(paper, "B2", "D2")
    paper.toggle_tasks()
    assert [x.task for x in paper.sheet.cells.values()] == [False] * 3
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=middle(paper, "C2"))
    assert paper.sheet.cells[1, 2].task and area(paper) == "C2"
    drag(paper, "C2", "D2")
    assert paper.sheet.cells[1, 2].task and area(paper) == "C2:D2"  # dragging does not tick
    key(paper, Qt.Key_Space)
    assert [x.task for x in paper.sheet.cells.values()] == [False, True, True]
    QTest.keyClicks(paper.writer, "call")
    key(paper, Qt.Key_Return)
    assert paper.sheet.cells[1, 2] == Cell("call", True)
    drag(paper, "B2", "D2")
    paper.toggle_tasks()
    assert paper.sheet.cells == {(1, 2): Cell("call")}


def test_right_click(paper, right_click):
    drag(paper, "B2", "C3")
    assert "Merge" in right_click("C3", "Coffee") and area(paper) == "B2:C3"
    assert [x.symbol for x in paper.sheet.cells.values()] == ["coffee"] * 4
    seen = right_click("H8", "Task box")
    assert area(paper) == "H8" and "Coffee again" in seen and "Merge" not in seen and paper.sheet.cells[7, 7].task is False
    right_click("B2", "Take away")
    assert (1, 1) not in paper.sheet.cells
    right_click("C3", "Clear")
    assert (2, 2) not in paper.sheet.cells


def test_merging(paper):
    for at, cell in {(1, 1): Cell("a", symbol="sun"), (2, 2): Cell("b", True), (4, 1): Cell("c")}.items():
        paper.sheet.put(at, cell)
    paper._again()
    drag(paper, "B2", "C3")
    paper.draw("all")
    paper.merge()
    assert paper.sheet.cells[1, 1] == Cell("a b", True, "sun", 2, 2) and area(paper) == "B2:C3"
    assert len(paper.sheet.above) == len(paper.sheet.left) == 4  # none runs through it
    key(paper, Qt.Key_Right)
    assert area(paper) == "D2"
    key(paper, Qt.Key_Left, Qt.Key_Down)
    assert area(paper) == "B4"
    key(paper, Qt.Key_Up)
    key(paper, Qt.Key_Down, shift=True)
    assert area(paper) == "B2:C4"
    drag(paper, "A3", "B5")
    assert area(paper) == "A2:C5"  # always the whole merged cell
    paper.split()
    assert not any(x.merged for x in paper.sheet.cells.values())
    paper.undo()
    assert paper.sheet.cells[1, 1].merged


def test_lines(paper, right_click):
    drag(paper, "B2", "C3")
    right_click("B2", "Dashed")
    right_click("B2", "Color>Red")
    assert not paper.sheet and paper.pen == ("dashed", "red")
    right_click("B2", "Box around")
    assert paper.sheet.above == dict.fromkeys([(1, 1), (1, 2), (3, 1), (3, 2)], ("dashed", "red"))
    assert paper.sheet.left == dict.fromkeys([(1, 1), (2, 1), (1, 3), (2, 3)], ("dashed", "red"))
    right_click("B2", "Double")
    assert set(paper.sheet.above.values()) == {("double", "red")}
    right_click("B2", "No lines")
    assert not paper.sheet
    for which, count in (("above", 2), ("below", 2), ("left", 2), ("right", 2), ("all", 12)):
        paper.sheet = Sheet()
        paper.draw(which)
        assert len(paper.sheet.above) + len(paper.sheet.left) == count


def test_every_line_is_seen_and_differs(paper, qapp):
    paper.choose((9, 9))
    seen = set()
    for style in model.STYLES:
        paper.sheet = Sheet(left={(r, 3): (style, "ink") for r in range(2, 5)}, above={(2, c): (style, "ink") for c in range(3, 6)})
        paper.viewport().update()
        image = paper.viewport().grab().toImage()
        seen.add(tuple(image.pixel(x, y) for x in range(40, 200) for y in range(40, 160)))
    assert len(seen) == 5


def test_copying(paper):
    paper.sheet.put((0, 0), Cell("a", False, "sun"))
    paper.sheet.put((0, 1), Cell("b", rows=2, columns=2))
    paper.sheet.draw((0, 0, 1, 2), "box", ("thick", "teal"))
    paper._again()
    whole = paper.sheet.copy()
    paper.choose((0, 0), (1, 2))
    key(paper, Qt.Key_C, control=True)
    assert QApplication.clipboard().text() == "a\tb"
    paper.choose((10, 10))
    paper.sheet.put((11, 11), Cell("old"))
    key(paper, Qt.Key_V, control=True)
    assert area(paper) == "K11:M12" and paper.sheet.cells[10, 10] == Cell("a", False, "sun") and paper.sheet.cells[10, 11].columns == 2
    assert (11, 11) not in paper.sheet.cells and len(paper.sheet.above) == 12
    paper.undo()
    paper.sheet.put((11, 11), Cell())
    assert paper.sheet == whole
    paper.choose((0, 0), (1, 2))
    key(paper, Qt.Key_X, control=True)
    paper.choose((199, 51))
    key(paper, Qt.Key_V, control=True)  # at the last corner only what fits
    assert paper.sheet.cells[199, 51] == Cell("a", False, "sun") and model.read(paper.sheet.text()) == paper.sheet


def test_text_from_elsewhere(paper):
    QApplication.clipboard().setText("a\tb\nc\n")
    key(paper, Qt.Key_V, control=True)
    assert {at: x.text for at, x in paper.sheet.cells.items()} == {(0, 0): "a", (0, 1): "b", (1, 0): "c"}
    paper.choose((4, 4))
    paper.toggle_tasks()
    QApplication.clipboard().setText("one")
    key(paper, Qt.Key_V, control=True)
    assert paper.sheet.cells[4, 4] == Cell("one", False)


def test_dragging_to_the_edge_scrolls(paper):
    screen = paper.viewport()
    QTest.mousePress(screen, Qt.LeftButton, pos=middle(paper, "B2"))
    for _ in range(3):
        QTest.mouseMove(screen, QPoint(100, screen.height() + 20))
        QTest.mouseMove(screen, QPoint(100, screen.height() + 21))
    QTest.mouseRelease(screen, Qt.LeftButton, pos=QPoint(100, screen.height()))
    assert paper.verticalScrollBar().value() >= 3 and paper.end[0] > 20


def test_anything_done_can_be_saved_and_undone(paper):
    chance = random.Random(7)
    steps = [paper.erase, lambda: paper.set_bullet("o"), lambda: paper.set_bullet(""), paper.cover_chosen, paper.uncover_chosen, paper.outline, paper.branch, lambda: paper.light(chance.choice(editing.LIGHTS)), lambda: paper.light_edge("red"), paper.unlight,
             lambda: (paper.start_arrow(), paper.connect_to((chance.randrange(12), chance.randrange(12)))), paper.drop_arrows,
             lambda: paper.press(model.month_box(paper.day, 0)), paper.merge, paper.split, paper.toggle_tasks, paper.clear, paper.copy, paper.paste, paper.cut, lambda: paper.stamp("sun"), paper.undo,
             lambda: paper.draw(chance.choice(list(sheet.SIDES))), lambda: paper._take_pen((chance.choice(model.STYLES), chance.choice(model.COLORS))),
             lambda: (paper.write("![[x]] **a** "), paper.finish()), paper.redo]
    for _ in range(400):
        paper.choose((chance.randrange(8), chance.randrange(8)), (chance.randrange(8), chance.randrange(8)))
        chance.choice(steps)()
        again = model.read(paper.sheet.text())
        assert again == paper.sheet
    while paper.before:
        paper.undo()
    paper.viewport().grab()


def test_it_fits_every_look(window, paper):
    paper.sheet.put((0, 0), Cell("한글 abc", True, "sun"))
    paper.sheet.put((2, 0), Cell("a long text " * 9, rows=2, columns=4))
    paper._again()
    assert paper.clipped((2, 0)) and not paper.clipped((0, 0))
    for look in (Look(size=10), Look(font="DejaVu Serif", size=28, letters="smooth"), Look()):
        window.set_look(look)
        assert paper.writer.fontMetrics().height() <= painting.side() and not paper.grab().isNull()
        paper.write()
        assert paper.viewport().rect().contains(paper.writer.geometry())
        paper.cancel()
