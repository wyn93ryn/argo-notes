import os
import subprocess
import sys
import tempfile
import time

import address
import pytest
from conftest import LESSON, POSIX, REPO, wait
from PySide6.QtCore import QProcess, Qt, QTimer, QUrl
from PySide6.QtGui import QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

NEW = "argo-notes://new?lesson=abcdefghijk"


def editing(window):
    return window.editor.isVisibleTo(window)


def rows(window):
    """The rows of both trees: the Library's, then the Notebook's."""
    return window.tree.items() + window.notes_tree.items()


def tree_of(window, item):
    """The tree with this row; its tab is opened."""
    found = item.treeWidget()
    window.tabs.setCurrentWidget(window.library if found is window.tree else window.notebook)
    return found


def labels(window):
    return [item.text(0) for item in rows(window)]


def text(window):
    return window.editor.text.toPlainText()


def add_lesson(folder, name, id, title, playlist=""):
    (folder / name).write_text(LESSON.replace("abcdefghijk", id).replace("파이썬 1강", title)
                               .replace('"Python"', f'"{playlist}"'), encoding="utf-8")


# From the brief

def test_a_seed_opens_a_new_note_beside_its_transcript(window, vault_root):
    window.go("argo-notes://new?lesson=abcdefghijk")
    assert window.editor.isVisibleTo(window) and "lesson: abcdefghijk" in window.editor.text.toPlainText()
    assert list((vault_root / "notes").iterdir()) == []
    window.editor.save()
    saved = list((vault_root / "notes").iterdir())
    window.go("argo-notes://new?lesson=abcdefghijk")
    assert list((vault_root / "notes").iterdir()) == saved          # the same note, not a second one


def test_notes_open_in_the_editor_and_wiki_pages_to_read(window, vault_root):
    (vault_root / "notes/n.md").write_text("# N")
    (vault_root / "wiki/w.md").write_text("# W")
    window.go("argo-notes://open?file=wiki%2Fw.md")
    assert not window.editor.isVisibleTo(window)
    window.go("argo-notes://open?file=notes%2Fn.md")
    assert window.editor.text.toPlainText() == "# N"


def test_missing_things_are_explained(window):
    window.go("argo-notes://new?lesson=zzzzzzzzzzz")
    assert not window.editor.isVisibleTo(window) and "lesson" in window.notice.text().lower()


def test_lessons_are_listed_and_never_sent_to_claude(window):
    assert "파이썬 1강" in labels(window)
    window.open_lesson("abcdefghijk")
    assert not window.summarize_button.isEnabled() and window.write_button.isEnabled()


# Addresses

@pytest.mark.parametrize("url", ["argo-notes://open?file=notes%2F..%2F..%2Fx.md", "https://example.org", "x" * 5000])
def test_an_invalid_address_is_explained(window, url):
    window.tabs.setCurrentIndex(5)
    window.go(url)
    assert not window.notice.isHidden() and "address" in window.notice.text()
    assert window.tabs.currentIndex() == 0  # where the notice is


@pytest.mark.parametrize("name", ["gone", "가" * 300])
@pytest.mark.parametrize("folder", ["notes", "wiki"])
def test_a_missing_file_is_explained_and_not_created(window, vault_root, folder, name):
    window.go(f"argo-notes://open?file={folder}%2F{name}.md")
    assert not editing(window) and name[:20] in window.notice.text()
    assert list((vault_root / folder).iterdir()) == []


@pytest.mark.parametrize("folder", ["notes", "wiki"])
def test_a_link_out_of_the_vault_is_refused(window, vault_root, tmp_path, folder):
    (tmp_path / "secret.md").write_text("---\nlesson: abcdefghijk\n---\nsecret")
    (tmp_path / "elsewhere").mkdir()
    (tmp_path / "elsewhere/secret.md").write_text("secret")
    (vault_root / folder / "file.md").symlink_to(tmp_path / "secret.md")
    (vault_root / folder / "dir").symlink_to(tmp_path / "elsewhere")
    (vault_root / folder / "loop.md").symlink_to("loop.md")
    for name in ("file.md", "dir%2Fsecret.md", "loop.md"):
        window.notice.clear()
        window.go(f"argo-notes://open?file={folder}%2F{name}")
        assert not editing(window) and window.notice.text()
        assert "secret" not in window.viewer.toPlainText()
    if folder == "notes":
        window.notice.clear()
        window.go(NEW)  # its note is the link
        assert not editing(window) and window.notice.text()


def test_the_notice_goes_when_something_opens(window, vault_root):
    assert window.notice.isHidden()
    (vault_root / "wiki/w.md").write_text("# W")
    (vault_root / "notes/n.md").write_text("# N")
    for open_something in (lambda: window.go("argo-notes://open?file=wiki%2Fw.md"),
                           lambda: window.open_lesson("abcdefghijk"),
                           lambda: window.go("argo-notes://open?file=notes%2Fn.md")):
        window.go("nonsense")
        assert not window.notice.isHidden()
        open_something()
        assert window.notice.isHidden() and not window.notice.text()


def test_a_problem_is_visible_beside_an_open_note(window, vault_root):
    (vault_root / "notes/n.md").write_text("# N")
    window.go("argo-notes://open?file=notes%2Fn.md")
    window.editor.text.insertPlainText("mine ")
    window.go("argo-notes://new?lesson=zzzzzzzzzzz")
    assert editing(window) and text(window) == "mine # N"
    assert window.editor.touched  # not left
    assert "lesson" in window.notes_notice.text() and window.notes_notice.isVisibleTo(window)


def test_an_empty_message_only_comes_to_the_front(window, vault_root):
    window.show()
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    window.showMinimized()
    window.go("")
    assert not window.isMinimized() and window.isVisible()
    assert editing(window) and "mine" in text(window) and window.editor.touched


@pytest.fixture
def raised(window, monkeypatch):
    """What XDG_ACTIVATION_TOKEN was each time the window asked to become active."""
    tokens, activate = [], window.activateWindow
    monkeypatch.setattr(window, "activateWindow",
                        lambda: (tokens.append(os.environ.get("XDG_ACTIVATION_TOKEN")), activate()))
    return tokens


@pytest.mark.parametrize("url", ["", NEW, "nonsense"])
def test_a_token_is_there_only_while_the_window_is_raised(window, raised, url):
    window.go(url, "token")
    assert raised == ["token"] and "XDG_ACTIVATION_TOKEN" not in os.environ
    window.go(url)
    assert raised == ["token", None]


def test_a_token_that_qt_took_is_no_problem(window, monkeypatch):
    monkeypatch.setattr(window, "activateWindow", lambda: os.unsetenv("XDG_ACTIVATION_TOKEN"))
    window.go("", "token")
    assert "XDG_ACTIVATION_TOKEN" not in os.environ


def test_the_open_note_keeps_its_text_and_cursor(window, vault_root):
    (vault_root / "notes/n.md").write_text("one two")
    url = "argo-notes://open?file=notes%2Fn.md"
    window.go(url)
    window.editor.text.moveCursor(QTextCursor.End)
    window.editor.text.insertPlainText(" three")
    window.go(url)
    assert text(window) == "one two three" and window.editor.text.textCursor().position() == 13
    assert (vault_root / "notes/n.md").read_text() == "one two"  # not left, so not saved yet


def test_the_open_draft_keeps_its_text(window):
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    window.go(NEW)  # asks nothing
    assert "mine" in text(window)


# Leaving

@pytest.mark.parametrize("url", ["argo-notes://open?file=notes%2Fn.md", "argo-notes://new?lesson=bbbbbbbbbbb"])
def test_an_address_stops_when_the_note_is_not_left(window, answers, vault_root, lesson_folder, url):
    add_lesson(lesson_folder, "b.md", "bbbbbbbbbbb", "파이썬 1강")
    (vault_root / "wiki/w.md").write_text("# W")
    (vault_root / "notes/n.md").write_text("# N")
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    answers.append("Cancel")
    window.go(url)
    assert editing(window) and "mine" in text(window)
    answers.append("Save")
    window.go(url)
    assert "mine" in (vault_root / "notes/파이썬 1강.md").read_text()
    assert "mine" not in text(window) or not editing(window)


def test_a_draft_saved_on_leaving_keeps_its_name(window, answers, vault_root, lesson_folder):
    add_lesson(lesson_folder, "b.md", "bbbbbbbbbbb", "파이썬 1강")  # the same title
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    answers.append("Save")
    window.go("argo-notes://new?lesson=bbbbbbbbbbb")
    assert window.editor.path == vault_root / "notes/파이썬 1강 2.md" and window.editor.save()


def test_a_note_written_again_on_leaving_is_the_lessons_note(window, answers, vault_root):
    window.go(NEW)
    window.editor.save()
    window.editor.path.unlink()
    answers.append("Save")
    window.go(NEW)
    assert [p.name for p in (vault_root / "notes").iterdir()] == ["파이썬 1강.md"]
    assert window.editor.disk is not None


def test_closing_waits_for_the_note(window, answers, monkeypatch):
    stopped = []
    monkeypatch.setattr(window, "stop", lambda: stopped.append("claude"))
    window.listener = type("Listener", (), {"close": lambda self: stopped.append("listener")})()
    window.show()
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    answers.append("Cancel")
    assert not window.close() and window.isVisible() and stopped == []
    answers.append("Discard")
    assert window.close() and stopped == ["claude", "listener"]


def test_going_to_a_wiki_page_leaves_full_screen(window, vault_root):
    (vault_root / "wiki/w.md").write_text("# W")
    window.show()
    window.go(NEW)
    window.showFullScreen()
    window.go("argo-notes://open?file=wiki%2Fw.md")
    assert not editing(window) and not window.isFullScreen()


def test_an_address_waits_while_a_question_is_open(window, vault_root):
    (vault_root / "wiki/w.md").write_text("A dose ⚠️ verify")
    (vault_root / "wiki/other.md").write_text("# Other")
    window.open_page("wiki/w.md")

    def answer():
        window.go("argo-notes://open?file=wiki%2Fother.md")
        box = QApplication.activeModalWidget()
        box.button(QMessageBox.Yes).click()
    QTimer.singleShot(50, answer)
    window.verify(0)
    assert "✅ verified" in (vault_root / "wiki/w.md").read_text()
    assert (vault_root / "wiki/other.md").read_text() == "# Other"


def test_verified_is_written_in_the_page_asked_about(window, vault_root, monkeypatch):
    for name in ("w", "new"):
        (vault_root / f"wiki/{name}.md").write_text(f"{name} ⚠️ verify")
    window.open_page("wiki/w.md")

    def question(*_):
        window.open_page("wiki/new.md")  # as when Claude finishes meanwhile
        return QMessageBox.Yes
    monkeypatch.setattr(QMessageBox, "question", question)
    window.verify(0)
    assert (vault_root / "wiki/w.md").read_text().startswith("w ✅ verified")
    assert (vault_root / "wiki/new.md").read_text() == "new ⚠️ verify"


# Transcripts

def test_a_note_shows_its_transcript_if_the_lesson_exists(window, vault_root):
    (vault_root / "notes/a.md").write_text("---\nlesson: abcdefghijk\n---\n")
    (vault_root / "notes/b.md").write_text("---\nlesson: zzzzzzzzzzz\n---\n")
    window.go("argo-notes://open?file=notes%2Fa.md")
    assert window.editor.beside.isVisibleTo(window) and "변수" in window.editor.transcript.toPlainText()
    for url in ("argo-notes://open?file=notes%2Fb.md", "argo-notes://new?lesson=zzzzzzzzzzz"):
        window.go(url)
        assert window.editor.path.name == "b.md" and not window.editor.beside.isVisibleTo(window)


def test_a_lesson_is_shown_and_its_note_offered(window, vault_root):
    window.open_lesson("abcdefghijk")
    assert "변수를 배웁니다" in window.viewer.toPlainText() and "retrieved" not in window.viewer.toPlainText()
    assert window.write_button.text() == "Write a note"
    window.write_button.click()
    assert editing(window) and window.editor.disk is None
    window.editor.save()
    window.open_lesson("abcdefghijk")
    assert window.write_button.text() == "Open its note"
    window.write_button.click()
    assert window.editor.path == vault_root / "notes/파이썬 1강.md"


def test_the_write_button_edits_notes_only(window, vault_root):
    assert not window.write_button.isEnabled()
    (vault_root / "notes/n.md").write_text("# N")
    (vault_root / "wiki/w.md").write_text("# W")
    window.open_page("wiki/w.md")
    assert not window.write_button.isEnabled() and window.summarize_button.isEnabled()
    window.open_page("notes/n.md")
    assert window.write_button.isEnabled() and window.write_button.text() == "Edit note"
    window.write_button.click()
    assert editing(window) and text(window) == "# N"


def test_nothing_acts_on_a_lesson(window, vault_root, lesson_folder, monkeypatch):
    path = lesson_folder / "Python/파이썬 1강.md"
    path.write_text(LESSON + "\n[v](verify:1) memorize: false MRN: 1234567\n", encoding="utf-8")
    before = path.read_bytes()
    (vault_root / "wiki/w.md").write_text("---\nmemorize: true\n---\n⚠️ verify")
    window.open_page("wiki/w.md")
    window.open_lesson("abcdefghijk")
    monkeypatch.setattr(QMessageBox, "question", lambda *_: pytest.fail("asked"))
    monkeypatch.setattr(QMessageBox, "warning", lambda *_: pytest.fail("warned"))
    monkeypatch.setattr(window, "run_claude", lambda *_, **__: pytest.fail("sent"))
    assert not window.memorize.isEnabled() and not window.memorize.isChecked()
    window.set_memorize(True)
    window.verify(1)
    window.summarize()
    window.follow(QUrl("verify:1"))
    window.follow(QUrl("page:w"))
    assert path.read_bytes() == before and "변수" in window.viewer.toPlainText()
    assert "✅" not in (vault_root / "wiki/w.md").read_text()


def test_claude_finishing_does_not_offer_a_lesson(window, monkeypatch):
    class Done:
        def readAll(self):
            return b"ok"

        def state(self):
            return QProcess.NotRunning
    window.open_lesson("abcdefghijk")
    window.process = Done()
    window.claude_done(0, None)
    assert not window.summarize_button.isEnabled()


def test_opening_a_page_while_claude_works_does_not_offer_it_again(window, vault_root, monkeypatch):
    class Working:
        def state(self):
            return QProcess.Running
    (vault_root / "wiki/w.md").write_text("# W")
    window.process = Working()
    monkeypatch.setattr(window, "stop", lambda: None)
    window.open_page("wiki/w.md")
    assert not window.summarize_button.isEnabled()


def test_only_web_links_open_from_a_transcript(window, opened):
    window.open_lesson("abcdefghijk")
    urls = ["https://www.youtube.com/watch?v=abcdefghijk&t=5s", "http://example.org/"]
    for url in [*urls, "file:///etc/passwd", "argo-notes://new?lesson=abcdefghijk", "javascript:x", "relative.md"]:
        window.follow(QUrl(url))
        window.editor.link.emit(QUrl(url))
    assert opened == [url for url in urls for _ in range(2)]


# The Library

def test_lessons_are_in_the_library_by_playlist_and_notes_in_the_notebook(window, vault_root, lesson_folder):
    (vault_root / "notes/n.md").write_text("# N")
    add_lesson(lesson_folder, "z.md", "zzzzzzzzzzz", "Alone")
    window.list_pages()
    window.list_notes()
    assert labels(window)[-6:] == ["Lessons", "Python", "파이썬 1강", "Alone", "My notes", "n"]
    assert not rows(window)[-5].flags() & Qt.ItemIsSelectable
    window.tree.setCurrentItem(rows(window)[-4])
    assert "변수" in window.viewer.toPlainText()


def click(window, label, keys=Qt.NoModifier):
    item = next(item for item in rows(window) if item.text(0) == label)
    tree = tree_of(window, item)
    tree.scrollToItem(item)
    QTest.mouseClick(tree.viewport(), Qt.LeftButton, keys, tree.visualItemRect(item).center())


def test_what_was_chosen_before_can_be_chosen_again(window, vault_root):
    (vault_root / "wiki/w.md").write_text("# W")
    (vault_root / "text/s.md").write_text("# Source")
    (vault_root / "notes/n.md").write_text("---\nlibrary: ai\n---\na note")
    window.list_pages()
    window.show()
    others = (lambda: window.go("argo-notes://open?file=wiki%2Fw.md"), lambda: window.open_source("text/s", ""))
    for label, shown in (("파이썬 1강", "변수"), ("n", "a note")):
        for open_other in others:
            click(window, label)
            assert shown in window.viewer.toPlainText() and window.tree.currentItem().text(0) == label
            open_other()
            assert shown not in window.viewer.toPlainText() and not window.tree.selectedItems()
            click(window, label)
            assert shown in window.viewer.toPlainText()


def test_a_source_clears_the_notice(window, vault_root):
    (vault_root / "text/s.md").write_text("# Source")
    window.go("nonsense")
    window.open_source("text/s", "Source")
    assert window.notice.isHidden() and "Source" in window.viewer.toPlainText()


@POSIX
def test_a_note_that_cannot_be_read_does_not_hide_the_others(window, vault_root):
    (vault_root / "notes/dangling.md").symlink_to("nowhere")
    locked = vault_root / "notes/locked.md"
    locked.write_text("x")
    locked.chmod(0)
    window.list_pages()
    window.list_notes()
    assert labels(window)[-1] == "My notes"
    (vault_root / "notes/n.md").write_text("# N")
    window.list_notes()
    assert labels(window)[-2:] == ["My notes", "n"]


def test_lessons_are_not_searched(window):
    window.query.setText("파이썬")
    assert labels(window)[:-1] == ["The wiki doesn't know this."]


def test_without_lessons_there_is_no_heading(window, monkeypatch, tmp_path):
    monkeypatch.setenv("ARGO_LESSONS", str(tmp_path / "none"))
    window.list_pages()
    assert "Lessons" not in labels(window)


def test_many_long_lessons_are_listed_quickly(window, lesson_folder):
    for number in range(35):
        add_lesson(lesson_folder, f"{number}.md", f"long{number:07}", f"L{number}")
        with (lesson_folder / f"{number}.md").open("a", encoding="utf-8") as file:
            file.write("**0:00:01** 안녕하세요.\n\n" * 17000)
    start = time.process_time()
    window.list_pages()
    assert time.process_time() - start < 5 and "L34" in labels(window)


def test_closing_the_editor_shows_the_note_just_written(window, vault_root, monkeypatch):
    monkeypatch.setattr(window, "refresh", lambda: pytest.fail("checked the whole vault"))
    window.tabs.setCurrentIndex(6)
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    window.editor.save()
    window.editor.done_button.click()
    wait(50)
    assert not editing(window) and window.tabs.currentIndex() == 1
    assert "mine" in window.note_view.toPlainText() and window.modes["read"].isChecked()
    assert labels(window).count("파이썬 1강") == 2  # the note and the lesson


def test_closing_a_draft_never_saved_leaves_nothing(window, answers, vault_root):
    (vault_root / "wiki/w.md").write_text("before")
    window.open_page("wiki/w.md")
    window.go(NEW)
    window.editor.text.insertPlainText("mine")
    answers.append("Discard")
    window.editor.done_button.click()
    assert not editing(window) and window.viewer.toPlainText() == "before"
    assert window.note is None and window.paper.currentWidget() is window.no_note
    assert list((vault_root / "notes").iterdir()) == []


def activate(window):
    """Another window is used, then this one again."""
    other = QWidget()
    other.show()
    other.activateWindow()
    assert QTest.qWaitForWindowActive(other)
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    wait(50)
    other.deleteLater()


@pytest.fixture
def shown(window, vault_root):
    """The window with more notes than fit in the list."""
    for number in range(60):
        (vault_root / f"notes/n{number:02}.md").write_text(f"note {number}")
    window.list_notes()
    window.keep_mode("read")
    window.tabs.setCurrentWidget(window.notebook)
    window.show()
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    wait(50)
    return window


def top(window):
    return window.notes_tree.itemAt(1, 1).text(0)


def test_a_new_lesson_is_listed_when_the_window_becomes_active(shown, lesson_folder, monkeypatch):
    click(shown, "n30")
    shown.notes_query.setFocus()
    before, page = top(shown), shown.note_view.document().toRawText()
    chosen = []  # a failure inside a Qt slot would go unnoticed
    monkeypatch.setattr(shown, "choose_note", chosen.append)
    add_lesson(lesson_folder, "z.md", "zzzzzzzzzzz", "Alone")
    activate(shown)
    assert "Alone" in labels(shown) and not chosen
    assert shown.notes_tree.currentItem().text(0) == "n30" and shown.notes_tree.currentItem().isSelected()
    assert top(shown) == before != labels(shown)[0]
    assert shown.notes_query.hasFocus() and shown.note_view.document().toRawText() == page


def test_the_list_stays_in_place_when_something_comes_above(shown, vault_root):
    click(shown, "n30")
    before = top(shown)
    for name in "abc":
        (vault_root / f"notes/{name}.md").write_text("new")
    activate(shown)
    assert "a" in labels(shown) and top(shown) == before
    assert shown.notes_tree.currentItem().text(0) == "n30"


def test_a_chosen_note_that_is_gone_is_not_replaced(shown, vault_root):
    click(shown, "n30")
    (vault_root / "notes/n30.md").unlink()
    activate(shown)
    assert "n30" not in labels(shown) and not shown.notes_tree.selectedItems()
    assert shown.note_view.toPlainText() == "note 30"


def test_nothing_is_reloaded_when_nothing_changed(shown):
    click(shown, "n30")
    items = rows(shown)
    activate(shown)
    assert all(old is new for old, new in zip(items, rows(shown), strict=True))


def test_a_search_is_kept_and_done_again(shown, vault_root):
    shown.notes_query.setText("note")
    (vault_root / "notes/late.md").write_text("a note")
    activate(shown)
    assert shown.notes_query.text() == "note" and "late" in labels(shown) and "My notes" not in labels(shown)


def test_a_list_that_cannot_be_read_just_now_stays(shown, vault_root):
    before = labels(shown)
    (vault_root / "wiki/gone.md").symlink_to("nowhere.md")
    activate(shown)
    assert labels(shown) == before


def test_the_list_is_renewed_beside_an_open_note(shown, vault_root):
    shown.keep_mode("live")
    click(shown, "n30")
    shown.editor.text.setFocus()
    shown.editor.text.insertPlainText("mine ")
    (vault_root / "notes/late.md").write_text("x")
    activate(shown)
    assert "late" in labels(shown) and editing(shown) and text(shown) == "mine note 30"
    assert shown.editor.text.hasFocus() and shown.notes_tree.currentItem().text(0) == "n30"


def test_the_list_waits_while_a_question_is_open(shown, lesson_folder):
    add_lesson(lesson_folder, "z.md", "zzzzzzzzzzz", "Alone")
    listed = []

    def look(box):
        shown.activateWindow()
        shown.update_list()
        listed.append("Alone" in labels(shown))
        box.close()
    count, pages_listed = [], shown.pages_listed
    shown.pages_listed = lambda: count.append(1) or pages_listed()
    press(shown, look)
    wait(200)
    assert listed == [False] and "Alone" in labels(shown) and len(count) == 1


# Questions

def press(window, act):
    """Ask in the real box, act on it, and return the answer and the labels as shown, left to right."""
    seen = []

    def answer():
        box = QApplication.activeModalWidget()
        seen.extend(b.text().replace("&", "") for b in sorted(box.buttons(), key=lambda b: b.x()))
        act(box)
    QTimer.singleShot(100, answer)
    return window.choose("<b>“n.md”</b> changed", ["Keep mine", "Load the other", "Cancel"]), seen


def test_the_question_box(window):
    window.show()
    for number, name in enumerate(["Keep mine", "Load the other", "Cancel"]):
        chosen, seen = press(window, lambda box, number=number: box.buttons()[number].click())
        assert chosen in seen and seen == ["Keep mine", "Load the other", "Cancel"]
        chosen, _ = press(window, lambda box, name=name: next(
            b for b in box.buttons() if b.text().replace("&", "") == name).click())
        assert chosen == name
    assert press(window, lambda box: QTest.keyClick(box, Qt.Key_Escape))[0] == "Cancel"
    assert press(window, lambda box: box.close())[0] == "Cancel"


# Starting

START = """
import sys
from pathlib import Path
sys.path[:0] = [{app!r}, {scripts!r}]
import address, argo_notes
from tabs import common
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox
address.NAME = {name!r}
common.ROOT = Path({root!r})
QMessageBox.warning = lambda *a: print("BOX", a[-1], flush=True)
{extra}
class Window(argo_notes.Window):
    def show(self):
        first = not self.isVisible()
        super().show()
        if first:
            print("READY", flush=True)
            QTimer.singleShot({life}, self.finish)
    def finish(self):
        print("EDITING", self.editor.isVisibleTo(self), self.page and self.page.name, self.notice.text(), flush=True)
        self.editor.touched = False
        self.close()
argo_notes.Window = Window
sys.argv = ["argo_notes.py", *sys.argv[1:]]
argo_notes.main()
"""


@pytest.fixture
def sockets():
    """A folder with a short path: macOS allows a socket only 103 bytes."""
    with tempfile.TemporaryDirectory(prefix="argo", dir=None if sys.platform == "win32" else "/tmp", ignore_cleanup_errors=True) as folder:
        yield folder


@pytest.fixture
def start(vault_root, lesson_folder, sockets):
    """Start Argo in its own process, on the scratch vault and a name of its own."""
    name, processes = f"argo-test-{os.getpid()}-{time.monotonic_ns()}", []
    (vault_root / "wiki/littles-law.md").write_text("# L")

    def run(*arguments, life=300, extra=""):
        code = START.format(app=str(REPO / "app"), scripts=str(REPO / "scripts"), name=name, root=str(vault_root),
                            life=life, extra=extra)
        processes.append(subprocess.Popen(
            [sys.executable, "-c", code, *arguments], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            env=os.environ | {"ARGO_LESSONS": str(lesson_folder), "TMPDIR": sockets}))
        return processes[-1]
    run.name = name
    yield run
    for process in processes:
        process.kill()
        process.communicate()


def test_the_first_start(start):
    out, _ = start().communicate(timeout=20)
    assert out.splitlines() == ["READY", "EDITING False littles-law.md "]


def test_the_first_start_with_an_address(start):
    out, _ = start(NEW).communicate(timeout=20)
    assert out.splitlines() == ["READY", "EDITING True None "]


def test_the_first_start_with_nonsense(start):
    out, _ = start("nonsense").communicate(timeout=20)
    assert out.splitlines() == ["READY", "EDITING False None Argo cannot open this address: nonsense"]


def test_a_second_start_hands_its_address_over(start):
    first = start(life=4000)
    assert first.stdout.readline() == "READY\n"
    second = start(NEW)
    assert second.communicate(timeout=20)[0] == "" and second.returncode == 0
    assert "EDITING True" in first.communicate(timeout=20)[0]


# Says which token there was when the window asked to become active, and whether one is left.
RAISED = """
import os
class Raised(argo_notes.Window):
    def activateWindow(self):
        print("RAISED", os.environ.get("XDG_ACTIVATION_TOKEN"), flush=True)
        super().activateWindow()
    def closeEvent(self, event):
        print("LEFT", os.environ.get("XDG_ACTIVATION_TOKEN"), flush=True)
        super().closeEvent(event)
argo_notes.Window = Raised
"""
# As Qt may: the variables are gone once there is a QApplication.
TAKEN = """
import os
class Application(QApplication):
    def __init__(self, arguments):
        super().__init__(arguments)
        os.environ.pop("XDG_ACTIVATION_TOKEN", None)
        os.environ.pop("DESKTOP_STARTUP_ID", None)
QApplication = Application
"""


@pytest.mark.parametrize("variable", ["XDG_ACTIVATION_TOKEN", "DESKTOP_STARTUP_ID"])
@pytest.mark.parametrize("arguments", [[NEW], []])
def test_a_second_start_hands_its_token_over(start, monkeypatch, variable, arguments):
    first = start(life=4000, extra=RAISED)
    assert first.stdout.readline() == "READY\n"
    monkeypatch.setenv(variable, "a-token")
    assert start(*arguments, extra=TAKEN).communicate(timeout=20)[0] == ""
    out = first.communicate(timeout=20)[0].splitlines()
    assert (out[0], out[-1]) == ("RAISED a-token", "LEFT None")


# Types in each note opened, and answers Cancel once a second address has arrived.
ASKED = """
class Asked(argo_notes.Window):
    def show_editor(self, *arguments):
        super().show_editor(*arguments)
        self.editor.text.insertPlainText("mine")
        print("TYPED", flush=True)
    def choose(self, question, answers):
        timer = QTimer(self, interval=20)
        def look():
            box = QApplication.activeModalWidget()
            if box and "not opened" in self.notes_notice.text():
                timer.stop()
                box.defaultButton().click()
        timer.timeout.connect(look)
        timer.start()
        print("ASKED", flush=True)
        answer = super().choose(question, answers)
        QTimer.singleShot(200, lambda: (print(answer, "mine" in self.editor.text.toPlainText()), self.finish()))
        return answer
argo_notes.Window = Asked
"""


def test_an_address_that_asks_a_question_does_not_crash(start, sockets, tmp_path, monkeypatch):
    monkeypatch.setenv("TMPDIR", sockets)  # where the other process has its socket
    add_lesson(tmp_path / "Korean Lessons", "b.md", "bbbbbbbbbbb", "Other")
    other = "argo-notes://new?lesson=bbbbbbbbbbb"
    for _ in range(4):
        argo = start(NEW, life=15000, extra=ASKED)
        assert [argo.stdout.readline() for _ in range(2)] == ["READY\n", "TYPED\n"]
        assert address.hand_over(start.name, other)
        assert argo.stdout.readline() == "ASKED\n"
        assert address.hand_over(start.name, other)
        out, _ = argo.communicate(timeout=20)
        assert argo.returncode == 0 and out.startswith("Cancel True\nEDITING True ")


def test_no_second_window_if_the_first_does_not_answer(start):
    out, _ = start(extra="address.hand_over = lambda *a: False\n"
                         "address.Listener = type('L', (), {'__init__': lambda s, n: None, 'listening': False})"
                   ).communicate(timeout=20)
    assert out.startswith("BOX") and "READY" not in out


def test_an_address_comes_as_an_event_on_macos(qapp):
    from argo_notes import Addresses
    from PySide6.QtGui import QFileOpenEvent
    addresses = Addresses()
    qapp.installEventFilter(addresses)
    try:
        assert addresses.first(50) == ""
        QApplication.postEvent(qapp, QFileOpenEvent(QUrl("argo-notes://open?file=notes%2F%ED%95%9C.md")))
        assert address.parse(addresses.first()) == ("open", "notes/한.md")
    finally:
        qapp.removeEventFilter(addresses)
