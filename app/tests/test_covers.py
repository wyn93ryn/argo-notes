"""The cellophane over whole squares of the planner's grid."""
from look import film, theme
from planner import model
from planner.model import Cell
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu
from sheets import PAGE, drag, entries, key, middle, put
from test_map import MORE

RED = '<span style="color:red">'


def colors(paper, box):
    """The colors inside these squares, without the grid."""
    image, seen = paper.viewport().grab().toImage(), set()
    for row in range(box[0], box[2] + 1):
        for column in range(box[1], box[3] + 1):
            place = paper.rect_of((row, column, row, column)).adjusted(4, 4, -4, -4)
            seen |= {image.pixelColor(x, y).name() for x in range(place.left(), place.right()) for y in range(place.top(), place.bottom())}
    return seen


def fill(view):
    view.film.on, view.film.whole, view.film.kinds = False, False, {"red"}
    sheet = view.paper.sheet
    sheet.put((2, 2), Cell("a long answer here"))
    sheet.put((4, 2), Cell("do it", task=False, symbol="star"))
    sheet.put((6, 2), Cell("merged", rows=2, columns=4))
    sheet.put((9, 2), Cell(f"EF {RED}40%</span> ok"))
    sheet.fills[2, 3] = "gold"
    view.paper._again()
    return view.paper


def test_it_is_kept_in_the_page(view, vault_root):
    text = PAGE + MORE.replace("- **B2:D4** edge", "- **B2:C3** cellophane\n- **D4** cellophane\n- **B2:D4** edge")
    page = model.read(text)
    assert page.covers.keys() == {(1, 1), (1, 2), (2, 1), (2, 2), (3, 3)} and page.text() == text
    path = put(vault_root, PAGE)
    view.reload()
    view.paper.choose((1, 1), (2, 2))
    view.paper.cover_chosen()
    assert view.save(ask=False) and "- **B2:C3** cellophane\n" in path.read_text()


def test_nothing_of_covered_squares_can_be_seen(view):
    paper = fill(view)
    paper.choose((2, 2), (6, 3))
    paper.cover_chosen()
    paper.active = paper.end = (20, 20)
    assert view.film.on
    one = colors(paper, (20, 0, 20, 0)) | colors(paper, (2, 2, 2, 3))
    assert len(colors(paper, (2, 2, 2, 2))) == 1
    wide = paper._width((2, 2))
    assert wide > 3 and colors(paper, (2, 2, 2, 1 + wide)) == colors(paper, (4, 2, 4, 4)) == colors(paper, (6, 2, 7, 5)) <= one
    view.film.turn(False)
    assert theme.INK["text"].name() in colors(paper, (2, 2, 2, 5)) and len(colors(paper, (6, 2, 7, 5))) > 1


def test_a_click_lifts_one_place(view):
    paper = fill(view)
    paper.choose((2, 2), (6, 3))
    paper.cover_chosen()
    assert paper.hidden()[0] == {(2, 2), (4, 2), (6, 2)}  # also while they are chosen
    screen = paper.viewport()
    QTest.mouseClick(screen, Qt.LeftButton, pos=middle(paper, "C3"))
    assert paper.hidden()[0] == {(4, 2), (6, 2)} and (2, 5) not in paper.hidden()[1]
    QTest.mouseClick(screen, Qt.LeftButton, pos=middle(paper, "F3"))  # where the text runs on
    assert (2, 2) not in paper.hidden()[0]
    QTest.mouseClick(screen, Qt.LeftButton, pos=middle(paper, "E8"))
    assert paper.hidden()[0] == {(2, 2), (4, 2)}
    key(paper, Qt.Key_Up, Qt.Key_Up, Qt.Key_Up, Qt.Key_Up)
    assert (6, 2) in paper.hidden()[0]


def test_a_hidden_task_is_not_ticked_by_the_first_click(view):
    paper = fill(view)
    paper.choose((4, 2))
    box = paper._box_of((4, 2)).center()
    paper.cover_chosen()
    paper.choose((15, 15))
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=box)
    assert paper.sheet.cells[4, 2].task is False and (4, 2) not in paper.hidden()[0]
    QTest.qWait(450)  # no double click
    QTest.mouseClick(paper.viewport(), Qt.LeftButton, pos=box)
    assert paper.sheet.cells[4, 2].task is True


def test_a_style_hides_its_whole_square(view, window):
    paper = fill(view)
    paper.choose((15, 15))
    view.film.turn(True)
    assert paper._hides((9, 2)) and not paper.hidden()[0]  # only the letters
    menu = film.Menu()
    view.film.fill(menu, paper.fill_covers)
    entries(menu)["Styles hide their whole square"].trigger()
    assert paper.hidden()[0] == {(9, 2)} and len(colors(paper, (9, 2, 9, 3))) == 1
    assert window.remembered("cellophane") == {"kinds": ["red"], "whole": True}
    view.film.hide_whole(False)
    assert window.remembered("cellophane") == {"kinds": ["red"]} and not paper.hidden()[0]


def test_the_menus_and_the_key(view, right_click):
    paper = fill(view)
    drag(paper, "C3", "D3")
    menu = QMenu()
    view.film.fill(menu, paper.fill_covers)
    assert not entries(menu)["Uncover the chosen squares"].isEnabled()
    right_click("C3", "Cover with cellophane")
    assert set(paper.sheet.covers) == {(2, 2), (2, 3)}
    assert "Take the cellophane off" not in right_click("K20")
    right_click("C3", "Take the cellophane off")
    assert not paper.sheet.covers or set(paper.sheet.covers) == {(2, 3)}
    paper.undo()
    assert set(paper.sheet.covers) == {(2, 2), (2, 3)}
    view.window().activateWindow()
    paper.choose((6, 2))
    paper.setFocus()
    QTest.qWait(50)
    QTest.keyClick(paper.writer, Qt.Key_F8, Qt.ShiftModifier)
    assert {(6, 2), (7, 5)} <= set(paper.sheet.covers)
    paper.uncover_page()
    assert not paper.sheet.covers


def test_a_cover_goes_along_with_its_cell(view):
    paper = fill(view)
    paper.choose((4, 2))
    paper.cover_chosen()
    paper.cut()
    assert not paper.sheet.covers
    paper.choose((12, 8))
    paper.paste()
    assert set(paper.sheet.covers) == {(12, 8)} and paper.sheet.cells[12, 8].text == "do it"


def test_writing_in_a_covered_cell_can_be_seen(view):
    paper = fill(view)
    paper.choose((2, 2))
    paper.cover_chosen()
    paper.write()
    assert (2, 2) not in paper.hidden()[0]
    paper.finish()
