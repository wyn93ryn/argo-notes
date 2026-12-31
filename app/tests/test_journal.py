"""The bullet journal in notes and in the planner."""
from datetime import date

import pytest
from conftest import wait_until
from markup import journal, markdown_view
from notebook import live
from planner import model, panel
from planner.model import Cell
from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMenu
from sheets import HEAD, entries, put

NEXT = "notes/Planner/2026/2026-12-31.md"
GRID = HEAD + "## Grid\n\n"


# Lines
@pytest.mark.parametrize("line, sign, after", [
    ("call", "o", "- [o] call"), ("- call", " ", "- [ ] call"), ("- [x] call", ">", "- [>] call"), ("  * [ ] a **b**", "n", "  - [n] a **b**"),
    ("> - [ ] a", "x", "> - [x] a"), ("1. a", " ", "- [ ] a"), ("- [o] a", "", "a"), ("", " ", "- [ ] "), ("- [o](x.md)", "n", "- [n] [o](x.md)"),
    ("# T", "o", "# T"), ("| a |", "o", "| a |"), ("---", "o", "---"), ("> [!note] x", "o", "> [!note] x"), ("2026 was", "o", "- [o] 2026 was"),
    ("-5 degrees", "o", "- [o] -5 degrees")])
def test_a_bullet_for_a_line(line, sign, after):
    assert journal.with_sign(line, sign) == after


def test_signs_and_marks():
    assert [journal.sign_of(f"- [{x}] a") for x in " xX><-on"] == list(" xx><-on")
    assert journal.sign_of("- a") is journal.sign_of("- [o](x)") is journal.sign_of("- [?] a") is None
    starred = journal.with_mark("- [ ] a", "star")
    assert starred == "- [ ] ![[assets/pixel/star.svg|16]] a" and journal.with_mark(starred, "star") == "- [ ] a"


def test_for_reading():
    text = markdown_view.render("- [>] a\n- [ ] b\n- [o] c\n\n```\n- [o] d\n```\n")[0]
    assert text.splitlines()[:3] == ["- → a", "- [ ] b", "- ○ c"] and "- [o] d" in text


def test_logs():
    assert journal.monthly(date(2027, 2, 3)).count("\n- **") == 28 and "- **1** Mon" in journal.monthly(date(2027, 2, 3))
    assert [f"{x:%Y-%m}" for x in journal.months(date(2026, 10, 31))] == ["2026-11", "2026-12", "2027-01", "2027-02", "2027-03", "2027-04"]
    for made in (model.month_log(date(2026, 12, 30)), model.month_log(date(2026, 2, 1)), model.future_log(date(2026, 12, 30))):
        assert model.read(f"{HEAD}{made.text()}").cells == made.cells


# In a note
def write(editor, tmp_path, text):
    path = tmp_path / "a.md"
    path.write_text(text)
    editor.open(path, None)
    return path


def test_bullets_look_like_pictures(editor, tmp_path):
    assert live.read("- [>] a").pictures == [(0, "bullet-moved", 18)] and live.read("- [ ] a").pictures == [(0, "bullet-task", 18)]
    assert (6, 7, "dim") in live.read("- [>] a").spans and (6, 7, "dim") not in live.read("- [o] a").spans
    write(editor, tmp_path, "\n".join(f"- [{x}] {x}" for x in journal.BULLETS) + "\nend")
    editor.text.moveCursor(QTextCursor.End)
    assert [x[1] for x in editor.text._pictures()] == [f"bullet-{x[1]}" for x in journal.BULLETS.values()]
    editor.text.viewport().grab()


def test_keys_and_undo(editor, tmp_path):
    write(editor, tmp_path, "---\na: 1\n---\n# T\none 🐳\n\ntwo\n```\ncode\n```\n")
    before = editor.text.toPlainText()
    editor.text.selectAll()
    QTest.keyClick(editor.text, Qt.Key_6, Qt.ControlModifier)
    assert editor.text.toPlainText() == before.replace("one", "- [o] one").replace("two", "- [o] two")
    editor.text.undo()
    assert editor.text.toPlainText() == before


def test_enter_goes_on(editor, tmp_path):
    write(editor, tmp_path, "")
    QTest.keyClick(editor.text, Qt.Key_1, Qt.ControlModifier)
    QTest.keyClicks(editor.text, "call")
    QTest.keyClick(editor.text, Qt.Key_Return)
    QTest.keyClicks(editor.text, "write")
    QTest.keyClick(editor.text, Qt.Key_6, Qt.ControlModifier)
    QTest.keyClick(editor.text, Qt.Key_Return)
    assert editor.text.toPlainText() == "- [ ] call\n- [o] write\n- [o] "
    QTest.keyClick(editor.text, Qt.Key_Return)
    QTest.keyClicks(editor.text, "end")
    QTest.keyClick(editor.text, Qt.Key_Return)
    assert editor.text.toPlainText() == "- [ ] call\n- [o] write\nend\n"
    editor.text.moveCursor(QTextCursor.Start)
    QTest.keyClick(editor.text, Qt.Key_Return)
    assert editor.text.toPlainText().startswith("\n- [ ] call")


def test_a_log_stands_alone(editor, tmp_path):
    write(editor, tmp_path, "above\nbelow")
    editor.insert_log("## L\n\n- [ ] ")
    assert editor.text.toPlainText() == "above\n\n## L\n\n- [ ] \n\nbelow"
    QTest.keyClicks(editor.text, "x")
    assert "- [ ] x\n\nbelow" in editor.text.toPlainText()


def test_tasks_go_from_a_note_to_the_planner(view, window, vault_root, monkeypatch):
    note = vault_root / "notes" / "log.md"
    note.write_text("- [ ] one\n- [x] two\n- [ ] ![[assets/pixel/star.svg|16]] **three**\n- [o] four\n- [ ] ")
    page = put(vault_root, GRID + "- **A1** there\n- **T9** far\n")
    window.tabs.setCurrentWidget(window.notebook)
    window.show_editor(note)
    editor = window.editor
    editor.text.selectAll()
    menu = QMenu()
    editor.fill_journal(menu)
    entries(menu)["Move 2 tasks to today's planner"].trigger()
    assert note.read_text() == "- [>] one\n- [x] two\n- [>] ![[assets/pixel/star.svg|16]] **three**\n- [o] four\n- [ ] "
    assert "- [ ] **A2** one\n- [ ] **A3** ![[assets/pixel/star.svg|16]] **three**\n- **T9** far" in page.read_text()
    editor.text.moveCursor(QTextCursor.Start)
    assert not editor._tasks()
    editor.set_bullet(" ")
    page.write_text("no planner page")
    editor.move_tasks(date(2026, 12, 30))
    assert "Nothing was moved" in editor.state.text() and editor.text.toPlainText().startswith("- [ ] one")
    assert page.read_text() == "no planner page"
    monkeypatch.setattr(view, "pick", lambda day: date(2026, 12, 31))
    editor.schedule()
    assert "- [ ] **A1** one" in (vault_root / NEXT).read_text() and editor.text.toPlainText().startswith("- [<] one")
    assert editor.leave()


def test_a_page_of_the_planner_as_a_note(view, window, vault_root):
    window.tabs.setCurrentWidget(window.notebook)
    window.show_editor(put(vault_root, GRID + "- [ ] **A1** one\n"))
    menu = QMenu()
    window.editor.fill_journal(menu)
    assert "No bullet" in entries(menu) and not any("Move " in x or "log" in x for x in entries(menu))


# In the planner
def test_bullets_are_kept_in_the_page(view, vault_root):
    text = GRID + "".join(f"- [{x}] **A{n}** t{n}\n" for n, x in enumerate(journal.BULLETS, 1)) + "- [o] **C8**\n"
    put(vault_root, text)
    view.load()
    sheet = view.paper.sheet
    assert sheet.text() == text and [sheet.cells[n, 0].sign for n in range(7)] == list(journal.BULLETS)
    assert "<b>1</b> of 2 tasks" in view.sum.text()
    view.paper.viewport().grab()
    view.paper.choose((0, 0), (6, 0))
    view.paper.tick(view.paper.tasks())
    assert [sheet.cells[n, 0].sign for n in range(7)] == ["x", *list(journal.BULLETS)[1:]]
    view.paper.merge()
    assert model.read(view.paper.sheet.text()) == view.paper.sheet and view.paper.sheet.cells[0, 0].sign == "x"


def test_keys_and_menu(view, right_click):
    paper = view.paper
    paper.choose((0, 0))
    view.window().activateWindow()
    paper.setFocus()
    assert wait_until(paper.writer.hasFocus)
    QTest.qWait(50)
    QTest.keyClick(paper.writer, Qt.Key_6, Qt.ControlModifier)
    QTest.keyClicks(paper.writer, "talk")
    QTest.keyClick(paper.writer, Qt.Key_7, Qt.ControlModifier)  # while writing, which goes on
    QTest.keyClicks(paper.writer, "s")
    paper.finish()
    assert paper.sheet.cells == {(0, 0): Cell("talks", bullet="n")}
    paper.choose((0, 0), (3, 3))
    paper.set_bullet("<")
    assert paper.sheet.cells == {(0, 0): Cell("talks", bullet="<")}
    paper.toggle_tasks()
    assert paper.sheet.cells[0, 0] == Cell("talks", False)
    paper.set_bullet("")
    assert paper.sheet.cells[0, 0] == Cell("talks") and "Event" in right_click("A1")


def test_move_on(view, vault_root):
    page = put(vault_root, GRID + "- [ ] **A1** one\n- [ ] **A2** two\n- [o] **A3** three\n")
    put(vault_root, GRID.replace("12-30", "12-31") + "- **B4** there\n", NEXT)
    view.load()
    paper = view.paper
    paper.choose((1, 0))
    menu = QMenu()
    view.fill_journal(menu)
    entries(menu)["Move the chosen 1 task to tomorrow"].trigger()
    assert "- [ ] **A1** one\n- [>] **A2** two" in page.read_text() and "- **B4** there\n- [ ] **A5** two" in (vault_root / NEXT).read_text()
    paper.choose((9, 9))
    view.move_on(date(2027, 1, 8), "<")
    assert "- [<] **A1** one" in page.read_text() and "scheduled for Fri 8 Jan" in view.state.text()
    assert "- [ ] **A1** one" in (vault_root / "notes/Planner/2027/2027-01-08.md").read_text()
    before = page.read_text()
    view.move_on(date(2026, 12, 31))  # nothing is left
    assert page.read_text() == before


def test_nothing_is_marked_if_the_other_page_cannot_take_it(view, vault_root):
    page = put(vault_root, GRID + "- [ ] **A1** one\n")
    for other in ("mine", GRID + "- **A200** last\n"):
        put(vault_root, other, NEXT)
        view.load()
        view.move_on(date(2026, 12, 31))
        assert "Nothing was moved" in view.state.text()
        assert (vault_root / NEXT).read_text() == other and "- [ ] **A1** one" in page.read_text()


def test_bring(view, vault_root):
    old = [put(vault_root, GRID + f"- [ ] **C3** {x}\n- [x] **A1** done\n", f"notes/Planner/2026/2026-12-{x}.md") for x in (20, 28)]
    late = put(vault_root, GRID + "- [ ] **A1** later\n", NEXT)
    odd = put(vault_root, "- [ ] mine", "notes/Planner/2026/2026-12-21.md")
    page = put(vault_root, GRID + "- **A1** here\n")
    view.load()
    menu = QMenu()
    view.fill_journal(menu)
    entries(menu)["Bring 2 tasks from earlier days here"].trigger()
    assert "- **A1** here\n- [ ] **A2** 20\n- [ ] **A3** 28" in page.read_text()
    assert all("- [x] **A1** done\n- [>] **C3**" in x.read_text() for x in old)
    assert "[ ]" in late.read_text() and odd.read_text() == "- [ ] mine" and not view.paper.before
    assert not panel.earlier(vault_root, view.day)


def test_choosing_a_day(view, vault_root):
    dialog = panel.PickDay(view, vault_root, date(2026, 12, 31), date(2026, 12, 30))
    QTest.mouseClick(dialog.month, Qt.LeftButton, pos=dialog.month.place_of(8).center())
    assert dialog.day == date(2026, 12, 8)
    dialog.show_day(date(2027, 1, 31))
    assert dialog.day == date(2027, 1, 31) and "January" in dialog.name.text()
    dialog.deleteLater()


def test_logs_on_a_page(view):
    menu = QMenu()
    view.fill_journal(menu)
    entries(menu)["Monthly log: December"].trigger()
    view.paper.choose((0, 30))
    entries(menu)["Future log: six months"].trigger()
    sheet = view.paper.sheet
    assert sheet.cells[31, 0].text == "31" and any(x.text == "June 2027" for x in sheet.cells.values()) and model.read(sheet.text()) == sheet
