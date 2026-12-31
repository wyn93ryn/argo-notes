"""What is linked stays linked, lessons are read in KRR and reviewed by folder, and files are copied to the Library."""
import json
import os
import re
import shutil
from datetime import date

import ingest
import lint
import pytest
from conftest import wait_until
from krr import analysis
from library import adding, digest, lessons
from library.tree import VALUE
from notebook import notes
from PySide6.QtCore import QEvent, QMimeData, QPointF, Qt, QUrl
from PySide6.QtGui import QDesktopServices, QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import QFileDialog, QLabel, QMenu

import review

HEAD = '---\ntitle: "{0}"\ntype: transcript\nurl: "https://www.youtube.com/watch?v={1}"\nplaylist: "{2}"\n---\n\n# {0}\n\n## 0:00:00\n\n'
TOPICS = {"반복문": "와일문", "함수": "매개변수", "클래스": "상속", "파일": "인코딩", "예외": "익셉트"}


@pytest.fixture
def course(lesson_folder):
    """Five lessons in a folder and one in another. Each says its own word, and all say the same small words more often."""
    (lesson_folder / "Python/파이썬 1강.md").unlink()
    ids = []
    for number, (title, word) in enumerate([*TOPICS.items(), ("영상", "픽셀")]):
        said = "\n\n".join(f"**0:0{x // 60}:{x % 60:02}** \\>> 자, 이렇게 이제 내용 그다음에 {word} 설명이 {x}번 나옵니다. 어, 이렇게 이제 내용 보시죠."
                           for x in range(12))
        ids.append(f"{number}" * 11)
        folder = "Vision" if title == "영상" else "Python"
        (lesson_folder / folder).mkdir(exist_ok=True)
        (lesson_folder / f"{folder}/{title}.md").write_text(HEAD.format(title, ids[-1], folder) + said)
    return ids


def entries(menu):
    found = {}
    for action in menu.actions():
        found |= entries(action.menu()) if action.menu() else {action.text(): action}
    return found


def lesson_menu(window, row):
    menu = QMenu(window)
    kind = row.partition(":")[0]
    window.library_menu(menu, row if kind == "lesson" else "notes", None if kind == "lesson" else row)
    return entries(menu)


def heard(window):
    assert wait_until(lambda: not window.listening, 10_000)


# Links
def test_links_are_changed_as_they_were_written(vault_root):
    put = {"notes/old.md": b"x", "notes/a.md": "[[old]] [[notes/old|Old]] [[notes/old.md#Part|p]] [[older]] 한글\r\n".encode(),
           "wiki/w.md": b"[[ old ]] ![[assets/pixel/ai.svg]]", "decisions/d.md": b"[[notes/old]]", "notes/bad.md": b"[[old]] \xff"}
    for file, data in put.items():
        (vault_root / file).write_bytes(data)
    alone = len(notes.named(vault_root, "old")) == 1
    new = notes.rename(vault_root, "notes/old.md", "new")
    changed, failed = notes.relink(vault_root, "notes/old.md", new, alone)
    assert changed == ["notes/a.md", "wiki/w.md", "decisions/d.md"] and failed == ["notes/bad.md"]
    assert (vault_root / "notes/a.md").read_bytes() == "[[new]] [[notes/new|Old]] [[notes/new.md#Part|p]] [[older]] 한글\r\n".encode()
    assert (vault_root / "wiki/w.md").read_bytes() == b"[[ new ]] ![[assets/pixel/ai.svg]]"


def test_a_name_that_another_page_has_is_left(vault_root):
    for file in ("notes/x.md", "notes/b/x.md", "notes/taken.md"):
        (vault_root / file).parent.mkdir(exist_ok=True)
        (vault_root / file).write_text("x")
    (vault_root / "wiki/w.md").write_text("[[x]] [[notes/b/x]]")
    assert len(notes.named(vault_root, "x")) == 2
    notes.move(vault_root, "notes/b/x.md", "notes/b")
    os.rename(vault_root / "notes/b/x.md", vault_root / "notes/b/y.md")
    notes.relink(vault_root, "notes/b/x.md", "notes/b/y.md", alone=False)
    assert (vault_root / "wiki/w.md").read_text() == "[[x]] [[notes/b/y]]"
    os.rename(vault_root / "notes/b/y.md", vault_root / "notes/b/taken.md")
    (vault_root / "wiki/w.md").write_text("[[y]]")
    notes.relink(vault_root, "notes/b/y.md", "notes/b/taken.md", alone=True)
    assert (vault_root / "wiki/w.md").read_text() == "[[notes/b/taken]]"  # the name alone would now mean two


def test_an_open_note_with_a_link_is_saved_first(window, vault_root):
    (vault_root / "notes/goal.md").write_text("goal")
    (vault_root / "notes/open.md").write_text("[[goal]] ")
    window.edit(vault_root / "notes/open.md")
    window.editor.text.moveCursor(window.editor.text.textCursor().MoveOperation.End)
    window.editor.text.insertPlainText("typed")
    window.move_file("notes/goal.md", "notes")
    window.change(lambda: notes.rename(vault_root, "notes/goal.md", "end"), "no", "notes/goal.md")
    assert (vault_root / "notes/open.md").read_text() == "[[end]] typed"
    assert "[[end]] typed" in window.editor.text.toPlainText() and "1 page" in window.notes_notice.text()


def test_a_card_stays_known_when_its_link_changes(window, vault_root):
    (vault_root / "notes/n.md").write_text("n")
    (vault_root / "wiki/w.md").write_text("---\ntitle: W\ntags: [field/ai]\nmemorize: true\n---\nx\n")
    (vault_root / "cards/w.md").write_text("## one\nQ: q\nA: a\nSource: [[notes/n]]\n")
    now = review.clock()
    review.sync(vault_root, now)
    review.rate(vault_root, "w/one", "good", now)
    window.change(lambda: notes.rename(vault_root, "notes/n.md", "m"), "no", "notes/n.md")
    review.sync(vault_root, now)
    assert "[[notes/m]]" in (vault_root / "cards/w.md").read_text() and len(review.history(vault_root, "w/one")) == 1


def test_links_lead_to_notes_sources_and_pages(window, vault_root, monkeypatch):
    (vault_root / "notes/sub").mkdir()
    (vault_root / "notes/sub/My note (1).md").write_text("# mine")
    (vault_root / "notes/from.md").write_text("[[My note (1)]] and [[notes/sub/My note (1)|there]]")
    (vault_root / "raw/s.pdf").write_bytes(b"x")
    (vault_root / "wiki/w.md").write_text("# w")
    window.edit(vault_root / "notes/from.md")
    window.set_mode("read")
    assert window.note_view.document().toHtml().count('href="page:') == 2
    for link in re.findall(r'href="(page:[^"]*)"', window.note_view.document().toHtml()):
        window.read_note(vault_root / "notes/from.md")
        window.note_view.anchorClicked.emit(QUrl(link))
        assert window.note.name == "My note (1).md" and window.tabs.currentWidget() is window.notebook
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.fileName()))
    monkeypatch.setattr(shutil, "which", lambda name: None)
    window.follow(QUrl("page:raw/s.pdf"))
    window.follow(QUrl("page:w"))
    assert opened == ["s.pdf"] and window.page == vault_root / "wiki/w.md"
    window.follow(QUrl("page:../../etc/passwd"))
    assert "There is no page" in window.notice.text() + window.notes_notice.text() and window.page == vault_root / "wiki/w.md"


def test_a_removed_note_names_its_links(window, vault_root, monkeypatch):
    (vault_root / "notes/n.md").write_text("n")
    (vault_root / "wiki/w.md").write_text("[[notes/n]]")
    window.change(lambda: (vault_root / "notes/n.md").unlink(), "no", "notes/n.md")
    assert "wiki/w.md" in window.notice.text()


def test_krr_follows_its_text(window, vault_root):
    (vault_root / "notes/n.md").write_text("Pilots check the depth. The depth changes with the tide.")
    window.krr_file("notes/n.md")
    window.change(lambda: notes.rename(vault_root, "notes/n.md", "m"), "no", "notes/n.md")
    assert window.krr.source == "notes/m.md"
    (vault_root / "notes/m.md").write_text("Nurses measure the pressure. The pressure falls at night.")
    window.tabs.setCurrentWidget(window.krr)
    window.update_list()
    assert "Nurses" in window.krr.made.sentences[0].text
    window.krr.made.by = "Claude"
    (vault_root / "notes/m.md").write_text("Other words stand here now.")
    window.update_list()
    assert "Nurses" in window.krr.made.sentences[0].text and "changed after Claude" in window.krr.state.text()


def test_checks_and_counts_follow_the_files(window, vault_root):
    assert "<b>0</b> errors" in window.summary.text()
    (vault_root / "wiki/w.md").write_text("---\ntitle: W\ntags: [field/ai]\nlast_checked: 2099-01-01\n---\nA claim without any source.\n")
    window.tabs.setCurrentWidget(window.library)
    window.update_list()
    assert wait_until(lambda: "<b>1</b> errors" in window.summary.text(), 5000) and "uncited" in window.report.toPlainText()
    assert not window.checking
    window.update_list()
    assert not window.checking  # nothing changed


# Lessons
def test_what_a_lesson_is_about(course, lesson_folder):
    every = lessons.lessons(lesson_folder)
    found = digest.digests(every, every)
    words = {x.lesson.title: [label for _, label in x.words] for x in found}
    assert all(words[title][0] == word for title, word in (TOPICS | {"영상": "픽셀"}).items())
    assert not any("이렇게" in x or "내용" in x for x in words.values())
    assert all(TOPICS.get(x.lesson.title, "픽셀") in x.points[0][1] and not x.points[0][1].startswith("자,") for x in found)
    assert digest.digests(every, every, go_on=lambda: False) is None


def test_the_lessons_of_a_folder(window, course):
    assert window.lessons_in("playlist:Python") and set(window.lessons_in("playlist:Python")) == set(course[:5])
    assert set(window.lessons_in("section:lessons")) == set(course) and window.lessons_in("playlist:gone") == []
    window.place("playlist:Vision", "playlist:Python")
    assert set(window.lessons_in("playlist:Python")) == set(course)


def test_a_folder_in_krr(window, course, lesson_folder, vault_root):
    before = {x: x.read_bytes() for x in lesson_folder.rglob("*.md")}
    menu = lesson_menu(window, "playlist:Python")
    menu["Open this folder in KRR (5 lessons)"].trigger()
    heard(window)
    made = window.krr.made
    assert made.title == "Python: 5 lessons" and set(TOPICS.values()) <= {x[1] for x in made.words}
    assert not window.krr.closer.isEnabled() and window.krr.keep.isEnabled()
    window.show_buttons()
    window.krr.show_all()
    assert not window.krr.closer.isEnabled()  # transcripts are never sent
    window.krr.keep.click()
    assert list((vault_root / "notes/KRR").glob("*.md"))
    lesson_menu(window, f"lesson:{course[0]}")["Open in KRR"].trigger()
    heard(window)
    assert window.krr.made.title == "반복문"
    assert f"[반복문](https://www.youtube.com/watch?v={course[0]})" in analysis.as_note(window.krr.made, 10, "d", window.krr.source)
    assert before == {x: x.read_bytes() for x in lesson_folder.rglob("*.md")}


def test_a_folder_is_reviewed(window, course, vault_root):
    lesson_menu(window, "playlist:Python")["Review this folder (5 lessons)"].trigger()
    heard(window)
    assert window.deck.currentData() == "lessons" and "<b>5</b>" in window.left.text() and "<b>5</b> cards due" in window.summary.text()
    card = window.current_card
    assert card["field"] == "lessons" and card["topic"] == "Python" and "Say its main points" in card["question"]
    window.show_answer()
    assert any(x in window.card._parts()[1][0] for x in TOPICS.values()) and "NOT VERIFIED" in window.card._parts()[2][0]
    window.open_card_source()
    assert f"lesson:{window.lesson.id}" == card["id"] and window.tabs.currentWidget() is window.library
    window.rate("good")
    assert "<b>4</b>" in window.left.text() and "<b>4</b> cards due" in window.summary.text()
    menu = lesson_menu(window, "section:lessons")
    menu["Review 1 more lesson of this folder"].trigger()
    heard(window)
    assert len(review.cards(vault_root)) == 6
    lesson_menu(window, "section:lessons")["Take out of Review"].trigger()
    assert not review.cards(vault_root) and "<b>0</b>" in window.left.text()
    lesson_menu(window, card["id"])["Review this lesson"].trigger()
    heard(window)
    assert len(review.history(vault_root, card["id"])) == 1  # still known
    assert json.loads((vault_root / "review/lessons.json").read_text())[card["id"][7:]]["topic"] == "Python"


def test_lessons_in_the_menus_of_the_tabs(window, course, vault_root):
    window.tabs.setCurrentWidget(window.review_page)
    menu = QMenu(window)
    window.fill_pages(menu)
    entries(menu)["함수"].trigger()
    heard(window)
    assert list(review.cards(vault_root)) == [f"lesson:{course[1]}"] and window.tabs.currentWidget() is window.review_page
    window.fill_pages(menu)
    assert entries(menu)["함수"].isChecked() and not entries(menu)["The whole folder (5 lessons)"].isChecked()
    window.fill_texts(menu)
    assert "The whole folder (5 lessons)" in entries(menu)


def test_argo_closes_while_lessons_are_read(window, course):
    window.krr_lessons(course)
    window.close()
    assert not window.listening


# Files
@pytest.fixture
def folder(tmp_path):
    where = tmp_path / "Downloads"
    (where / "figures").mkdir(parents=True)
    for name, text in {"Tides.md": "# Tides\n\nThe moon pulls. See [data](figures/heights.txt) and [no](../secret.md).", "Tides supplement.txt": "More.",
                       "Tides (2).md": "Second.", "Tidesman.txt": "Another word.", "Other.txt": "x y", "figures/heights.txt": "one two",
                       "Tides.png": "", ".Tides.md": "hidden"}.items():
        (where / name).write_text(text)
    (tmp_path / "secret.md").write_text("s")
    return where


def test_which_files_are_related(folder):
    assert [x.name for x in adding.related([folder / "Tides.md"])] == ["Tides (2).md", "Tides supplement.txt", "heights.txt"]
    assert adding.related([folder / "Other.txt"]) == [] == adding.related(["https://example.org/a"])


def added(window):
    assert wait_until(lambda: not window.queue and window.notice.text() and "Adding" not in window.notice.text(), 10_000)


def test_files_are_copied_with_those_related(window, vault_root, folder, monkeypatch):
    before = {x: x.read_bytes() for x in folder.rglob("*") if x.is_file()}
    monkeypatch.setattr(QFileDialog, "getOpenFileNames", lambda *_: ([str(folder / "Tides.md")], ""))

    def confirm(dialog):
        assert dialog.add.text() == "Add 4 files" and "3 beside it seem to belong" in dialog.findChildren(QLabel)[0].text()
        dialog.list.topLevelItem(1).setCheckState(0, Qt.Unchecked)
        dialog.list.topLevelItem(0).setText(0, "All about tides")
        return True
    monkeypatch.setattr(window, "confirm", confirm)
    window.choose_files("navigation")
    added(window)
    assert "3 files now in the Library, under Navigation" in window.notice.text()
    assert (vault_root / "raw/all-about-tides.md").read_bytes() == before[folder / "Tides.md"]
    assert before == {x: x.read_bytes() for x in folder.rglob("*") if x.is_file()}
    shown = [x.text(0) for x in window.tree.items() if str(x.data(0, VALUE)).startswith("wiki/sources/")]
    assert sorted(shown) == ["All about tides", "Tides supplement", "heights"] and window.tree.currentItem().text(0) == "All about tides"
    record = (vault_root / "wiki/sources/all-about-tides.md").read_text()
    assert "tags: [field/navigation]" in record and "[[tides-supplement|Tides supplement]]" in record
    assert not [x for x in lint.check(vault_root, date.today())["errors"] if "sources" in x["file"]]
    window.follow(QUrl("page:tides-supplement"))
    assert window.page.name == "tides-supplement.md"
    window.krr_file("wiki/sources/all-about-tides.md")
    assert "moon pulls" in window.krr.text
    window.change_field("wiki/sources/heights.md", "navigation", "ai")
    assert "field/ai" in (vault_root / "wiki/sources/heights.md").read_text()
    window.query.setText("about tides")
    assert [x.text(0) for x in window.tree.items()] == ["All about tides"]


def test_what_cannot_be_added_is_named_and_the_others_are(window, vault_root, folder):
    (folder / "patient.txt").write_text("MRN: 1234567")
    ingest.ingest(str(folder / "Other.txt"), "other", "Other", root=vault_root)
    (folder / "same").mkdir()
    (folder / "same/Other.txt").write_text("different text here")
    files = [folder / "patient.txt", folder / "Other.txt", folder / "same/Other.txt", folder / "gone.txt"]
    window.add_files([(str(x), x.stem) for x in files], "ai")
    added(window)
    assert "2 files now" in window.notice.text() and "patient data" in window.notice.text() and "gone.txt" in window.notice.text()
    assert len(list((vault_root / "raw").iterdir())) == 2  # the one there got its field; the other has another name
    window.add_files([(str(folder / "Other.txt"), "Other")], "medicine")
    added(window)
    assert "is in the Library already" in window.notice.text() and "field/ai" in (vault_root / "wiki/sources/other.md").read_text()


def drop(window, data, place):
    options = Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier
    enter = QDragEnterEvent(place, *options)
    enter.ignore()
    window.dragEnterEvent(enter)
    if enter.isAccepted():
        window.dropEvent(QDropEvent(QPointF(place), *options, QEvent.Drop))
    return enter.isAccepted()


def test_files_and_links_are_dropped(window, folder, monkeypatch, qapp):
    window.show()
    offered = []
    monkeypatch.setattr(window, "offer_files", lambda sources, field: offered.append((sources, field)))
    [row] = [x for x in window.tree.items() if x.data(0, VALUE) == "medicine"]
    place = window.tree.viewport().mapTo(window, window.tree.visualItemRect(row).center())
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(str(folder / x)) for x in ("Tides.md", "Tides.png", "figures")])
    assert drop(window, data, place)
    data = QMimeData()
    data.setText("https://example.org/a page".replace(" ", "%20"))
    assert drop(window, data, window.viewer.mapTo(window, window.viewer.rect().center()))
    data = QMimeData()
    data.setText("only words")
    assert not drop(window, data, place)
    wait_until(lambda: len(offered) == 2)
    assert offered == [([(folder / "Tides.md").as_posix()], "medicine"), (["https://example.org/a%20page"], "")]


def test_a_web_page_is_added_with_its_title(window, vault_root, monkeypatch):
    page = b"<html><title>Tides &amp; moons</title><h1>Tides</h1><p>The moon pulls the sea.</p></html>"
    monkeypatch.setattr(ingest, "fetch", lambda source: (page, ".html"))
    monkeypatch.setattr(window, "confirm", lambda dialog: True)
    window.offer_files(["https://example.org/tides"], "navigation")
    added(window)
    record = (vault_root / "wiki/sources/tides-moons.md").read_text()
    assert 'title: "Tides & moons"' in record and 'url: "https://example.org/tides"' in record
    window.open_page("wiki/sources/tides-moons.md")
    assert not window.memorize.isEnabled()
