import os
import re
import stat
import sys
import time
from dataclasses import replace

import pytest
from conftest import POSIX, wait, wait_until
from library import lessons
from notebook import editor as module
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QFont, QTextCursor
from PySide6.QtTest import QTest


def names(folder):
    return sorted(p.name for p in folder.iterdir())


def type_at_end(editor, text):
    editor.text.moveCursor(QTextCursor.End)
    editor.text.insertPlainText(text)


# From the brief

def test_a_new_note_exists_only_once_saved(editor, tmp_path):
    path = tmp_path / "a.md"
    editor.open(path, None, draft="# A\n")
    editor.text.appendPlainText("x")
    wait(2500)
    assert not path.exists()
    assert editor.save() and path.read_text() == "# A\n\nx"


def test_saves_by_itself_after_the_first_time(editor, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("new")
    assert editor.state.text() == "a.md: Not saved yet"
    assert wait_until(lambda: path.read_text() == "new", 4000)
    assert editor.state.text() == "a.md: Saved"


def test_never_writes_over_a_change_made_elsewhere(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    path.write_text("from elsewhere")
    editor.text.setPlainText("mine")
    answers.append("Cancel")
    assert not editor.save()
    assert path.read_text() == "from elsewhere" and editor.text.toPlainText() == "mine"
    answers.append("Keep mine")
    assert editor.save()
    assert path.read_text() == "mine"


def test_leaving_an_unsaved_new_note_asks(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    editor.open(path, None, draft="# A")
    assert editor.leave()
    editor.open(path, None, draft="# A")
    editor.text.appendPlainText("x")
    answers.append("Cancel")
    assert not editor.leave()
    answers.append("Discard")
    assert editor.leave()
    assert not path.exists()


def test_the_transcript_is_beside_the_note_and_read_only(editor, lesson_folder, tmp_path):
    editor.open(tmp_path / "a.md", lessons.find(lesson_folder, "abcdefghijk"), draft="")
    assert editor.transcript.isVisibleTo(editor) and editor.transcript.isReadOnly()
    editor.open(tmp_path / "b.md", None, draft="")
    assert not editor.transcript.isVisibleTo(editor)


# First save

def test_first_save_makes_the_folder_and_nothing_before(editor, tmp_path):
    path = tmp_path / "notes" / "a.md"
    editor.open(path, None, draft="# A")
    editor.text.appendPlainText("x")
    wait(2300)
    assert names(tmp_path) == []
    assert editor.save()
    assert names(tmp_path / "notes") == ["a.md"]
    editor.text.appendPlainText("y")
    assert wait_until(lambda: path.read_text() == "# A\nx\ny", 4000)
    assert names(tmp_path / "notes") == ["a.md"]


def test_an_untouched_draft_can_be_saved(editor, tmp_path):
    editor.open(tmp_path / "a.md", None, draft="# A")
    assert editor.state.text() == "a.md: Not saved yet"
    assert editor.save() and (tmp_path / "a.md").read_text() == "# A"


def test_a_file_that_took_the_drafts_name_is_asked_about(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    editor.open(path, None, draft="mine")
    path.write_text("theirs")
    answers.append("Cancel")
    assert not editor.save()
    assert path.read_text() == "theirs" and names(tmp_path) == ["a.md"]


@pytest.mark.parametrize("path_exists", [False, True])
def test_a_change_at_the_last_moment_is_asked_about(editor, answers, tmp_path, monkeypatch, path_exists):
    path = tmp_path / "a.md"
    if path_exists:
        path.write_text("old")
        editor.open(path, None)
    else:
        editor.open(path, None, draft="old")
    editor.text.setPlainText("mine")
    sync = os.fsync

    def another_writer(file):
        sync(file)
        path.write_text("theirs")
    monkeypatch.setattr(module.os, "fsync", another_writer)
    answers.append("Cancel")
    assert not editor.save()
    assert path.read_text() == "theirs" and names(tmp_path) == ["a.md"]


def test_a_change_while_the_question_is_open_is_asked_about_again(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("mine")
    path.write_text("first")

    def ask(question, choices):
        if path.read_text() == "first":
            path.write_text("second")
        return answers.ask(question, choices)
    editor.ask = ask
    answers += ["Keep mine", "Cancel"]
    assert not editor.save()
    assert path.read_text() == "second"


# Changed elsewhere

def test_autosave_stops_at_a_change_made_elsewhere(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    path.write_text("theirs")
    editor.text.setPlainText("mine")
    wait(2300)
    assert path.read_text() == "theirs"
    assert "changed elsewhere" in editor.state.text()
    editor.text.appendPlainText("more")
    assert "changed elsewhere" in editor.state.text()
    answers.append("Load the other")
    assert editor.leave()
    assert editor.text.toPlainText() == "theirs" and path.read_text() == "theirs"
    assert editor.state.text() == "a.md: Saved"


def test_loading_the_other_can_be_undone(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    path.write_text("theirs")
    editor.text.setPlainText("mine")
    answers.append("Load the other")
    assert editor.save()
    editor.text.undo()
    assert editor.text.toPlainText() == "mine"


def test_the_other_text_is_not_loaded_if_it_is_not_text(editor, answers, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    path.write_bytes(b"\xff\xfe")
    editor.text.setPlainText("mine")
    answers.append("Load the other")
    assert not editor.save()
    assert editor.text.toPlainText() == "mine" and not editor.text.isReadOnly()
    assert path.read_bytes() == b"\xff\xfe" and "UTF-8" in editor.state.text()


def test_the_same_change_made_elsewhere_is_no_conflict(editor, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    path.write_text("same")
    editor.text.setPlainText("same")
    assert editor.save()


def test_a_deleted_file_is_written_again_only_by_save(editor, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    path.unlink()
    editor.text.setPlainText("mine")
    wait(2300)
    assert names(tmp_path) == [] and "deleted" in editor.state.text()
    assert editor.save() and path.read_text() == "mine"


# Failures

def test_a_failed_write_keeps_the_text_and_says_why(editor, answers, tmp_path, monkeypatch):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("mine")
    with monkeypatch.context() as patch:
        patch.setattr(module.os, "fsync", full)
        assert not editor.save()
        answers.append("Save")
        assert not editor.leave()
        assert "No space left on device" in editor.state.text()
    assert path.read_text() == "old" and names(tmp_path) == ["a.md"]
    assert editor.text.toPlainText() == "mine"
    assert editor.save() and path.read_text() == "mine"


def test_a_file_that_may_not_be_written_is_left_alone(editor, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    path.chmod(0o444)
    editor.open(path, None)
    editor.text.setPlainText("mine")
    assert not editor.save()
    assert path.read_text() == "old" and "read-only" in editor.state.text()


@pytest.mark.parametrize("data", [b"ok \xff\xfe", "\ufffe\u6100".encode()])
def test_what_cannot_be_kept_exactly_is_not_edited(editor, tmp_path, data):
    path = tmp_path / "a.md"
    path.write_bytes(data)
    editor.open(path, None)
    assert editor.text.isReadOnly() and "Cannot be edited" in editor.state.text()
    assert not editor.save() and editor.leave() and path.read_bytes() == data
    editor.open(tmp_path / "b.md", None, draft="")
    assert not editor.text.isReadOnly()


def test_a_missing_file_is_explained(editor, tmp_path):
    editor.open(tmp_path / "a.md", None)
    assert editor.text.isReadOnly() and "Cannot be edited" in editor.state.text()
    assert editor.leave() and names(tmp_path) == []


# The file's own form

@pytest.mark.parametrize("before, after", [
    (b"a\r\nb\r\n", b"a\r\nb\r\nx"),
    (b"a\nb", b"a\nbx"),
    (b"a\rb\r", b"a\rb\rx"),
    (b"a\r\nb\nc\rd\n", b"a\r\nb\nc\rd\nx"),
    (b"\xef\xbb\xbfa\n", b"\xef\xbb\xbfa\nx"),
    ("각\u00a0\u2028나\u2029다\n".encode(), "각\u00a0\u2028나\u2029다\nx".encode()),
])
def test_only_the_edit_changes(editor, tmp_path, before, after):
    path = tmp_path / "a.md"
    path.write_bytes(before)
    editor.open(path, None)
    type_at_end(editor, "x")
    assert editor.save()
    assert path.read_bytes() == after


def test_a_new_line_ends_as_the_others_do(editor, tmp_path):
    path = tmp_path / "a.md"
    path.write_bytes(b"a\r\nb\nc\r\n")
    editor.open(path, None)
    editor.text.insertPlainText("new\n")
    assert editor.save()
    assert path.read_bytes() == b"new\r\na\r\nb\nc\r\n"


def test_shift_enter_is_an_ordinary_line_break(editor, tmp_path):
    editor.open(tmp_path / "a.md", None, draft="")
    QTest.keyClicks(editor.text, "a")
    QTest.keyClick(editor.text, Qt.Key_Return, Qt.ShiftModifier)
    QTest.keyClicks(editor.text, "b")
    assert editor.save() and (tmp_path / "a.md").read_bytes() == b"a\nb"


@POSIX
def test_permissions_and_links_are_kept(editor, tmp_path):
    target = tmp_path / "elsewhere" / "real.md"
    target.parent.mkdir()
    target.write_text("old")
    target.chmod(0o640)
    path = tmp_path / "a.md"
    path.symlink_to(target)
    editor.open(path, None)
    editor.text.setPlainText("new")
    assert editor.save()
    assert path.is_symlink() and target.read_text() == "new"
    assert stat.S_IMODE(target.stat().st_mode) == 0o640
    assert names(tmp_path) == ["a.md", "elsewhere"] and names(target.parent) == ["real.md"]


def test_the_longest_name_can_be_saved(editor, tmp_path):
    path = tmp_path / ("가" * 84 + ".md")
    editor.open(path, None, draft="x")
    assert editor.save() and names(tmp_path) == [path.name]


def test_a_leftover_part_file_is_never_followed(editor, tmp_path):
    other = tmp_path / "other"
    other.write_text("precious")
    (tmp_path / ".a.md.part").symlink_to(other)
    editor.open(tmp_path / "a.md", None, draft="x")
    assert editor.save() and other.read_text() == "precious"


# Leaving

def full(*_):
    raise OSError(28, "No space left on device")


@pytest.fixture
def autosaved(editor, tmp_path):
    """An open note whose text "mine" the editor has written by itself."""
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("mine")
    assert wait_until(lambda: path.read_text() == "mine", 4000)
    return path


def test_leaving_an_existing_note_saves_it_without_asking(editor, tmp_path):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("mine")
    assert editor.leave() and path.read_text() == "mine"


@pytest.mark.parametrize("change", [lambda p: p.write_text("theirs"), lambda p: p.unlink(),
                                    lambda p: (p.unlink(), p.mkdir())])
def test_a_note_only_viewed_is_left_without_a_question(editor, tmp_path, change):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    change(path)
    assert editor.leave()


def test_leaving_after_the_file_was_deleted_asks(editor, answers, autosaved):
    autosaved.unlink()
    questions, ask = [], editor.ask
    editor.ask = lambda question, choices: questions.append(question) or ask(question, choices)
    answers.append("Cancel")
    assert not editor.leave()
    assert "deleted elsewhere" in questions[0] and "deleted elsewhere" in editor.state.text()
    answers.append("Discard")
    assert editor.leave() and not autosaved.exists()
    assert editor.leave()  # settled: closing the window later does not ask again


def test_leaving_can_write_a_deleted_file_again(editor, answers, autosaved):
    autosaved.unlink()
    answers.append("Save")
    assert editor.leave() and autosaved.read_text() == "mine"


@pytest.mark.parametrize("answer, left, on_disk, in_editor", [
    ("Keep mine", True, "mine!", "mine!"),
    ("Load the other", True, "old", "old"),
    ("Cancel", False, "old", "mine!"),
])
def test_leaving_after_the_file_was_changed_asks(editor, answers, autosaved, answer, left, on_disk, in_editor):
    autosaved.write_text("old")  # as it was before: still not what was written last
    type_at_end(editor, "!")
    answers.append(answer)
    assert editor.leave() is left
    assert autosaved.read_text() == on_disk and editor.text.toPlainText() == in_editor


@pytest.mark.parametrize("theirs", [b"theirs", b"\xff\xfe"])
def test_leaving_a_saved_note_changed_elsewhere_asks_nothing(editor, autosaved, theirs):
    autosaved.write_bytes(theirs)
    closed = []
    editor.closed.connect(lambda: closed.append(1))
    QTest.mouseClick(editor.done_button, Qt.LeftButton)
    assert closed and autosaved.read_bytes() == theirs
    assert editor.leave()  # settled


def test_text_typed_and_taken_back_is_nothing_unsaved(editor, autosaved):
    autosaved.write_text("theirs")
    type_at_end(editor, "!")
    wait(2300)
    assert "changed elsewhere" in editor.state.text()
    editor.text.undo()
    assert editor.leave() and autosaved.read_text() == "theirs"


def test_a_file_that_cannot_be_read_is_not_safe_to_leave(editor, answers, autosaved):
    autosaved.unlink()
    autosaved.mkdir()
    answers.append("Cancel")
    assert not editor.leave() and ("Permission denied" if sys.platform == "win32" else "Is a directory") in editor.state.text()
    answers.append("Discard")
    assert editor.leave() and autosaved.is_dir()


def test_a_failed_write_on_leaving_can_be_discarded(editor, answers, tmp_path, monkeypatch):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("mine")
    with monkeypatch.context() as patch:
        patch.setattr(module.os, "fsync", full)
        answers.append("Cancel")
        assert not editor.leave() and "No space left on device" in editor.state.text()
        answers.append("Discard")
        assert editor.leave()
    wait(2300)
    assert path.read_text() == "old" and editor.leave()


def test_undoing_load_the_other_is_not_saved_by_itself(editor, answers, autosaved):
    autosaved.write_text("theirs")
    answers.append("Load the other")
    assert editor.save()
    type_at_end(editor, "+")
    assert wait_until(lambda: autosaved.read_text() == "theirs+", 4000)
    while editor.text.toPlainText() != "mine":
        editor.text.undo()
    type_at_end(editor, "!")
    wait(2300)
    assert autosaved.read_text() == "theirs+"
    assert "Not saved" in editor.state.text()
    assert editor.save() and autosaved.read_text() == "mine!"
    type_at_end(editor, "?")
    assert wait_until(lambda: autosaved.read_text() == "mine!?", 4000)  # by itself again


@pytest.mark.parametrize("answer, left, on_disk, in_editor", [
    ("Save", True, "mine", "mine"),
    ("Discard", True, "theirs", "theirs"),
    ("Cancel", False, "theirs", "mine"),
])
def test_leaving_asks_about_what_undo_brought_back(editor, answers, autosaved, answer, left, on_disk, in_editor):
    autosaved.write_text("theirs")
    answers.append("Load the other")
    assert editor.save()
    editor.text.undo()
    assert "Done asks" in editor.state.text()
    closed = []
    editor.closed.connect(lambda: closed.append(1))
    answers.append(answer)
    QTest.mouseClick(editor.done_button, Qt.LeftButton)
    assert bool(closed) is left
    assert autosaved.read_text() == on_disk and editor.text.toPlainText() == in_editor
    if left:
        assert editor.leave()  # settled


def test_nothing_is_written_or_asked_while_a_question_is_open(editor, tmp_path, monkeypatch):
    path = tmp_path / "a.md"
    path.write_text("old")
    editor.open(path, None)
    editor.text.setPlainText("mine")
    seen = []

    def ask(question, choices):
        monkeypatch.undo()  # writing would work again
        wait(2300)
        seen.append((path.read_text(), editor.save(), editor.leave()))
        return "Cancel"
    editor.ask = ask
    monkeypatch.setattr(module.os, "fsync", full)
    assert not editor.leave()
    assert seen == [("old", False, False)]
    assert wait_until(lambda: path.read_text() == "mine", 4000)  # and it goes on afterwards


def test_done_and_escape_close_only_when_safe(editor, answers, tmp_path):
    closed = []
    editor.closed.connect(lambda: closed.append(1))
    editor.open(tmp_path / "a.md", None, draft="")
    editor.text.setPlainText("x")
    answers.append("Cancel")
    QTest.keyClick(editor.text, Qt.Key_Escape)
    assert closed == []
    answers.append("Save")
    QTest.mouseClick(editor.done_button, Qt.LeftButton)
    assert closed == [1] and (tmp_path / "a.md").read_text() == "x"
    QTest.keyClick(editor.text, Qt.Key_Escape)
    assert closed == [1, 1]


def test_saved_names_the_file(editor, tmp_path):
    paths = []
    editor.saved.connect(paths.append)
    editor.open(tmp_path / "a.md", None, draft="x")
    QTest.keyClick(editor.text, Qt.Key_S, Qt.ControlModifier)
    assert paths == [tmp_path / "a.md"]


def test_before_a_note_is_open(editor):
    assert editor.leave() and not editor.save()


# Transcript

def test_a_new_note_begins_below_its_title(editor, lesson_folder, tmp_path):
    lesson = lessons.find(lesson_folder, "abcdefghijk")
    editor.open(tmp_path / "a.md", lesson, draft=lessons.new_note(lesson, "2026-12-28"))
    QTest.keyClicks(editor.text, "mine")
    assert "# 파이썬 1강\n\nmine\n\n## References" in editor.text.toPlainText()


def test_a_time_is_sent_on_and_the_transcript_stays(editor, lesson_folder, tmp_path):
    links = []
    editor.link.connect(links.append)
    editor.open(tmp_path / "a.md", lessons.find(lesson_folder, "abcdefghijk"), draft="")
    before = editor.transcript.toPlainText()
    assert "오늘은 변수를 배웁니다." in before and "retrieved" not in before
    editor.transcript.setFocus()
    QTest.keyClick(editor.transcript, Qt.Key_Tab)
    QTest.keyClick(editor.transcript, Qt.Key_Return)
    assert links == [QUrl("https://www.youtube.com/watch?v=abcdefghijk&t=0s")]
    assert editor.transcript.toPlainText() == before


def test_topics_stand_out(editor, lesson_folder, tmp_path):
    editor.open(tmp_path / "a.md", lessons.find(lesson_folder, "abcdefghijk"), draft="")
    topic = editor.transcript.document().find("0:00:00").charFormat()
    assert topic.fontWeight() == QFont.Bold and topic.isAnchor()
    assert editor.transcript.document().find("안녕하세요").charFormat().fontWeight() == QFont.Normal


def test_a_missing_transcript_does_not_stop_writing(editor, lesson_folder, tmp_path):
    lesson = lessons.find(lesson_folder, "abcdefghijk")
    editor.open(tmp_path / "a.md", replace(lesson, path=tmp_path / "gone.md"), draft="x")
    assert "transcript" in editor.transcript.toPlainText() and editor.transcript.isVisibleTo(editor)
    assert editor.save()


def test_find_in_the_transcript(editor, lesson_folder, tmp_path):
    closed = []
    editor.closed.connect(lambda: closed.append(1))
    editor.open(tmp_path / "a.md", lessons.find(lesson_folder, "abcdefghijk"), draft="")
    assert not editor.find.isVisibleTo(editor)
    QTest.keyClick(editor.text, Qt.Key_F, Qt.ControlModifier)
    assert editor.find.isVisibleTo(editor)
    editor.find.setText("파이썬")
    first = editor.transcript.textCursor()
    assert first.selectedText() == "파이썬"
    QTest.keyClick(editor.find, Qt.Key_Return)
    second = editor.transcript.textCursor()
    assert second.selectedText() == "파이썬" and second.position() > first.position()
    QTest.keyClick(editor.find, Qt.Key_Return)
    assert editor.transcript.textCursor().position() == first.position()  # round to the top
    editor.find.setText("없는 말")
    assert not editor.transcript.textCursor().hasSelection()
    QTest.keyClick(editor.find, Qt.Key_Escape)
    assert not editor.find.isVisibleTo(editor) and closed == []
    QTest.keyClick(editor.text, Qt.Key_Escape)
    assert closed == [1]


def test_find_needs_a_transcript(editor, tmp_path):
    editor.open(tmp_path / "a.md", None, draft="")
    QTest.keyClick(editor.text, Qt.Key_F, Qt.ControlModifier)
    assert not editor.find.isVisibleTo(editor)


def test_a_seven_hour_transcript_opens_quickly(editor, lesson_folder, tmp_path):
    lesson = lessons.find(lesson_folder, "abcdefghijk")
    parts = [f"**{s // 3600}:{s // 60 % 60:02}:{s % 60:02}** " + "오늘은 파이썬의 변수를 배웁니다. " * 12
             for s in range(0, 7 * 3600, 20)]
    lesson.path.write_text(lesson.path.read_text() + "\n\n".join(parts))
    size = lesson.path.stat().st_size
    start = time.process_time()
    editor.open(tmp_path / "a.md", lesson, draft="")
    editor.grab()  # laid out and painted
    took = time.process_time() - start
    print(f"{size / 1000:.0f} KB opened in {took:.2f} s of processor time")
    assert size > 500_000 and took < 10  # about 0.2 here; not counting other programs' work
    assert len(re.findall("&amp;t=", editor.transcript.toHtml())) > 1200


# Window

def test_writing_column_is_narrow_and_f11_fills_the_screen(editor, tmp_path):
    editor.resize(1800, 700)
    editor.open(tmp_path / "a.md", None, draft="")
    wait(50)
    assert 700 < editor.text.width() <= 760
    margin = editor.text.mapTo(editor, editor.text.rect().topLeft()).x()
    assert abs(margin - (1800 - editor.text.width()) / 2) < 5
    QTest.keyClick(editor.text, Qt.Key_F11)
    assert editor.isFullScreen()
    QTest.keyClick(editor.text, Qt.Key_F11)
    assert not editor.isFullScreen()
    QTest.keyClick(editor.text, Qt.Key_F11)
    QTest.keyClick(editor.text, Qt.Key_Escape)
    assert not editor.isFullScreen()
