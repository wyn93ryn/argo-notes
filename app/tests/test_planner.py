"""The Planner tab: a sheet of cells for each day, kept as a note."""
from datetime import date

import pytest
from conftest import wait_until
from planner import model
from planner.model import Cell
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from sheets import DAY, FILE, HEAD, PAGE, put

OLD = HEAD + """## To do

- [x] call the lab
- [ ] 논문 읽기

## Log

- 09:00 rounds
- 09:30 read NG136
- 23:05 night watch

## Symbols

- ![[assets/pixel/sun.svg|32]] Top, line 1, square 15
- ![[assets/pixel/coffee.svg|16]] 09:00, line 2, square 12
- ![[assets/pixel/meal.svg|16]] 12:00, line 1, square 1
- ![[assets/pixel/phone.svg|16]] To do, line 1, square 1
- ![[assets/pixel/fish.svg|16]] Notes, line 1, square 9
- ![[assets/pixel/fish.svg|16]] Notes, line 1, square 9

## Notes

Some *thoughts*.

## A heading of my own
- 10:00 not an entry
"""


def type_in(view, at, text):
    view.paper.choose(model.place(at))
    QTest.keyClicks(view.paper.writer, text)
    QTest.keyClick(view.paper.writer, Qt.Key_Return)


def words(view, at):
    return view.paper.sheet.cells.get(model.place(at), Cell()).text


def test_a_page_comes_back_as_it_was():
    page = model.read(PAGE)
    assert page.cells[0, 0] == Cell("call the lab", True) and page.cells[0, 2] == Cell("09:30 with **Kim**", symbol="coffee")
    assert page.cells[2, 27] == Cell("merged", rows=2, columns=3) and page.left[0, 52] == ("thin", "blue")
    assert page.text() == PAGE
    empty = model.new(DAY).text()
    assert model.read(empty).text() == empty and not model.read(empty)


def test_names_of_cells():
    for row, column in ((0, 0), (8, 25), (9, 26), (199, 51)):
        assert model.place(model.name(row, column)) == (row, column)
    assert model.name(9, 26) == "AA10"


@pytest.mark.parametrize("line", ["a word", "- **A1** twice", "- **BA5** outside", "- **A201** outside", "- **C9:B8** turned", "- **B1:C1** over another",
                                  "- **B8** ![[assets/pixel/nothing.svg|16]]", "### A heading"])
def test_what_the_planner_cannot_show_is_refused(line):
    with pytest.raises(ValueError):
        model.read(PAGE.replace("## Lines", line + "\n\n## Lines"))
    with pytest.raises(ValueError):
        model.read(PAGE + line + "\n")


def test_other_files_are_refused():
    for text in ("", "# Something else\n", OLD.replace("## Log", "## Diary"), OLD.replace("- 09:00 rounds", "- 09:00 rounds\n  went on"),
                 OLD + "x\n" * 300, OLD.replace("fish", "nothing")):
        with pytest.raises(ValueError):
            model.read(text)


def test_a_page_of_the_first_planner_loses_nothing():
    page = model.read(OLD)
    cells = page.cells
    assert page.head == HEAD
    assert [cells[r, 0].text for r in range(2, 6)] == ["09:00 rounds", "09:30 read NG136", "12:00", "23:05 night watch"]
    assert cells[2, 20] == Cell("call the lab", True, "phone") and cells[3, 20] == Cell("논문 읽기", False)
    assert [cells[r, 20].text for r in (5, 7, 8)] == ["Some *thoughts*.", "## A heading of my own", "- 10:00 not an entry"]
    assert cells[0, 14] == Cell(symbol="sun", rows=2, columns=2) and cells[3, 11].symbol == "coffee" and cells[4, 0].symbol == "meal"
    assert cells[5, 28].symbol == cells[5, 29].symbol == "fish"
    assert model.read(page.text()) == page
    assert not model.read(HEAD + "## To do\n\n## Log\n\n## Notes\n")


def test_an_old_page_is_rewritten_only_when_it_is_changed(view, vault_root):
    path = put(vault_root, OLD)
    view.reload()
    assert words(view, "A3") == "09:00 rounds" and view.leave() and path.read_text() == OLD
    type_in(view, "A9", "x")
    assert view.save(ask=False) and model.read(path.read_text()).cells[8, 0].text == "x" and "## Grid" in path.read_text()


def test_writing_is_saved(view, vault_root):
    type_in(view, "B2", "rounds")
    QTest.keyClicks(view.paper.writer, "read NG136")  # in the cell below, and not finished
    assert wait_until(lambda: (vault_root / FILE).is_file(), 4000)
    page = model.read((vault_root / FILE).read_text())
    assert [x.text for x in page.cells.values()] == ["rounds", "read NG136"] and view.paper.writer.writing
    QTest.keyClick(view.paper.writer, Qt.Key_Escape)
    assert view.save(ask=False) is not False and "NG136" not in (vault_root / FILE).read_text()
    assert not view.dirty and list(view.month.pages) == [30] and "<b>1</b> cell filled" in view.sum.text()


def test_looking_makes_no_file(view, vault_root):
    for step in (-1, 1, 1):
        view.turn(step)
    view.paper.choose((3, 3))
    view.paper.write()
    assert view.go(DAY) and not (vault_root / "notes/Planner").exists()


def test_showing_a_page_changes_no_byte(view, vault_root):
    path = put(vault_root, PAGE.replace("\n", "\r\n"))
    before = path.read_bytes()
    view.reload()
    assert not view.odd and view.leave() and path.read_bytes() == before
    view.paper.tick([(1, 0)])
    assert view.save(ask=False)
    assert path.read_bytes() == before.replace(b"- [ ] **A2", b"- [x] **A2")


def test_a_page_it_cannot_show_is_left_alone(view, vault_root):
    path = put(vault_root, "# my own page\n")
    view.reload()
    assert not view.paper.isEnabled() and "Edit it in the Notebook" in view.state.text() and 30 in view.month.pages
    view.write_now()
    assert view.leave() and path.read_text() == "# my own page\n"


def test_days_and_months(view):
    QTest.mouseClick(view.month, Qt.LeftButton, pos=view.month.place_of(3).center())
    assert view.day == date(2026, 12, 3) and "Thursday" in view.title.text()
    view.go(date(2026, 12, 31))
    view.turn(2)
    assert view.day == date(2027, 2, 28)
    QTest.keyClick(view.month, Qt.Key_Right)
    assert view.day == date(2027, 3, 1)


def test_write_now(view):
    type_in(view, "A1", "first")
    view.paper.choose((0, 0))
    view.write_now()
    QTest.keyClicks(view.paper.writer, "tea")
    assert view.go(date(2026, 12, 1))
    view.write_now()
    assert view.day == DAY and words(view, "A2") == "14:20 tea"


@pytest.mark.parametrize("answer", ["Keep mine", "Load the other", "Cancel"])
def test_a_file_changed_elsewhere_is_not_written_over(view, vault_root, answers, answer):
    path = put(vault_root)
    view.reload()
    view.ask = answers.ask
    type_in(view, "A9", "mine")
    path.write_text(PAGE.replace("call the lab", "theirs"))
    assert not view.save(ask=False) and "theirs" in path.read_text()
    answers.append(answer)
    assert view.leave() == (answer != "Cancel")
    assert ("mine" in path.read_text()) == (answer == "Keep mine")
    assert view.dirty == (answer == "Cancel")
    view.dirty = False


def test_a_page_that_cannot_be_saved_is_kept(view, vault_root, answers):
    (vault_root / "notes/Planner").write_text("a file where the folder should be")
    view.ask = answers.ask
    type_in(view, "A9", "mine")
    assert not view.save(ask=False) and view.save_button.isVisibleTo(view)
    answers.append("Cancel")
    assert not view.go(date(2026, 12, 1)) and view.day == DAY and view.dirty
    answers.append("Discard")
    assert view.go(date(2026, 12, 1)) and not view.dirty


def test_the_notebook_has_the_same_page(window, view, vault_root):
    type_in(view, "B2", "rounds")
    view._edit()
    assert window.tabs.currentWidget() is window.notebook and "- **B2** rounds" in window.editor.text.toPlainText()
    window.editor.text.setPlainText(window.editor.text.toPlainText().replace("rounds", "surgery"))
    window.tabs.setCurrentWidget(view)
    assert words(view, "B2") == "surgery"
    type_in(view, "B3", "tea")
    window.tabs.setCurrentWidget(window.notebook)
    assert "- **B3** tea" in (vault_root / FILE).read_text() and "tea" in window.note_view.toPlainText()


def test_closing_saves_also_what_is_not_finished(window, view, vault_root):
    view.paper.choose((1, 1))
    QTest.keyClicks(view.paper.writer, "rounds")
    window.close()
    assert "- **B2** rounds" in (vault_root / FILE).read_text()


def test_the_buttons_above(view):
    paper = view.paper
    paper.choose((1, 1), (2, 3))
    assert view.where.text() == "B2:D3  ·  2 × 3" and view.merge_button.isEnabled() and not view.undo_button.isEnabled()
    view.task_button.click()
    assert len(paper.tasks()) == 6 and view.undo_button.isEnabled()
    view.undo_button.click()
    view.merge_button.click()
    assert view.merge_button.text() == "Unmerge" and paper.cell().merged and view.where.text() == "B2:D3  ·  2 × 3"
    view.merge_button.click()
    assert not paper.sheet and not view.merge_button.isEnabled() and view.window().focusWidget() is paper.writer
