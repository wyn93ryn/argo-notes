"""Erase in the planner: all that is in the chosen squares goes, and nothing else."""
import pytest
from planner.model import Cell
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

PEN = ("thin", "ink")


def fill(view):
    paper = view.paper
    sheet = paper.sheet
    sheet.put((2, 2), Cell("**text**", task=True, symbol="star"))
    sheet.put((3, 2), Cell("merged", rows=2, columns=3))
    sheet.put((10, 10), Cell("stays"))
    sheet.draw((2, 2, 4, 4), "all", PEN)
    sheet.draw((10, 10, 10, 10), "box", PEN)
    sheet.fills.update({(2, 3): "gold", (10, 10): "teal"})
    sheet.edges.update({(2, 2, 4, 4): "gold", (10, 10, 10, 10): "teal"})
    sheet.covers.update({(2, 2): True, (10, 10): True})
    sheet.arrows.update({((2, 2), (10, 10)): PEN, ((10, 10), (12, 12)): PEN})
    paper._again()
    paper.choose((2, 2), (4, 4))
    return paper


def rest(sheet):
    assert list(sheet.cells) == list(sheet.fills) == list(sheet.covers) == [(10, 10)]
    assert list(sheet.edges) == [(10, 10, 10, 10)] and list(sheet.arrows) == [((10, 10), (12, 12))]
    assert set(sheet.above) == {(10, 10), (11, 10)} and set(sheet.left) == {(10, 10), (10, 11)}


@pytest.mark.parametrize("way", ["button", "menu", "key"])
def test_all_goes_and_comes_back(view, right_click, way):
    paper = fill(view)
    before = paper.sheet.copy()
    if way == "button":
        QTest.mouseClick(view.erase_button, Qt.LeftButton)
    elif way == "menu":
        right_click("C3", "Erase everything here")
    else:
        QTest.keyClick(paper.writer, Qt.Key_Delete, Qt.ControlModifier)
    rest(paper.sheet)
    paper.undo()
    assert paper.sheet == before


def test_delete_alone_leaves_the_lines(view):
    paper = fill(view)
    QTest.keyClick(paper.writer, Qt.Key_Delete)
    assert (2, 3) in paper.sheet.fills and (2, 2) in paper.sheet.above and paper.sheet.cells[3, 2].merged


def test_while_writing(view):
    paper = view.paper
    paper.choose((1, 1))
    paper.write()
    paper.writer.setText("one two")
    paper.writer.setCursorPosition(4)
    QTest.keyClick(paper.writer, Qt.Key_Delete, Qt.ControlModifier)
    assert paper.writer.text() == "one "  # there it takes a word away
    paper.erase()
    assert not paper.sheet.cells and not paper.writer.writing
    paper.undo()
    assert paper.sheet.cells[1, 1].text.strip() == "one"
