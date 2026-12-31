"""Mind maps, highlights and stamps on the planner's sheet."""
from datetime import date, datetime

import pytest
from planner import model, painting
from planner.model import Cell, Sheet
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu
from sheets import DAY, FILE, PAGE, area, drag, entries, key, middle, put

MORE = """- **B2:C4** fill, gold
- **D2** fill, ink
- **B2:D4** edge, teal
- **A1** arrow to **C1**, thick, red
"""


def write(paper, text):
    QTest.keyClicks(paper.writer, text)
    key(paper, Qt.Key_Return)


def test_a_page_with_all_of_it_comes_back_as_it_was(view, vault_root):
    page = model.read(PAGE + MORE)
    assert page.text() == PAGE + MORE and len(page.fills) == 7
    assert page.edges == {(1, 1, 3, 3): "teal"} and page.arrows == {((0, 0), (0, 2)): ("thick", "red")}
    path = put(vault_root, PAGE + MORE)
    view.reload()
    view.paper.tick([(1, 0)])
    assert view.save(ask=False) and path.read_text() == (PAGE + MORE).replace("[ ]", "[x]")
    assert model.read(model.new(DAY).text() + "\n## Lines\n\n- **B2** fill, red\n")


@pytest.mark.parametrize("line", ["- **B2** fill, pink", "- **A201** fill, gold", "- **BA1:BB2** edge, gold", "- **A1** arrow to **A1**, thin, ink",
                                  "- **A1:B2** arrow to **C1**, thin, ink", "- **A1** arrow to **BA1**, thin, ink", "- **A1** arrow to **C1**"])
def test_what_cannot_be_placed_is_refused(line):
    with pytest.raises(ValueError):
        model.read(PAGE + line + "\n")


def test_a_box_from_one_square_or_many(paper):
    paper.choose((1, 1))
    paper.outline()
    assert paper.writer.writing
    write(paper, "idea")
    assert paper.sheet.cells == {(1, 1): Cell("idea", rows=2, columns=8)} and len(paper.sheet.above) == 16 and len(paper.sheet.left) == 4
    paper.sheet.put((10, 3), Cell("near"))
    paper.sheet.put((10, 1), Cell("a"))
    paper._again()
    paper.choose((10, 1))
    paper.outline()
    assert paper.sheet.cells[10, 1] == Cell("a") and (11, 1) in paper.sheet.above  # there is no room for more
    drag(paper, "B15", "D17")
    paper.outline()
    assert paper.sheet.cells[14, 1] == Cell(rows=3, columns=3)
    paper.cancel()


def test_branches(paper):
    paper.choose((4, 1))
    paper.outline()
    write(paper, "root")
    for name in ("one", "two"):
        paper.choose((4, 1))
        assert paper.branch() and paper.writer.writing
        write(paper, name)
    one, two = (at for at, x in paper.sheet.cells.items() if x.text in ("one", "two"))
    assert one == (4, 12) and two == (7, 12) and set(paper.sheet.arrows) == {((4, 1), one), ((4, 1), two)}
    paper.undo()
    paper.undo()
    assert len(paper.sheet.arrows) == 1 and two not in paper.sheet.cells
    said = []
    paper.told.connect(said.append)
    paper.choose((4, 50))
    assert not paper.branch() and "no room" in said[0]


def test_an_arrow_with_the_mouse(paper):
    screen = paper.viewport()
    paper.choose((2, 2))
    paper.start_arrow()
    QTest.mouseMove(screen, middle(paper, "H9"))
    QTest.mouseClick(screen, Qt.LeftButton, pos=middle(paper, "H9"))
    assert paper.sheet.arrows == {((2, 2), (8, 7)): ("thin", "ink")} and not paper.source and area(paper) == "H9"
    for stop in (lambda: key(paper, Qt.Key_Escape), lambda: QTest.mouseClick(screen, Qt.RightButton, pos=middle(paper, "D4")),
                 lambda: QTest.mouseClick(screen, Qt.LeftButton, pos=middle(paper, "H9"))):
        paper.choose((8, 7))
        paper.start_arrow()
        stop()
        assert not paper.source and len(paper.sheet.arrows) == 1
    QTest.mouseClick(screen, Qt.LeftButton, pos=middle(paper, "B2"))
    assert area(paper) == "B2" and len(paper.sheet.arrows) == 1  # the mouse chooses again


def test_an_arrow_with_the_keyboard(paper, right_click):
    paper.choose((2, 2))
    paper.start_arrow()
    key(paper, Qt.Key_Right, Qt.Key_Right, Qt.Key_Return)
    assert list(paper.sheet.arrows) == [((2, 2), (2, 4))]
    paper.choose((2, 2), (2, 4))
    right_click("C3", "Dotted")
    assert paper.sheet.arrows[(2, 2), (2, 4)][0] == "dotted"
    assert "Take its arrows away" not in right_click("H8")
    right_click("E3", "Take its arrows away")
    assert not paper.sheet.arrows


def test_an_arrow_stays_with_a_merged_cell(paper):
    paper.sheet.arrows = {((2, 2), (6, 6)): ("thin", "ink"), ((2, 2), (2, 3)): ("thin", "ink")}
    paper.choose((1, 1), (3, 3))
    paper.merge()
    assert paper.sheet.arrows == {((1, 1), (6, 6)): ("thin", "ink")}  # and none goes from a cell to itself


def test_moving_a_box_takes_its_arrows_along(paper):
    paper.choose((1, 1))
    paper.outline()
    write(paper, "a")
    paper.choose((1, 1))
    paper.branch()
    write(paper, "b")
    paper.choose((1, 12))
    paper.light("gold")
    paper.light_edge("red")
    paper.cut()
    assert not paper.sheet.arrows and list(paper.sheet.cells) == [(1, 1)] and not paper.sheet.fills and not paper.sheet.edges
    paper.choose((10, 14))
    paper.paste()
    assert paper.sheet.cells[10, 14].text == "b" and list(paper.sheet.arrows) == [((1, 1), (10, 14))]
    assert paper.sheet.edges == {(10, 14, 11, 21): "red"} and len(paper.sheet.fills) == 16
    paper.choose((1, 1), (11, 21))
    paper.copy()
    paper.choose((20, 1))
    paper.paste()
    assert set(paper.sheet.arrows) == {((1, 1), (10, 14)), ((20, 1), (29, 14))}


def test_highlights(paper, right_click):
    drag(paper, "B2", "C3")
    paper.light("gold")
    paper.light_edge("teal")
    assert paper.sheet.fills == dict.fromkeys([(1, 1), (1, 2), (2, 1), (2, 2)], "gold") and paper.sheet.edges == {(1, 1, 2, 2): "teal"}
    paper.choose((8, 8))
    image = paper.viewport().grab().toImage()
    inside = paper.rect_of((1, 1, 1, 1)).center()
    assert image.pixelColor(inside) == painting.shade("gold")
    right_click("C3", "No highlight")
    assert (1, 1) in paper.sheet.fills and (2, 2) not in paper.sheet.fills and not paper.sheet.edges


def test_the_stamps(view):
    paper, menu = view.paper, QMenu()
    view.day = date(2026, 12, 31)
    view.load()
    paper.fill_stamps(menu)
    found = entries(menu)
    assert list(found) == ["Time label: 14:20", "Calendar: December", "Week planner: week 53", "Claude"]
    for action in found.values():
        paper.choose((1, 1))
        action.trigger()
    cells = paper.sheet.cells
    assert cells[1, 1] == Cell("14:20", symbol="clock", columns=4) and cells[2, 1].text == "December 2026"
    assert [x.symbol for x in cells.values()].count("claude") == 1
    assert model.read(paper.sheet.text()) == paper.sheet
    before = paper.sheet.copy()
    paper.choose((199, 0))
    paper.press(model.claude())
    assert paper.sheet == before and "no room" in view.state.text()
    assert view.save(ask=False) and model.read((view.root() / FILE.replace("-30", "-31")).read_text()) == paper.sheet


@pytest.mark.parametrize("day", [date(2024, 2, 29), date(2026, 2, 1), date(2027, 1, 1), date(2026, 8, 31)])
@pytest.mark.parametrize("first", [0, 6])
def test_calendars_are_right(day, first):
    month = model.month_box(day, first)
    days = {at: x.text for at, x in month.cells.items() if at[0] > 1}
    assert [int(x) for _, x in sorted(days.items())] == [x.day for x in model.calendar.Calendar().itermonthdates(day.year, day.month)
                                                         if x.month == day.month]
    at = next(at for at, x in days.items() if x == str(day.day))
    assert month.fills[at] == "gold" and (first + at[1]) % 7 == day.weekday() and month.cells[1, at[1]].text == f"{day:%a}"[0]
    week = model.week_box(day, first)
    names = [week.cells[1, c].text for c in range(0, 35, 5)]
    assert f"{day:%a} {day.day}" == names[(day.weekday() - first) % 7] and names[0][:3] == ("Mon", "", "", "", "", "", "Sun")[first]


def test_arrows_reach_their_boxes_from_all_sides(paper):
    home = (12, 15)
    for goal in ((12, 25), (12, 5), (4, 15), (20, 15), (4, 25), (20, 5)):
        paper.sheet = Sheet()
        paper.choose((25, 30))
        empty = paper.viewport().grab().toImage()
        paper.sheet = Sheet(arrows={(home, goal): ("thin", "red")})
        paper.viewport().update()
        image = paper.viewport().grab().toImage()
        other = {(x, y) for x in range(image.width()) for y in range(image.height()) if image.pixel(x, y) != empty.pixel(x, y)}
        for at in (home, goal):
            box = paper.rect_of((*at, *at)).adjusted(-3, -3, 4, 4)
            assert any(box.contains(x, y) for x, y in other), goal
            assert not any(box.adjusted(6, 6, -6, -6).contains(x, y) for x, y in other), goal


def test_the_week_planner_takes_boxes_and_tasks(paper):
    paper.press(model.week_box(DAY, 0))
    paper.choose((4, 1), (6, 1))
    paper.toggle_tasks()
    assert len(paper.tasks()) == 3
    assert not paper.sheet.is_free((2, 0, 3, 7)) and paper.sheet.is_free((2, 0, 3, 4))  # not over the line between two days


def test_the_time_is_that_of_now(paper):
    assert model.time_label(datetime(2026, 1, 1, 7, 5)).cells[0, 0].text == "07:05" == f"{datetime(2026, 1, 1, 7, 5):%H:%M}"
    paper.press(model.time_label(paper.clock()))
    assert paper.sheet.cells[0, 0].text == "14:20"


def test_the_arrow_button(view):
    view.paper.choose((1, 1))
    view.arrow_button.click()
    assert view.paper.source == (1, 1) and "Arrow from B2" in view.where.text() and view.arrow_button.color == "r"
    view.arrow_button.click()
    assert not view.paper.source and view.where.text() == "B2"
    view.arrow_button.click()
    view.go(date(2026, 12, 1))
    assert not view.paper.source
