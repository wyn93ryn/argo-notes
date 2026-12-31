"""The Notebook tab: read, write and send the user's own notes."""
from datetime import date
from pathlib import Path

import search
import vault
from library import lessons
from library.tree import KIND, VALUE, in_order
from look import film, theme
from look.pixels import PixelButton
from markup.markdown_view import render
from notebook import notes
from notebook.editor import Editor, reason
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from tabs import common
from tabs.common import button, column, open_web, same_file


class NotebookTab:
    def notebook_tab(self):
        self.film = film.Film(self.remembered("cellophane").get("kinds", ()), self.remembered("cellophane").get("whole") is True)  # it is off at the start
        self.film.changed.connect(lambda: self.remember("cellophane", {"kinds": sorted(self.film.kinds)} | ({"whole": True} if self.film.whole else {})))
        self.mode = self.settings.value("mode", "live", str)  # "read", or a style to write in: "live" or "code"
        self.style_used = self.settings.value("style", "live", str)  # the last one to write in
        self.note, self.note_sources = None, {}  # the note shown, also a draft; and its citations
        self.new, self.fresh = False, None  # whether the editor has a draft; and a note that has just become a file
        self.spot = None  # of the cursor, from the end, while the note's file is changed
        self.notes_query = QLineEdit(placeholderText="Search your notes", clearButtonEnabled=True)
        self.notes_query.textChanged.connect(lambda: self.list_notes())
        self.notes_tree = self.new_tree("notebook", self.fill_menu)
        self.notes_tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.notes_tree.currentItemChanged.connect(lambda item, _: self.choose_note(item))
        self.notes_tree.itemClicked.connect(lambda item, _: self.choose_note(item))  # also one chosen before
        self.notes_tree.itemSelectionChanged.connect(self.show_buttons)
        self.notes_tree.dropped.connect(lambda dragged, _, goal: self.move_file(
            dragged.partition(":")[2], goal.partition(":")[2]))
        for keys, action in ((Qt.Key_F2, self.rename), (QKeySequence.Delete, self.trash)):
            QShortcut(QKeySequence(keys), self.notes_tree, context=Qt.WidgetShortcut).activated.connect(
                lambda action=action: self.own_selected() and action(self.own_selected()))
        self.notes_sort = self.new_sort_button()
        self.send_button = PixelButton("Send to Library", "a")
        menu = QMenu(self.send_button)
        menu.aboutToShow.connect(lambda: self.fill_send(menu, self.to_send()))
        self.send_button.setMenu(menu)
        self.notes_side = column(
            self.notes_query, self.notes_tree,
            [button("New note", lambda: self.new_note(self.selected_file())),
             button("New folder", lambda: self.new_folder(self.selected_file()))],
            [self.notes_sort, self.new_manage(self.notes_tree, self.fill_menu)], self.send_button)

        self.modes = {}
        for name, tip in (("read", "The finished page"), ("live", "Write in a text that looks finished"),
                          ("code", "Write in the Markdown text itself")):
            widget = self.modes[name] = button(name.title(), lambda name=name: self.set_mode(name))
            widget.setCheckable(True)
            widget.setToolTip(tip)
        self.summarize_note = button("Summarize in bullets", self.summarize_shown_note)
        self.claude_buttons.append(self.summarize_note)
        self.notes_head, self.notes_right = QWidget(), QWidget()
        row = QHBoxLayout(self.notes_head)
        row.setContentsMargins(0, 0, 0, 0)
        for widget in self.modes.values():
            row.addWidget(widget)
        row.addStretch(1)
        self.film_button = film.button(self.film, self.notes_right)
        row.addWidget(self.film_button)
        row.addWidget(self.summarize_note)
        self.notes_notice = self.new_notice()
        self.editor = Editor(self.choose)
        self.editor.text.set_code(self.style_used == "code")
        self.editor.closed.connect(self.editor_closed)
        self.editor.saved.connect(self.note_saved)
        self.editor.link.connect(open_web)
        self.saved = QTimer(self, singleShot=True, interval=0)  # not at once, as for self.activated
        self.saved.timeout.connect(self.update_notes)
        self.note_view = film.Reader(self.film)
        self.editor.text.lay(self.film)
        self.note_view.entered.connect(self.write_at)
        self.note_view.editable = True
        self.note_view.setFont(theme.text_font())
        self.note_view.setOpenLinks(False)
        self.note_view.anchorClicked.connect(lambda url: self.follow(url, self.note, self.note_sources))
        self.no_note = QLabel("Choose a note, or make a new one.", alignment=Qt.AlignCenter)
        self.paper = QStackedWidget()
        for widget in (self.no_note, self.note_view, self.editor):
            self.paper.addWidget(widget)
        right = self.notes_right
        layout = QVBoxLayout(right)
        for widget in (self.notes_head, self.notes_notice, self.paper):
            layout.addWidget(widget)
        layout.setStretch(2, 1)
        split = QSplitter(childrenCollapsible=False)
        split.addWidget(self.notes_side)
        split.addWidget(right)
        split.setSizes([300, 800])
        split.setStretchFactor(1, 1)
        return split

    def editing(self):
        return self.paper.currentWidget() is self.editor

    def choose_note(self, item):
        """Show the note that was clicked, in the mode that is on. With Ctrl or Shift, more are only selected."""
        if not item or item.data(0, KIND) != "page" or (
                QApplication.keyboardModifiers() & (Qt.ControlModifier | Qt.ShiftModifier)):
            return
        path = common.ROOT / item.data(0, VALUE)
        self.open_note(path)

    def open_note(self, path):
        if self.note and same_file(path, self.note) or not path.is_file():
            return
        self.tell("")
        if not self.editor.leave():
            QTimer.singleShot(0, self.select_note)  # the click itself still selects the other
            return
        if self.mode == "read":
            self.read_note(path)
        else:
            self.load(path)
            self.notes_tree.setFocus()  # so that its keys go on working; a click in the text begins writing
        self.show_buttons()

    def set_mode(self, mode):
        """Read, or write live or as code."""
        note = self.note
        if mode != "read":
            self.editor.text.set_code(mode == "code")
            self.style_used = mode
            if note and not self.editing():
                self.load(note)
        elif self.editing():
            if not self.editor.leave():
                self.show_buttons()
                return
            self.show_again()
            self.saved.start()
        self.keep_mode(mode)
        if self.editing():
            self.editor.text.setFocus()
        self.show_buttons()

    def keep_mode(self, mode):
        self.mode = mode
        self.settings.setValue("mode", mode)
        self.settings.setValue("style", self.style_used)

    def load(self, path, draft=None, lesson=None):
        """Put a note, or a draft of one, in the editor. Call its leave() first."""
        if draft is None:
            try:
                id = lessons.lesson_id(vault.read(path))
            except OSError:  # the editor says what is wrong
                id = None
            lesson = id and lessons.find(lessons.folder(), id)
        self.note, self.new, self.draft = path, draft is not None, None
        self.editor.open(path, lesson or None, draft)
        self.paper.setCurrentWidget(self.editor)
        if self.mode == "read":
            self.keep_mode(self.style_used)

    def read_note(self, path):
        try:
            text = vault.read(path)
        except OSError as error:
            self.tell(f"“{path.name}” cannot be read: {reason(error)}.")
            return
        self.note = path
        markdown, self.note_sources = render(text)
        self.show_markdown(markdown, self.note_view)
        self.paper.setCurrentWidget(self.note_view)

    def show_again(self):
        """Read the note that was left once more, to be read; nothing is shown if it never became a file."""
        if self.note and self.note.is_file():
            self.read_note(self.note)
        else:
            self.note = None
            self.paper.setCurrentWidget(self.no_note)

    def select_note(self):
        """Select the note that is shown."""
        if self.note and self.note.is_file() and self.note.is_relative_to(common.ROOT):
            self.notes_tree.show_row("page", self.note.relative_to(common.ROOT).as_posix())
        else:
            self.notes_tree.blockSignals(True)
            self.notes_tree.setCurrentItem(None)
            self.notes_tree.clearSelection()
            self.notes_tree.blockSignals(False)

    def note_saved(self, path):
        if self.new:
            self.new, self.fresh = False, path
        self.saved.start()

    def update_notes(self):
        """List the notes again. The selection and the place stay; a note that is new is selected."""
        if QApplication.activeModalWidget():
            return
        try:
            self.list_notes(again=True)
        except OSError:
            return
        if self.fresh and self.fresh == self.note:
            self.select_note()
        self.fresh = None
        self.show_buttons()

    def to_send(self):
        """The notes selected, also those in selected folders; else the one that is shown."""
        chosen = [x.data(0, VALUE) for x in self.notes_tree.selectedItems()]
        if not chosen and self.note and self.note.is_relative_to(common.ROOT):
            return [self.note.relative_to(common.ROOT).as_posix()]
        return self.notes_in(chosen)

    def notes_in(self, files):
        return [value for _, _, kind, value in self.notes_tree.rows if kind == "page"
                and any(value == x or value.startswith(f"{x}/") for x in files)]

    def fill_send(self, menu, files):
        menu.clear()
        kept = notes.shelved(common.ROOT)
        fields = {kept.get(x) for x in files}
        for field, label in vault.FIELDS.items():
            action = menu.addAction(theme.symbol(field), label, lambda field=field: self.send(files, field))
            action.setIconVisibleInMenu(True)
            action.setCheckable(True)
            action.setChecked(fields == {field})
        menu.addSeparator()
        menu.addAction("Take out of the Library", lambda: self.send(files, "")).setEnabled(bool(fields - {None}))

    def send(self, files, field):
        """Show these notes in the Library under this field, or with "" no longer."""
        self.tell("")
        mine = self.note and any(common.ROOT / x == self.note for x in files)
        if mine and not self.put_down(self.note.relative_to(common.ROOT).as_posix()):
            return
        done, failed = [], []
        for file in files:
            try:
                notes.shelve(common.ROOT, file, field)
                done.append(Path(file).stem)
            except FileNotFoundError:
                failed.append(f"“{Path(file).stem}” (it is not saved yet)")
            except (OSError, ValueError) as error:
                failed.append(f"“{Path(file).stem}” ({reason(error)})")
        if mine:
            self.take_up()
        self.update_list()
        self.show_buttons()
        what = f"“{done[0]}” is" if len(done) == 1 else f"{len(done)} notes are"
        where = f"now in the Library, under {vault.FIELDS[field]}." if field else "no longer in the Library."
        said = [f"{what} {where}"] if done else []
        if failed:
            said.append(f"Not changed: {', '.join(failed[:5])}" + (f" and {len(failed) - 5} more." if failed[5:] else "."))
        self.tell(" ".join(said))

    def summarize_shown_note(self):
        if self.editing() and not self.editor.leave():
            return
        if self.note and self.note.is_file():
            self.summarize(self.note)

    def list_notes(self, again=False):
        """Fill the Notebook's tree, in the same way."""
        rows = self.notes_listed()
        self.notes_tree.marks = notes.shelved(common.ROOT)
        (self.notes_tree.refill if again else self.notes_tree.fill)(rows)

    def notes_listed(self):
        if query := self.notes_query.text().strip():
            hits = [(0, hit["title"], "page", hit["file"]) for hit in search.search(query, common.ROOT)
                    if hit["file"].startswith("notes/")]
            return hits or [(0, "No note has these words.", "nothing", "")]
        return in_order([(0, "My notes", "folder", "notes"), *notes.listed(common.ROOT)], self.sort_button.isChecked())

    def write(self):
        if self.lesson:
            self.write_note(self.lesson.id)
        elif self.page:
            self.edit(self.page)

    def edit(self, path):
        if self.is_open(path):
            self.tabs.setCurrentWidget(self.notebook)
        elif self.editor.leave():
            self.show_editor(path)

    def edit_at(self, words, part):
        """Write on in the note that the Library shows, where it was double-clicked."""
        self.write_at(words, part, self.page)

    def write_at(self, words, part, note=None):
        """The same for the note that the Notebook shows."""
        note = note or self.note
        self.edit(note)
        if self.is_open(note):
            self.editor.text.go_to(words, part)

    def write_note(self, id):
        """Open this lesson's note, or a draft of one."""
        note, lesson = lessons.written(common.ROOT).get(id), lessons.find(lessons.folder(), id)
        if note:
            self.edit(note)
        elif not lesson:
            self.tell(f"There is no lesson {id} in {lessons.folder()}.")
        elif self.editing() and self.editor.disk is None and self.draft == id:
            self.tabs.setCurrentWidget(self.notebook)
        elif self.editor.leave():
            # Only now: leaving may have saved a note for this lesson, or one with the same title.
            if note := lessons.written(common.ROOT).get(id):
                self.show_editor(note)
            else:
                self.show_editor(lessons.note_path(common.ROOT, lesson.title), lesson,
                                 lessons.new_note(lesson, date.today()))
                self.draft = id

    def is_open(self, path):
        return self.editing() and same_file(path, self.editor.path)

    def show_editor(self, path, lesson=None, draft=None):
        self.tell("")
        self.load(path, draft, lesson)
        self.tabs.setCurrentWidget(self.notebook)
        self.select_note()
        self.show_buttons()
        self.editor.text.setFocus()

    def editor_closed(self):
        """Done: the note is shown as a finished page."""
        self.show_again()
        if self.note:
            self.keep_mode("read")
        self.saved.start()
        self.show_buttons()
