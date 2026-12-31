"""The Library's tree and managing notes/ in it."""
import os
import shutil
import unicodedata

import argo_notes
import pytest
from library import tree
from look import theme
from markup import symbols
from notebook import notes
from PySide6.QtCore import QEvent, QMimeData, QPointF, Qt
from PySide6.QtGui import QDragMoveEvent, QDropEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu
from tabs import common
from test_window import add_lesson, editing, labels, rows, tree_of


@pytest.fixture
def lib(window, vault_root):
    """The window with notes/a/b/deep.md and notes/n.md."""
    (vault_root / "notes/a/b").mkdir(parents=True)
    (vault_root / "notes/a/b/deep.md").write_text('---\ntitle: "Deep"\n---\n# Deep\r\nbody')
    (vault_root / "notes/n.md").write_text("a note")
    window.list_pages()
    window.list_notes()
    window.keep_mode("read")
    window.tabs.setCurrentWidget(window.notebook)
    window.show()
    return window


def row(window, label):
    return next(x for x in rows(window) if x.text(0) == label)


def click(window, label):
    tree = tree_of(window, row(window, label))
    tree.scrollToItem(row(window, label))
    QTest.mouseClick(tree.viewport(), Qt.LeftButton, pos=tree.visualItemRect(row(window, label)).center())


def name(window, monkeypatch, text):
    monkeypatch.setattr(window, "ask_name", lambda *_: text)


def files(root):
    return sorted(x.relative_to(root / "notes").as_posix() for x in (root / "notes").rglob("*"))


def drag(window, label):
    """Press on a row and move, so that Qt itself starts the drag."""
    tree = tree_of(window, row(window, label))
    tree.scrollToItem(row(window, label))
    place, view = tree.visualItemRect(row(window, label)).center(), tree.viewport()
    QTest.mousePress(view, Qt.LeftButton, pos=place)
    for step in (5, 15):  # then the desktop takes the mouse, also its release
        point = QPointF(place.x() + step, place.y())
        QApplication.sendEvent(view, QMouseEvent(QEvent.MouseMove, point, view.mapToGlobal(point), Qt.NoButton,
                                                 Qt.LeftButton, Qt.NoModifier))


def top_labels(window):
    return [x.text(0) for x in window.tree.items() if not x.parent()]


def drop_category(window, monkeypatch, label, target, below=False):
    """Drag a category to the upper or lower part of another."""
    tree, seen = window.tree, []

    def drop(self, _actions):
        rect = tree.visualItemRect(row(window, target))
        place = QPointF(rect.center().x(), rect.bottom() if below else rect.top())
        move = QDragMoveEvent(place, Qt.MoveAction, QMimeData(), Qt.LeftButton, Qt.NoModifier)
        tree.dragMoveEvent(move)
        seen.append((move.isAccepted(), any(x.isExpanded() for x in tree.items())))
        tree.grab()  # draws the line
        tree.dropEvent(QDropEvent(place, Qt.MoveAction, QMimeData(), Qt.LeftButton, Qt.NoModifier))
    monkeypatch.setattr("library.tree.QDrag.exec", drop)
    drag(window, label)
    assert seen == [(True, False)]  # taken, and all closed meanwhile


def test_folders_are_nested_and_open_with_a_click(lib):
    assert [x.text(0) for x in lib.notes_tree.items()] == ["My notes", "a", "b", "Deep", "n"]
    assert row(lib, "Deep").parent().parent() is row(lib, "a")
    assert row(lib, "My notes").isExpanded() and not row(lib, "a").isExpanded()
    click(lib, "a")
    assert row(lib, "a").isExpanded()
    click(lib, "a")
    click(lib, "Lessons")
    assert not row(lib, "a").isExpanded() and not row(lib, "Lessons").isExpanded()


def test_what_is_open_stays_so(lib, vault_root):
    click(lib, "a")
    click(lib, "Lessons")
    (vault_root / "notes/late.md").write_text("x")
    lib.update_list()
    assert "late" in labels(lib) and row(lib, "a").isExpanded() and not row(lib, "Lessons").isExpanded()
    lib.notes_query.setText("note")
    lib.notes_query.clear()
    assert row(lib, "a").isExpanded()
    other = argo_notes.Window()
    assert row(other, "a").isExpanded() and not row(other, "Lessons").isExpanded()
    other.close()


def test_a_selected_note_in_a_closed_folder_does_not_open_it(lib, vault_root):
    lib.notes_tree.show_row("page", "notes/a/b/deep.md")
    assert row(lib, "a").isExpanded() and row(lib, "b").isExpanded()
    click(lib, "a")
    lib.notes_tree.setCurrentItem(row(lib, "n"))
    lib.notes_tree.show_row("page", "notes/a/b/deep.md")
    row(lib, "a").setExpanded(False)
    (vault_root / "notes/late.md").write_text("x")
    lib.update_list()
    QTest.qWait(50)
    assert not row(lib, "a").isExpanded() and lib.notes_tree.currentItem() is row(lib, "Deep")


def test_the_lessons_symbol(lib):
    assert not row(lib, "Lessons").icon(0).isNull() and not theme.symbol("lessons").pixmap(16, 16).isNull()


def test_a_new_note_goes_where_the_selection_is(lib, vault_root, monkeypatch):
    name(lib, monkeypatch, 'My "new"/note')
    lib.notes_tree.show_row("folder", "notes/a")
    lib.new_note(lib.selected_file())
    assert editing(lib) and files(vault_root) == ["a", "a/b", "a/b/deep.md", "n.md"]
    lib.editor.save()
    lib.editor.done_button.click()
    QTest.qWait(50)
    assert (vault_root / "notes/a/My new note.md").read_text().startswith("---\ntitle: \"My 'new'/note\"\n")
    assert lib.notes_tree.currentItem().text(0) == "My 'new'/note" and row(lib, "a").isExpanded()


def test_a_new_folder(lib, vault_root, monkeypatch):
    name(lib, monkeypatch, "../c")
    lib.notes_tree.show_row("page", "notes/a/b/deep.md")
    lib.new_folder(lib.selected_file())
    assert (vault_root / "notes/a/b/c").is_dir() and lib.selected_file() == "notes/a/b/c"
    lib.new_folder("notes/a/b")
    assert "already there" in lib.notes_notice.text()
    name(lib, monkeypatch, "...")
    lib.new_folder("notes")
    assert "Not made" in lib.notes_notice.text() and len(files(vault_root)) == 5


def test_nothing_happens_without_a_name(lib, vault_root, monkeypatch):
    name(lib, monkeypatch, "")
    before = files(vault_root)
    lib.new_note("notes")
    lib.new_folder("notes")
    lib.rename("notes/n.md")
    assert files(vault_root) == before and not editing(lib)


def test_rename_a_note(lib, vault_root, monkeypatch):
    name(lib, monkeypatch, "깊은 곳")
    lib.edit(common.ROOT / "notes/a/b/deep.md")
    lib.rename("notes/a/b/deep.md")
    path = vault_root / "notes/a/b/깊은 곳.md"
    assert path.read_bytes() == '---\ntitle: "깊은 곳"\n---\n# Deep\r\nbody'.encode()
    assert lib.note == path and lib.selected_file() == "notes/a/b/깊은 곳.md" and "깊은 곳" in labels(lib)
    lib.rename("notes/n.md")
    assert (vault_root / "notes/깊은 곳.md").read_text() == "a note"  # no header is added


def test_rename_a_folder(lib, vault_root, monkeypatch):
    click(lib, "a")
    lib.edit(common.ROOT / "notes/a/b/deep.md")
    name(lib, monkeypatch, "z")
    lib.rename("notes/a")
    assert files(vault_root) == ["n.md", "z", "z/b", "z/b/deep.md"]
    assert lib.note == vault_root / "notes/z/b/deep.md" and row(lib, "z").isExpanded()


def test_nothing_is_replaced(lib, vault_root, monkeypatch):
    (vault_root / "notes/a/n.md").write_text("other")
    (vault_root / "notes/b").mkdir()
    for act in (lambda: lib.move_file("notes/n.md", "notes/a"), lambda: lib.move_file("notes/b", "notes/a")):
        act()
        assert "already there" in lib.notes_notice.text()
    name(lib, monkeypatch, "n")
    lib.rename("notes/a/b/deep.md")
    lib.move_file("notes/a/b/n.md", "notes/a")
    assert "already there" in lib.notes_notice.text()
    assert (vault_root / "notes/a/n.md").read_text() == "other" and (vault_root / "notes/n.md").exists()
    lib.move_file("notes/a", "notes/a/b")
    assert "itself" in lib.notes_notice.text() and (vault_root / "notes/a/b").is_dir()


def test_links_follow_a_note_or_folder(lib, vault_root, monkeypatch):
    (vault_root / "wiki/w.md").write_text("[[n]]")
    (vault_root / "wiki/v.md").write_text("[[notes/a/b/deep.md|x]]")
    name(lib, monkeypatch, "m")
    lib.rename("notes/n.md")
    assert (vault_root / "wiki/w.md").read_text() == "[[m]]" and "1 page" in lib.notes_notice.text() + lib.notice.text()
    lib.move_file("notes/a/b", "notes")
    assert (vault_root / "wiki/v.md").read_text() == "[[notes/b/deep.md|x]]"


def test_trash_is_asked_first(lib, answers, vault_root, monkeypatch):
    monkeypatch.setattr(lib, "choose", answers.ask)
    taken = []

    def take(path):
        taken.append(path)
        (vault_root / "notes/n.md").rename(vault_root / "gone")
        return True
    monkeypatch.setattr(notes.QFile, "moveToTrash", take)
    lib.edit(common.ROOT / "notes/n.md")
    answers.append("Cancel")
    lib.trash("notes/n.md")
    assert not taken
    answers.append("Move to trash")
    lib.trash("notes/n.md")
    assert taken == [str(vault_root / "notes/n.md")] and "n" not in labels(lib)
    assert lib.note is None and not lib.note_view.toPlainText() and not lib.write_button.isEnabled()


def test_the_systems_trash(lib, answers, vault_root, monkeypatch):
    monkeypatch.setattr(lib, "choose", answers.ask)
    monkeypatch.setattr(notes.QFile, "moveToTrash", lambda _: False)
    answers.append("Move to trash")
    lib.trash("notes/a")
    assert "Not moved to the trash" in lib.notes_notice.text() and (vault_root / "notes/a/b/deep.md").exists()


def test_only_my_notes_can_be_changed(lib, vault_root):
    (vault_root / "wiki/w.md").write_text("---\ntags: [field/ai]\n---\n")
    lib.list_notes()

    def enabled(file):
        menu = QMenu(lib)
        lib.fill_menu(menu, file)
        return [x.text() for x in menu.actions() if x.isEnabled() and x.text()]
    for file in ("notes", "wiki/w.md"):
        assert [x for x in enabled(file) if x != "Send to Library" and not x.endswith(")") and "in KRR" not in x] == ["New note…", "New folder…"]
    assert enabled("notes/n.md")[2:] == ["Send to Library", "Open in KRR", "Rename…", "Move to", "Move to trash…"]


def test_dragging(lib, vault_root, monkeypatch):
    click(lib, "a")
    drop_at = []

    def drop(self, _actions):
        """As the desktop would: over the lessons, over its own folder, and then on b."""
        for label, taken in (("My notes", False), ("n", False), ("b", True)):
            place = QPointF(lib.notes_tree.visualItemRect(row(lib, label)).center())
            assert bool(lib.notes_tree.goal_at(place.toPoint())) == taken
        monkeypatch.setattr(QDropEvent, "source", lambda _: lib.notes_tree)
        lib.notes_tree.dropEvent(QDropEvent(place, Qt.MoveAction, QMimeData(), Qt.LeftButton, Qt.NoModifier))
        drop_at.append(place)
    monkeypatch.setattr("library.tree.QDrag.exec", drop)
    drag(lib, "n")
    assert len(drop_at) == 1
    assert (vault_root / "notes/a/b/n.md").read_text() == "a note" and lib.selected_file() == "notes/a/b/n.md"


def test_hidden_files_and_linked_folders_are_left_out(lib, vault_root, tmp_path):
    (vault_root / "notes/.trash").mkdir()
    (vault_root / "notes/.trash/x.md").write_text("x")
    (vault_root / "notes/loop").symlink_to(vault_root / "notes")
    lib.list_notes()
    assert "x" not in labels(lib) and "loop" not in labels(lib)


def test_playlists_open_and_close(lib, lesson_folder):
    add_lesson(lesson_folder, "z.md", "zzzzzzzzzzz", "Alone")
    lib.list_pages()
    assert not row(lib, "Python").isExpanded()
    click(lib, "Python")
    click(lib, "파이썬 1강")
    assert "변수" in lib.viewer.toPlainText()


def test_categories_are_dragged_into_another_order(lib, vault_root, monkeypatch):
    click(lib, "a")
    lib.tree.show_row("lesson", "abcdefghijk")
    opened = [x.text(0) for x in rows(lib) if x.isExpanded()]
    drop_category(lib, monkeypatch, "Lessons", "AI")
    assert top_labels(lib) == ["Lessons", "AI", "Humanities", "Medicine", "Navigation"]
    drop_category(lib, monkeypatch, "AI", "Navigation", below=True)
    drop_category(lib, monkeypatch, "Medicine", "Humanities")
    drop_category(lib, monkeypatch, "Humanities", "Humanities")
    order = ["Lessons", "Medicine", "Humanities", "Navigation", "AI"]
    assert top_labels(lib) == order
    assert sorted(x.text(0) for x in rows(lib) if x.isExpanded()) == sorted(opened)
    assert lib.tree.currentItem() is row(lib, "파이썬 1강")
    other = argo_notes.Window()
    assert top_labels(other) == order
    other.close()


def test_a_category_that_is_not_shown_keeps_its_place(lib, monkeypatch, tmp_path):
    shown = os.environ["ARGO_LESSONS"]
    lib.rearrange("section:lessons", "section:ai")
    monkeypatch.setenv("ARGO_LESSONS", str(tmp_path / "none"))
    lib.rearrange("section:navigation", "section:ai")
    assert top_labels(lib)[:2] == ["Navigation", "AI"]
    monkeypatch.setenv("ARGO_LESSONS", shown)
    lib.list_pages()
    assert top_labels(lib)[:3] == ["Lessons", "Navigation", "AI"]


def test_a_cancelled_drag_changes_nothing(lib, monkeypatch):
    before = labels(lib), [x.isExpanded() for x in rows(lib)]
    monkeypatch.setattr("library.tree.QDrag.exec", lambda *_: None)
    drag(lib, "Lessons")
    assert (labels(lib), [x.isExpanded() for x in rows(lib)]) == before


def test_sorting_both_ways(lib, vault_root):
    for title in ("B", "10. x", "2. x", "가"):
        (vault_root / f"notes/{title}.md").write_text("x")
    (vault_root / "notes/Z").mkdir()
    lib.list_notes()
    lib.notes_tree.show_row("page", "notes/n.md")

    def mine():
        return [x.text(0) for x in rows(lib) if x.parent() is row(lib, "My notes")]
    categories = top_labels(lib)
    assert mine() == ["a", "Z", "2. x", "10. x", "B", "n", "가"]
    text = lib.sort_button.toolTip()
    lib.sort_button.click()
    assert mine() == ["Z", "a", "가", "n", "B", "10. x", "2. x"] and lib.sort_button.toolTip() != text
    assert top_labels(lib) == categories and lib.notes_tree.currentItem() is row(lib, "n")
    assert row(lib, "Deep").parent() is row(lib, "b")
    other = argo_notes.Window()
    assert other.sort_button.isChecked() and labels(other) == labels(lib)
    other.close()
    lib.sort_button.click()
    assert mine()[0] == "a"


def test_search_results_stay_by_relevance(lib, vault_root):
    (vault_root / "notes/a.md").write_text("word")
    (vault_root / "notes/z.md").write_text("word word word")
    lib.notes_query.setText("word")
    assert [x.text(0) for x in lib.notes_tree.items()] == ["z", "a"]
    lib.sort_button.click()
    assert [x.text(0) for x in lib.notes_tree.items()] == ["z", "a"]


def drop_on(window, monkeypatch, label, target):
    """Drag a row onto another; False if that does not take it."""
    taken, tree = [], row(window, label).treeWidget()
    assert row(window, target).treeWidget() is tree

    def drop(self, _actions):
        place = QPointF(tree.visualItemRect(row(window, target)).center())
        taken.append(bool(tree.goal_at(place.toPoint())))
        if taken[0]:
            tree.dropEvent(QDropEvent(place, Qt.MoveAction, QMimeData(), Qt.LeftButton, Qt.NoModifier))
    monkeypatch.setattr(QDropEvent, "source", lambda _: tree)
    monkeypatch.setattr("library.tree.QDrag.exec", drop)
    drag(window, label)
    return taken == [True]


def test_lessons_and_playlists_are_arranged_without_touching_them(lib, vault_root, lesson_folder, monkeypatch):
    add_lesson(lesson_folder, "z.md", "zzzzzzzzzzz", "Alone")
    add_lesson(lesson_folder, "m.md", "mmmmmmmmmmm", "Matrix", "Maths")
    before = {x: x.read_bytes() for x in lesson_folder.rglob("*.md")}
    lib.list_pages()
    assert drop_on(lib, monkeypatch, "Alone", "Python")
    assert row(lib, "Alone").parent() is row(lib, "Python") and row(lib, "Python").isExpanded()
    assert drop_on(lib, monkeypatch, "Python", "Maths")
    assert row(lib, "Python").parent() is row(lib, "Maths") and row(lib, "Alone").parent() is row(lib, "Python")
    assert not drop_on(lib, monkeypatch, "Maths", "Python")  # into itself
    assert not drop_on(lib, monkeypatch, "Alone", "AI")
    other = argo_notes.Window()
    assert labels(other) == labels(lib)
    other.close()
    assert drop_on(lib, monkeypatch, "Python", "Lessons") and drop_on(lib, monkeypatch, "Matrix", "Lessons")
    assert row(lib, "Python").parent() is row(lib, "Matrix").parent() is row(lib, "Lessons")
    assert row(lib, "Maths").childCount() == 0
    assert {x: x.read_bytes() for x in lesson_folder.rglob("*.md")} == before


def test_no_lesson_is_lost_whatever_is_remembered(lib, lesson_folder):
    add_lesson(lesson_folder, "m.md", "mmmmmmmmmmm", "Matrix", "Maths")
    for places in ('{"playlist:Python": "Maths", "playlist:Maths": "Python"}', '{"playlist:Python": "Python"}',
                   '{"lesson:mmmmmmmmmmm": "gone", "playlist:Python": "gone"}', "[1]", "{", '{"playlist:Maths": 1}'):
        lib.settings.setValue("places", places)
        lib.list_pages()
        assert {"Python", "파이썬 1강", "Maths", "Matrix"} <= set(labels(lib)), places


def test_a_wiki_page_goes_to_another_category(lib, vault_root, monkeypatch):
    path = vault_root / "wiki/w.md"
    path.write_bytes(b"---\ntitle: W\ntags: [field/ai, topic/ml, field/medicine]\n---\nfield/ai\r\n")
    lib.list_pages()
    lib.tree.expandAll()
    assert drop_on(lib, monkeypatch, "W", "Navigation")
    assert path.read_bytes() == b"---\ntitle: W\ntags: [field/navigation, topic/ml, field/medicine]\n---\nfield/ai\r\n"
    assert {x.parent().text(0) for x in rows(lib) if x.text(0) == "W"} == {"Navigation", "Medicine"}
    assert lib.tree.currentItem().parent().text(0) == "Navigation"
    assert not drop_on(lib, monkeypatch, "W", "Lessons")
    assert drop_on(lib, monkeypatch, "W", "Navigation")  # the one in Medicine: they become one
    assert b"tags: [field/navigation, topic/ml]" in path.read_bytes() and labels(lib).count("W") == 1


def test_a_page_whose_tags_cannot_be_read_stays(lib, vault_root):
    path = vault_root / "wiki/w.md"
    path.write_text("---\ntags: field/ai\n---\n")
    lib.change_field("wiki/w.md", "ai", "medicine")
    assert "Not moved" in lib.notes_notice.text() and path.read_text() == "---\ntags: field/ai\n---\n"


def test_clicking_a_lesson_is_not_remembered_as_opening(lib):
    click(lib, "Python")
    click(lib, "파이썬 1강")
    assert lib.tree.changed == {"playlist:Python"}


def pictures(window):
    return {x.text(0): x.data(0, tree.SYMBOL) for x in rows(window) if x.data(0, tree.SYMBOL)}


@pytest.mark.parametrize(("name", "picture"), [
    ("01. Python", "code"), ("02. AI(Computer Vision)", "eye"), ("AI", "ai"), ("딥러닝 기초", "network"),
    ("Law", "scales"), ("한국 역사", "scroll"), ("Lawn", "folder"), ("심장", "heart"), ("Aid", "folder"),
    ("COLREGs", "lighthouse"), ("Voyage planning", "compass"), ("Friendship", "folder"), ("방법", "folder"),
    ("요약", "folder"), ("Medicine", "medicine"), ("Misc", "folder"), ("편지", "letter"), ("My diary", "quill"), ("Exams 2027", "diploma"), ("고래", "whale"),
    ("Sea charts", "waves"), ("Old papers", "archive"), (unicodedata.normalize("NFD", "심장"), "heart")])
def test_the_name_of_a_folder_brings_a_symbol(name, picture):
    assert symbols.usual("folder", f"notes/{name}", name) == picture


def test_every_symbol_has_a_picture():
    for name, (kind, _, _) in symbols.SYMBOLS.items():
        assert (common.ROOT / f"assets/pixel/{name}.svg").is_file() and kind in symbols.THEMES
    assert all(symbols.FACES.get(x, x) in symbols.SYMBOLS for x in symbols.THEMES)
    assert symbols.usual("folder", "notes/a/b", "b", "whale") == "folder"  # only a field colors what is inside


def test_a_subfolder_takes_the_color_of_its_theme(lib, vault_root):
    (vault_root / "notes/Medicine/Week 1/Law").mkdir(parents=True)
    (vault_root / "notes/Medicine/Week 1/x/y").mkdir(parents=True)
    lib.list_notes()
    found = pictures(lib)
    assert found["Medicine"] == "medicine" and found["Week 1"] == found["x"] == found["y"] == "folder-medicine"
    assert found["Law"] == "scales" and found["a"] == found["My notes"] == "folder" and found["Lessons"] == "lessons"


def symbol_menu(window, label):
    """Label -> action, of the Symbol menu for this row."""
    menu = QMenu(window)
    window.fill_menu(menu, "notes", ":".join(tree.key(row(window, label))))
    part = next(x.menu() for x in menu.actions() if x.text() == "Symbol")
    found = {x.text(): x for x in part.actions() if not x.menu()}
    for sub in (x for x in part.actions() if x.menu()):
        found |= {f"{sub.text()}/{x.text()}": x for x in sub.menu().actions()}
    found["keep"] = menu
    return found


def test_the_user_chooses_a_symbol(lib, vault_root, monkeypatch):
    lib.notes_tree.show_row("page", "notes/a/b/deep.md")
    for label in ("a", "Python", "AI", "My notes"):
        menu = symbol_menu(lib, label)
        assert menu["Automatic (by name)"].isChecked()
        menu["Medicine/Heart"].trigger()
        assert pictures(lib)[label] == "heart"
    assert symbol_menu(lib, "a")["Medicine/Heart"].isChecked()
    assert pictures(lib)["b"] == "folder-medicine"  # it follows the one around it
    assert lib.notes_tree.currentItem() is row(lib, "Deep") and row(lib, "a").isExpanded()
    other = argo_notes.Window()
    assert pictures(other) == pictures(lib)
    other.close()
    symbol_menu(lib, "Python")["Automatic (by name)"].trigger()
    assert pictures(lib)["Python"] == "code"


def test_a_symbol_follows_its_folder_until_that_is_gone(lib, answers, vault_root, monkeypatch):
    lib.set_symbol("folder:notes/a/b", "star")
    name(lib, monkeypatch, "z")
    lib.rename("notes/a")
    lib.move_file("notes/z/b", "notes")
    assert pictures(lib)["b"] == "star" and lib.remembered("symbols") == {"folder:notes/b": "star"}
    monkeypatch.setattr(lib, "choose", answers.ask)
    monkeypatch.setattr(notes.QFile, "moveToTrash", lambda x: shutil.rmtree(x) or True)
    answers.append("Move to trash")
    lib.trash("notes/b")
    assert lib.remembered("symbols") == {}


def test_a_symbol_that_is_not_known_is_ignored(lib):
    for kept in ("{", "[]", '{"folder:notes/a": "../../x"}', '{"folder:notes/a": 5}'):
        lib.settings.setValue("symbols", kept)
        lib.notes_tree.redraw()
        assert pictures(lib)["a"] == "folder"


def test_only_what_holds_others_has_a_symbol(lib):
    menu = QMenu(lib)
    lib.notes_tree.show_row("page", "notes/n.md")
    lib.fill_menu(menu, lib.selected_file(), lib.selected_folder())
    assert "Symbol" not in [x.text() for x in menu.actions()]
    lib.notes_tree.show_row("folder", "notes/a")
    lib.fill_menu(menu, lib.selected_file(), lib.selected_folder())
    assert "Symbol" in [x.text() for x in menu.actions()]
