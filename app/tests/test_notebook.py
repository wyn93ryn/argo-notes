"""The Notebook: writing live or as code, and sending notes to the Library."""
import pytest
from conftest import wait
from notebook import notes
from notebook.live import LiveText
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu
from test_tree import drop_on, name, row
from test_window import add_lesson, click, editing, text


@pytest.fixture
def book(window, vault_root):
    """The window with the Notebook open, and notes/a/one.md, notes/a/two.md and notes/n.md."""
    (vault_root / "notes/a").mkdir()
    (vault_root / "notes/a/one.md").write_text("# One\n\n**bold**")
    (vault_root / "notes/a/two.md").write_text('---\ntitle: "Two"\ntags: [x]\n---\ntwo')
    (vault_root / "notes/n.md").write_text("a note")
    window.update_list()
    window.tabs.setCurrentWidget(window.notebook)
    window.show()
    window.notes_tree.expandAll()
    return window


def library(window):
    """Each note in the Library with its category."""
    return {(x.data(0, Qt.UserRole + 1), x.parent().text(0)) for x in window.tree.items()
            if str(x.data(0, Qt.UserRole + 1)).startswith("notes/")}


def test_notes_moved_from_the_library_to_the_notebook(book):
    assert [book.tabs.tabText(i) for i in range(3)] == ["Library", "Notebook", "Planner"]
    assert "My notes" not in [x.text(0) for x in book.tree.items()]
    assert [x.text(0) for x in book.notes_tree.items()] == ["My notes", "a", "one", "Two", "n"]


def test_a_note_is_written_where_it_was_clicked(book, vault_root):
    click(book, "n")
    assert editing(book) and text(book) == "a note" and book.focusWidget() is book.notes_tree
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, " more")
    click(book, "one")  # leaving saves
    assert (vault_root / "notes/n.md").read_text() == "a note more" and text(book).startswith("# One")


def test_the_three_modes(book, vault_root):
    click(book, "one")
    before = (vault_root / "notes/a/one.md").read_bytes()
    assert book.modes["live"].isChecked() and not book.editor.text.code
    for mode in ("code", "live", "code"):
        book.modes[mode].click()
        assert editing(book) and book.editor.text.code == (mode == "code") and text(book) == "# One\n\n**bold**"
        assert [x for x in book.modes if book.modes[x].isChecked()] == [mode]
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, "!")
    book.modes["read"].click()
    assert not editing(book) and "bold!" in book.note_view.toPlainText()
    assert (vault_root / "notes/a/one.md").read_bytes() == before + b"!"
    click(book, "n")
    assert not editing(book) and "a note" in book.note_view.toPlainText()
    book.write_at("a note", 0)
    assert editing(book) and book.editor.text.code and book.modes["code"].isChecked()  # the style used last


def test_changing_the_style_is_no_edit(book, vault_root):
    click(book, "one")
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, "!")
    book.editor.save()
    book.modes["code"].click()
    assert not book.editor._unsaved() and not book.editor.timer.isActive()
    book.editor.text.undo()
    assert "!" not in text(book)


def test_code_shows_every_sign(qapp):
    widget = LiveText()
    widget.setPlainText("# Title\n\n- [ ] **task** `x` ⚠️\n> quote")
    widget.resize(500, 300)
    widget.show()
    wait(20)
    assert list(widget._pictures()) and not widget.numbers.isVisible()
    widget.set_code(True)
    wait(20)
    assert not list(widget._pictures()) and widget.numbers.isVisible() and widget.numbers.width() > 20
    assert widget.viewport().x() >= widget.numbers.geometry().right()
    block = widget.document().firstBlock()
    while block.isValid():
        for look in block.layout().formats():
            letters = look.format.font()
            assert look.format.foreground().color().alpha() == 255 and letters.pixelSize() == 12
            assert letters.families()[0] == "GalmuriMono11"
        block = block.next()
    widget.set_code(False)
    wait(20)
    assert list(widget._pictures()) and widget.viewport().x() <= 10
    widget.close()


def test_a_draft_that_is_not_left_stays(book, answers, vault_root, monkeypatch):
    name(book, monkeypatch, "New")
    book.new_note("notes/a")
    book.editor.text.insertPlainText("mine")
    answers.append("Cancel")
    book.notes_tree.setCurrentItem(row(book, "n"))
    wait(50)
    assert "mine" in text(book) and not book.notes_tree.selectedItems()
    answers.append("Save")
    book.modes["read"].click()
    wait(50)
    assert "mine" in (vault_root / "notes/a/New.md").read_text() and "mine" in book.note_view.toPlainText()
    assert book.notes_tree.currentItem().text(0) == "New"


def test_another_tab_does_not_end_a_draft(book, vault_root, monkeypatch):
    name(book, monkeypatch, "New")
    book.new_note("notes")
    book.editor.text.insertPlainText("mine")
    book.tabs.setCurrentWidget(book.library)
    wait(50)
    book.tabs.setCurrentWidget(book.notebook)
    assert editing(book) and "mine" in text(book)


def test_the_open_note_follows_what_is_done_to_its_file(book, answers, vault_root, monkeypatch):
    click(book, "one")
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, "!")
    name(book, monkeypatch, "z")
    book.rename("notes/a")
    path = vault_root / "notes/z/one.md"
    assert book.editor.path == path == book.note and path.read_text().endswith("**!")
    assert book.editor.text.textCursor().atEnd()
    QTest.keyClicks(book.editor.text, "?")
    book.move_file("notes/z/one.md", "notes")
    assert (vault_root / "notes/one.md").read_text().endswith("!?") and not path.exists()
    assert book.editor.save() and not path.exists()
    monkeypatch.setattr(book, "choose", answers.ask)
    monkeypatch.setattr(notes.QFile, "moveToTrash", lambda x: (vault_root / "notes/one.md").unlink() or True)
    answers.append("Move to trash")
    book.trash("notes/one.md")
    assert not editing(book) and book.note is None and not (vault_root / "notes/one.md").exists()


# Sending

def test_one_note_is_sent_and_taken_out_again(book, vault_root):
    path = vault_root / "notes/n.md"
    click(book, "n")
    assert book.send_button.text() == "Send note to Library"
    book.send(book.to_send(), "medicine")
    assert path.read_text() == "---\nlibrary: medicine\n---\na note" and text(book) == path.read_text()
    assert library(book) == {("notes/n.md", "Medicine")} and "Medicine" in book.notes_notice.text()
    assert book.tabs.currentWidget() is book.notebook and book.notes_tree.currentItem().text(0) == "n"
    assert not row(book, "n").icon(0).isNull()
    book.send(["notes/n.md"], "ai")
    assert library(book) == {("notes/n.md", "AI")}
    book.send(["notes/n.md"], "")
    assert path.read_text() == "a note" and not library(book)


def test_several_notes_and_folders_are_sent(book, vault_root):
    click(book, "one")
    click(book, "n", Qt.ControlModifier)
    assert text(book).startswith("# One")  # only selected, not opened
    assert book.send_button.text() == "Send 2 notes to Library" and book.own_selected() == ""
    menu = QMenu(book)
    book.fill_send(menu, book.to_send())
    next(x for x in menu.actions() if x.text() == "Navigation").trigger()
    assert library(book) == {("notes/a/one.md", "Navigation"), ("notes/n.md", "Navigation")}
    assert len(book.notes_tree.selectedItems()) == 2 and "2 notes are" in book.notes_notice.text()
    click(book, "a")
    assert book.send_button.text() == "Send 2 notes to Library"
    book.send(book.to_send(), "humanities")
    assert {x for x in library(book) if x[1] == "Humanities"} == {("notes/a/one.md", "Humanities"),
                                                                  ("notes/a/two.md", "Humanities")}
    assert (vault_root / "notes/a/two.md").read_text() == '---\ntitle: "Two"\ntags: [x]\nlibrary: humanities\n---\ntwo'


def test_unsaved_words_are_sent_too(book, vault_root):
    click(book, "n")
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, " more")
    book.send(["notes/n.md"], "ai")
    assert (vault_root / "notes/n.md").read_text() == "---\nlibrary: ai\n---\na note more"
    QTest.keyClicks(book.editor.text, "!")
    assert book.editor.save() and (vault_root / "notes/n.md").read_text().endswith("a note more!")


@pytest.mark.parametrize("before", [
    b"text", b"", b"a\r\nb\r\n", b'---\r\ntitle: "x"\r\n---\r\nb\r\n', b"---\ntitle: x\n---\n", "가\n".encode(), b"\xff\xfe"])
def test_only_one_line_is_added_and_it_goes_again(tmp_path, before):
    (tmp_path / "notes").mkdir()
    path = tmp_path / "notes/n.md"
    path.write_bytes(before)
    for field in ("ai", "medicine"):
        notes.shelve(tmp_path, "notes/n.md", field)
        assert notes.shelved(tmp_path) == {"notes/n.md": field}
    assert path.read_bytes().count(b"library:") == 1
    notes.shelve(tmp_path, "notes/n.md", "")
    assert path.read_bytes() == before and notes.shelved(tmp_path) == {}


def test_what_cannot_be_sent_is_named(book, vault_root, tmp_path):
    (tmp_path / "far.md").write_text("far")
    (vault_root / "notes/link.md").symlink_to(tmp_path / "far.md")
    (vault_root / "notes/odd.md").write_text("---\nno end")
    book.list_notes()
    book.send(["notes/link.md", "notes/odd.md", "notes/gone.md", "notes/n.md"], "ai")
    said = book.notes_notice.text()
    assert said.startswith("“n” is now in the Library, under AI.") and all(f"“{x}”" in said for x in ("link", "odd", "gone"))
    assert (tmp_path / "far.md").read_text() == "far" and (vault_root / "notes/odd.md").read_text() == "---\nno end"


def test_a_sent_note_in_the_library(book, vault_root, monkeypatch):
    book.send(["notes/n.md"], "ai")
    click(book, "n")  # the first row with this name is the Library's
    assert book.tabs.currentWidget() is book.library and "not a checked source" in book.viewer.toPlainText()
    assert not book.memorize.isEnabled() and book.write_button.isEnabled()
    assert drop_on(book, monkeypatch, "n", "Medicine")
    assert library(book) == {("notes/n.md", "Medicine")} and book.tabs.currentWidget() is book.library
    book.write_button.click()
    assert editing(book) and text(book).endswith("a note")
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, " more")
    book.editor.save()
    book.tabs.setCurrentWidget(book.library)
    wait(50)
    assert "a note more" in book.viewer.toPlainText()  # what is shown there is not the old text


def test_search_in_the_notebook_finds_notes_only(book, vault_root):
    (vault_root / "wiki/w.md").write_text("a note of the wiki")
    book.notes_query.setText("note")
    assert [x.text(0) for x in book.notes_tree.items()] == ["n"]
    book.notes_query.setText("nowhere")
    assert "No note" in book.notes_tree.items()[0].text(0) and not book.to_send()


def test_links_and_summaries_of_a_note(book, vault_root, monkeypatch):
    (vault_root / "wiki/w.md").write_text("# Wiki page")
    (vault_root / "notes/n.md").write_text("[[w]]")
    asked = []
    monkeypatch.setattr(book, "run_claude", lambda prompt, write: asked.append((prompt, write)))
    monkeypatch.setattr("tabs.claude.command_prompt", lambda name, file: f"{name} {file}")
    click(book, "n")
    book.editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(book.editor.text, " more")
    book.summarize_note.click()
    assert asked == [("summarize notes/n.md", False)] and (vault_root / "notes/n.md").read_text() == "[[w]] more"
    book.modes["read"].click()
    book.note_view.anchorClicked.emit("page:w")
    assert book.tabs.currentWidget() is book.library and "Wiki page" in book.viewer.toPlainText()


def test_only_the_note_fills_the_screen(book):
    click(book, "n")
    book.editor._full_screen()
    wait(20)
    assert not book.notes_side.isVisible() and not book.tabs.tabBar().isVisible() and editing(book)
    book.editor._full_screen()
    wait(20)
    assert book.notes_side.isVisible() and book.tabs.tabBar().isVisible()


def test_a_double_click_in_the_finished_note_writes_there(book):
    book.keep_mode("read")
    click(book, "one")
    where = QPointF(book.note_view.cursorRect(book.note_view.document().find("bold")).center())
    QApplication.sendEvent(book.note_view.viewport(), QMouseEvent(
        QEvent.MouseButtonDblClick, where, book.note_view.mapToGlobal(where), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    assert editing(book) and book.editor.text.textCursor().block().text() == "**bold**"


def test_a_lesson_note_is_written_in_the_notebook(book, lesson_folder):
    add_lesson(lesson_folder, "z.md", "zzzzzzzzzzz", "Alone")
    book.write_note("zzzzzzzzzzz")
    assert editing(book) and book.editor.beside.isVisibleTo(book)
