"""Styles of a text, and the cellophane that hides them."""
import time

import pytest
from conftest import wait_until
from krr import analysis
from look import film, theme
from look.looks import Look
from markup import styles
from markup.markdown_view import render
from planner import model
from planner.model import Cell
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QDesktopServices, QInputMethodEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

RED = '<span style="color:red">'
NOTE = f"""# A **bold** heading

One **bold** and *italic* and {RED}red</span> word, ==고혈압==은 ~~old~~ `**code**`.

> [!note] Title
> inside **more**

| **Head** | b |
|---|---|
| **cell** | x |

See **[the page](https://example.org)** now.
"""


@pytest.mark.parametrize("text, plain, pieces", [
    ("a **b** c", "a b c", [(2, 3, {"bold"})]), (f"{RED}a *b*</span>", "a b", [(0, 2, {"red"}), (2, 3, {"italic", "red"})]),
    ("==고혈압==은", "고혈압은", [(0, 3, {"marked"})]), ("a==b and c==d", "a==b and c==d", []), ("`**a**` __b__", "`**a**` b", [(8, 9, {"bold"})]),
    ('<span style="color:pink">a</span>', '<span style="color:pink">a</span>', []), ("2 * 3 * 4 == 5", "2 * 3 * 4 == 5", [])])
def test_where_the_styles_are(text, plain, pieces):
    assert styles.parse(text) == (plain, pieces)


@pytest.mark.parametrize("line, place, kind, after", [
    ("- the word", "word", "bold", "- the **word**"), ("- the **word**", "word", "bold", "- the word"),
    ("a **b c** d", "b", "bold", "a b c d"), ("a **b c** d", "c** d", "bold", "a **b c d**"), ("a **b c** d", "c** d", "red", f"a {RED}**b c** d</span>"),
    (f"{RED}a</span>", "a", "blue", '<span style="color:blue">a</span>'), (" a ", " a ", "marked", " ==a== "), ("**a**", "a", "italic", "**_a_**"),
    (f"{RED}**_a_**</span>", "a", "", "a"), ("**a** b", "**a** b", "bold", "**a b**"), ("  ", "  ", "bold", "  ")])
def test_changing_a_style(line, place, kind, after):
    start = line.index(place)
    on = not styles.has(line, start, start + len(place), kind)
    new, a, b = styles.change(line, start, start + len(place), kind, on)
    assert new == after and (not new.strip() or styles.has(new, a, b, kind) == (on and bool(kind)))
    assert styles.parse(new)[0] == styles.parse(line)[0]  # never a letter more or less


def hidden(reader):
    text = reader.document()
    found = []
    for start, end, _ in reader.pieces():
        if start not in reader.lifted:
            cursor = QTextCursor(text)
            cursor.setPosition(start)
            cursor.setPosition(end, QTextCursor.KeepAnchor)
            found.append(cursor.selectedText())
    return found


@pytest.fixture
def book(window, vault_root):
    window.film.kinds, window.film.on = {"red", "marked"}, False
    (vault_root / "notes/heart.md").write_text(NOTE)
    window.resize(1100, 750)
    window.show()
    window.tabs.setCurrentWidget(window.notebook)
    window.set_mode("read")
    window.read_note(vault_root / "notes/heart.md")
    return window


def test_the_page_has_the_styles(book):
    text = book.note_view.toPlainText()
    assert not any(0xE000 <= ord(x) < 0xF900 for x in text) and "==" not in text and "span" not in text and "**code**" in text
    found = book.note_view.document().find("red")
    assert found.charFormat().foreground().color() == theme.INK["love"]
    assert book.note_view.document().find("고혈압").charFormat().background().color() == theme.mark()


@pytest.mark.parametrize("kinds, words", [
    ({"red"}, ["red"]), ({"marked"}, ["고혈압"]), ({"bold"}, ["bold", "more", "cell", "the page"]), ({"italic"}, ["italic"]), ({"struck"}, ["old"]),
    ({"blue"}, [])])
def test_what_is_hidden_in_a_page(book, kinds, words):
    book.film.kinds = kinds
    assert not hidden(book.note_view)
    book.film.turn(True)
    assert hidden(book.note_view) == words  # not what is bold in itself, as the titles


def test_nothing_of_it_can_be_seen(book):
    reader = book.note_view
    book.film.kinds = {"red"}
    book.film.turn(True)
    bar = reader._bars(reader.pieces()[0])[0]
    image = reader.viewport().grab(bar.toAlignedRect()).toImage()
    assert len({image.pixel(x, y) for x in range(image.width()) for y in range(image.height())}) == 2  # the bar and its lower edge
    cursor = reader.document().find("red")
    assert abs(reader.cursorRect(cursor).left() - bar.right()) <= 2 and reader.cursorRect(cursor).top() <= bar.center().y()


def test_a_click_lifts_one_piece(book, monkeypatch):
    reader = book.note_view
    followed = []
    reader.anchorClicked.connect(followed.append)
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: None)
    book.film.kinds = {"bold", "red"}
    book.film.turn(True)

    def click(number, times=1):
        for _ in range(times):
            QTest.mouseClick(reader.viewport(), Qt.LeftButton, pos=reader._bars(reader.pieces()[number])[0].center().toPoint())
    click(1)
    assert hidden(reader) == ["bold", "more", "cell", "the page"]
    click(1)
    assert "red" in hidden(reader)
    click(4)
    assert "the page" not in hidden(reader) and not followed
    click(4)
    assert len(followed) == 1
    QTest.mouseDClick(reader.viewport(), Qt.LeftButton, pos=reader._bars(reader.pieces()[0])[0].center().toPoint())
    assert not book.editing()
    book.film.turn()
    book.film.turn()
    assert len(hidden(reader)) == 5
    book.retheme()
    book.set_look(Look(size=20))
    assert len(hidden(reader)) == 5
    book.set_look(Look())


def test_what_the_cursor_is_in_can_be_seen_while_writing(book, vault_root):
    book.film.kinds = {"bold", "red"}
    book.set_mode("live")
    text = book.editor.text
    book.film.turn(True)
    count = len(list(text._bars()))
    assert count == 7  # with the bold words of a heading and the head of a table, where their signs stand
    cursor = text.textCursor()
    cursor.setPosition(text.toPlainText().index("red</span>") + 1)
    text.setTextCursor(cursor)
    assert len(list(text._bars())) == count - 1
    book.film.turn(False)
    assert not list(text._bars())
    book.film.turn(True)
    assert len(list(text._bars())) == count
    book.set_mode("code")
    assert len(list(text._bars())) >= count - 1
    assert (vault_root / "notes/heart.md").read_text() == NOTE and not book.editor.touched


def test_a_syllable_being_written_moves_the_cellophane(book):
    book.film.kinds = {"bold"}
    book.set_mode("live")
    text = book.editor.text
    text.setPlainText("a **b**")
    book.film.turn(True)
    cursor = text.textCursor()
    cursor.setPosition(1)
    text.setTextCursor(cursor)
    before = next(text._bars()).left()
    QApplication.sendEvent(text, QInputMethodEvent("한", []))
    assert next(text._bars()).left() > before + 5
    event = QInputMethodEvent("", [])
    event.setCommitString("한")
    QApplication.sendEvent(text, event)
    assert text.toPlainText() == "a한 **b**"


def test_styles_in_the_editor(book):
    book.set_mode("live")
    text = book.editor.text

    def do(before, chosen, kind):
        text.setPlainText(before)
        cursor = text.textCursor()
        start = before.index(chosen)
        cursor.setPosition(len(before[:start].encode("utf-16-le")) // 2)
        cursor.setPosition(len(before[:start + len(chosen)].encode("utf-16-le")) // 2, QTextCursor.KeepAnchor)
        text.setTextCursor(cursor)
        book.editor.restyle(kind)
        return text.toPlainText()
    assert do("😀 one two", "one", "red") == f"😀 {RED}one</span> two" and text.textCursor().selectedText() == "one"
    assert do("- one\n- [ ] two\n\n# three", "- one\n- [ ] two\n\n# three", "bold") == "- **one**\n- [ ] **two**\n\n# **three**"
    book.editor.restyle("bold")
    assert text.toPlainText() == "- one\n- [ ] two\n\n# three"
    text.undo()
    assert "**two**" in text.toPlainText()
    assert do("---\na: b\n---\n```\ncode\n```", "a: b\n---\n```\ncode", "bold") == "---\na: b\n---\n```\ncode\n```"
    text.setPlainText("one word here")
    cursor = text.textCursor()
    cursor.setPosition(5)
    text.setTextCursor(cursor)
    book.activateWindow()
    assert wait_until(lambda: text.hasFocus())
    QTest.keyClick(text, Qt.Key_B, Qt.ControlModifier)
    assert text.toPlainText() == "one **word** here"


def test_the_planner(view, vault_root):
    paper = view.paper
    view.film.kinds, view.film.on = {"red"}, False
    for at, text in (((0, 0), f"EF {RED}40%</span>"), ((1, 0), "plain"), ((2, 0), "**done**")):
        paper.sheet.put(at, Cell(text))
    paper._again()
    view.film.turn(True)
    assert paper._hides((0, 0)) == [(3, 6)] and not paper._hides((1, 0)) and not paper._hides((2, 0))
    paper.choose((1, 0))
    assert paper._hides((0, 0))
    paper.choose((0, 0))
    assert not paper._hides((0, 0))
    paper.choose((0, 0), (2, 0))
    assert paper._hides((0, 0))  # only one cell is looked at
    paper.restyle("bold")
    assert [x.text for x in paper.sheet.cells.values()] == [f"**EF {RED}40%</span>**", "**plain**", "**done**"]
    QTest.keyClick(paper.writer, Qt.Key_B, Qt.ControlModifier)
    assert [x.text for x in paper.sheet.cells.values()] == [f"EF {RED}40%</span>", "plain", "done"]
    assert model.read(paper.sheet.text()) == paper.sheet
    paper.choose((1, 0))
    paper.write()
    paper.writer.setSelection(0, 3)
    QTest.keyClick(paper.writer, Qt.Key_I, Qt.ControlModifier)
    assert paper.writer.text() == "*pla*in" and paper.writer.selectedText() == "pla"
    paper.finish()
    assert paper.sheet.cells[1, 0].text == "*pla*in" and not paper.clipped((1, 0))


def test_a_hidden_text_of_a_cell_is_not_painted(view):
    paper = view.paper
    paper.sheet.put((4, 4), Cell(f"{RED}gjpqy ÅÊ</span>"))
    paper.sheet.put((6, 4), Cell(f"{RED}gjpqy ÅÊ words that go on</span>", rows=4, columns=6))
    paper._again()
    view.film.kinds = {"red"}
    for on in (False, True):
        view.film.turn(on)
        image = paper.viewport().grab().toImage()
        seen = {image.pixelColor(x, y).name() for box in ((4, 4, 4, 9), (6, 4, 9, 9)) for r in [paper.rect_of(box)]
                for x in range(r.left() + 2, r.right()) for y in range(r.top() + 2, r.bottom())}
        assert (theme.INK["love"].name() in seen) != on


def test_both_tabs_have_the_same_cellophane(window, view):
    window.film.on, window.film.kinds = False, {"red"}
    menu = film.Menu()
    window.film.fill(menu)
    actions = {x.text().partition("\t")[0]: x for x in menu.actions()}
    assert actions["Red"].isChecked() and not actions["Bold"].isChecked()
    actions["Bold"].trigger()
    assert window.film.on and window.film.kinds == {"red", "bold"} and "Take it off" in menu.actions()[0].text()
    assert window.film_button.color == view.film_button.color == "r"
    actions["Red"].trigger()
    assert window.remembered("cellophane") == {"kinds": ["bold"]}
    window.activateWindow()
    view.paper.setFocus()
    assert wait_until(view.paper.writer.hasFocus)
    QTest.keyClick(view.paper.writer, Qt.Key_F8)
    assert wait_until(lambda: not window.film.on, 500)


def test_a_menu_stays_while_ticking(qapp):
    menu, laid = film.Menu(), film.Film(["red"])
    laid.fill(menu)
    menu.popup(QPoint(10, 10))
    place = menu.actionGeometry(next(x for x in menu.actions() if x.text() == "Italic")).center()
    QTest.mouseMove(menu, place)
    QTest.mouseClick(menu, Qt.LeftButton, pos=place)
    assert menu.isVisible() and laid.kinds == {"red", "italic"}
    menu.close()


def test_krr_reads_over_the_signs():
    made = analysis.analyse("T", f"The {RED}drug</span> lowers ==pressure==.")
    assert made.sentences[0].text == "The drug lowers pressure."


def test_a_long_page_stays_quick(book):
    text = "\n\n".join(f"Line {i} with **bold** and {RED}red</span> and ==marked== words." for i in range(1500))
    start = time.monotonic()
    book.show_markdown(render(text)[0], book.note_view)
    assert time.monotonic() - start < 6
    book.film.kinds = {"bold", "red", "marked"}
    book.film.turn(True)
    book.note_view.viewport().grab()
    start = time.monotonic()
    for _ in range(5):
        book.note_view.viewport().grab()
    assert time.monotonic() - start < 1
