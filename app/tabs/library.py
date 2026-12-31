"""The Library tab: search, read a page or a lesson, follow its citations."""
import re
import shutil
from datetime import date

import search
import vault
from library import lessons
from library.tree import KIND, VALUE, in_order
from look import theme
from look.scene import Scene
from markup.markdown_view import render
from notebook import notes
from notebook.editor import reason, transcript_page, write
from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QSplitter,
)

from tabs import common
from tabs.common import button, column, count_of, inside, open_web


class LibraryTab:
    def library_tab(self):
        self.summary = QLabel()
        self.mascot = QLabel()
        self.mascot.setPixmap(theme.symbol("mascot").pixmap(128, 128))
        self.mascot.setFixedWidth(136)
        self.query = QLineEdit(placeholderText="Search, or type a question and press Ask Claude")
        self.query.textChanged.connect(lambda: self.list_pages())
        ask = button("Ask Claude", self.ask, "a")
        self.claude_buttons.append(ask)
        self.notice = self.new_notice()
        self.tree = self.new_tree("tree", self.library_menu)
        self.tree.currentItemChanged.connect(lambda item, _: item and self.choose_item(item))
        self.tree.dropped.connect(self.drop)
        self.tree.rearranged.connect(self.rearrange)
        self.sort_button, self.manage = self.new_sort_button(), self.new_manage(self.tree, self.library_menu)
        self.viewer = theme.Page()
        self.viewer.entered.connect(self.edit_at)
        self.viewer.setFont(theme.text_font())
        self.viewer.setOpenLinks(False)
        self.viewer.anchorClicked.connect(self.follow)
        self.memorize = QCheckBox("Memorize this page")
        self.memorize.setToolTip("Make review cards from it")
        self.memorize.clicked.connect(self.set_memorize)
        self.write_button = button("Edit note", self.write, "a")
        self.summarize_button = button("Summarize in bullets", self.summarize)
        self.claude_buttons.append(self.summarize_button)
        split = QSplitter()
        self.add_files_button = button("Add files", self.choose_files)
        self.add_files_button.setToolTip("Copy files to the Library. You can also drop files, or a link from a web browser, here.")
        split.addWidget(column(self.tree, [self.sort_button, self.manage, self.add_files_button]))
        split.addWidget(column(self.viewer, [self.memorize, self.write_button, self.summarize_button]))
        split.setSizes([320, 780])
        top = Scene()
        row = QHBoxLayout(top)
        row.setContentsMargins(12, 6, 12, 6)
        row.addWidget(self.mascot)
        row.addWidget(column(self.summary, [self.query, ask], self.notice))
        box = column(top, split)
        box.layout().setStretch(1, 1)
        return box

    def list_pages(self, again=False):
        """Fill the Library's tree. again: only if something changed, and the selection and the place stay."""
        rows = self.pages_listed()
        self.tree.marks = {value: "quill" for _, _, kind, value in rows if kind == "page" and value.startswith("notes/")}
        self.tree.marks |= {value: "scroll" for _, _, kind, value in rows if kind == "page" and value.startswith("wiki/sources/")}
        (self.tree.refill if again else self.tree.fill)(rows)

    def pages_listed(self):
        """The rows of the tree: depth, label, kind and value."""
        if query := self.query.text().strip():
            hits = [(0, hit["title"], "page", hit["file"]) for hit in search.search(query, common.ROOT)]
            hits += [(0, label, "page", file) for file, label, _ in self.sources_listed() if all(x in label.lower() for x in query.lower().split())]
            return hits or [(0, "The wiki doesn't know this.", "nothing", "")]
        groups = {}  # each category's rows, by its kind and value
        pages = [(f"wiki/{path.name}", path.stem, vault.frontmatter(vault.read(path))[0]) for path in vault.pages(common.ROOT)]
        sent = notes.shelved(common.ROOT)
        titles = {file: label for _, label, _, file in notes.listed(common.ROOT)}
        for field, label in vault.FIELDS.items():
            groups[f"section:{field}"] = [(0, label, "section", field)]
            groups[f"section:{field}"] += [(1, fields.get("title", stem), "page", file) for file, stem, fields in pages
                                           if f"field/{field}" in fields.get("tags", "")]
            groups[f"section:{field}"] += [(1, titles[x], "page", x) for x in sent if sent[x] == field]
            groups[f"section:{field}"] += [(1, label, "page", file) for file, label, tags in self.sources_listed() if f"field/{field}" in tags]
        if transcripts := lessons.lessons(lessons.folder()):
            groups["section:lessons"] = [(0, "Lessons", "section", "lessons"),
                                         *lessons.arranged(transcripts, self.places())]
        descending = self.sort_button.isChecked()
        return [row for name in self.categories() if name in groups for row in in_order(groups[name], descending)]

    def sources_listed(self):
        """(record, title, tags) of the sources that were added to a field of the Library."""
        found = [(path, vault.frontmatter(vault.read(path))[0]) for path in sorted((common.ROOT / "wiki/sources").glob("*.md"))]
        return [(f"wiki/sources/{path.name}", fields.get("title") or path.stem, fields["tags"]) for path, fields in found if "tags" in fields]

    def choose_item(self, item):
        if item.data(0, KIND) == "lesson":
            self.open_lesson(item.data(0, VALUE))
        elif item.data(0, KIND) == "page":
            self.open_page(item.data(0, VALUE))

    def deselect_others(self):
        """Leave a row selected only if it is what is shown, so that any other can be clicked."""
        item = self.tree.currentItem()
        if not item:
            return
        kind, value = item.data(0, KIND), item.data(0, VALUE)
        if self.lesson:
            shown = kind == "lesson" and value == self.lesson.id
        else:
            shown = kind == "page" and common.ROOT / value == self.page
        if not shown:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(None)
            self.tree.blockSignals(False)

    def drop(self, dragged, origin, goal):
        """What was dragged into another row of the tree; each is given as "kind:value"."""
        kind, _, value = dragged.partition(":")
        if kind in ("lesson", "playlist"):
            self.place(dragged, goal)
        elif value.startswith("notes/"):
            self.send([value], goal.partition(":")[2])
            self.show_dropped(dragged, goal)
        else:
            self.change_field(value, origin.partition(":")[2], goal.partition(":")[2])

    def places(self):
        """Where the user put lessons and playlists. Only Argo knows: the files are Korean Lesson STT's."""
        return self.remembered("places")

    def place(self, dragged, goal):
        kind, _, name = goal.partition(":")
        self.remember("places", self.places() | {dragged: name if kind == "playlist" else ""})
        self.tree.refill(self.pages_listed())
        self.show_dropped(dragged, goal)

    def show_dropped(self, dragged, goal):
        """Open the row it went into; select it if it can be."""
        kind, _, value = dragged.partition(":")
        above = tuple(goal.split(":", 1))
        self.tree.show_row(kind, value, above)

    def change_field(self, file, old, new):
        """Move a wiki page to another category: its field tag is changed, and nothing else."""
        path, line = common.ROOT / file, rb"^(tags:[ \t]*\[)([^\]\r\n]*)\]"
        self.tell("")
        try:
            before = path.read_bytes()
            header = re.match(rb"---\r?\n.*?\r?\n---\r?\n", before, re.DOTALL)
            tags = header and re.search(line, header[0], re.MULTILINE)
            names = [x.strip() for x in tags[2].decode().split(",")] if tags else []
            if f"field/{old}" not in names:
                raise ValueError("its list of tags cannot be read")
            names = dict.fromkeys(f"field/{new}" if x == f"field/{old}" else x for x in names)
            after = before[:tags.start(2)] + ", ".join(names).encode() + before[tags.end(2):]
            if not write(path, after, before):
                raise ValueError("another program changed the file")
        except (OSError, ValueError) as error:
            self.tell(f"Not moved: {reason(error)}.")
            return
        self.refresh()
        self.show_dropped(f"page:{file}", f"section:{new}")

    def library_menu(self, menu, file, holder=None):
        """What can be done in the Library, given as in fill_menu; a lesson is "lesson:<id>"."""
        self.start_menu(menu, holder)
        for row in (file, holder or ""):
            if row.startswith(("lesson:", "playlist:")) or row == "section:lessons":
                self.lesson_menu(menu, row)
        if file.endswith(".md"):
            menu.addAction("Open in KRR", lambda: self.krr_file(file))
        if file.startswith("notes/"):
            menu.addAction("Edit note", lambda: self.edit(common.ROOT / file))
            self.fill_send(menu.addMenu("Send to Library"), [file])
            menu.addSeparator()
        field = holder.partition(":")[2] if holder and holder.startswith("section:") else ""
        if field in vault.FIELDS and (files := self.pages_in(holder)):
            menu.addAction(f"Open this field in KRR ({count_of(len(files), 'page')})", lambda: self.krr_files(vault.FIELDS[field], files))
        menu.addAction("Add files…", lambda: self.choose_files(field)).setEnabled(not self.queue and not self.reads())
        pdf = menu.addAction("Summarize a PDF… (sends it to Anthropic)", self.note_from_pdf)
        pdf.setEnabled(not self.claude_works() and not self.reads())

    def open_page(self, file):
        path = common.ROOT / file
        if not path.is_file():
            return
        try:
            text = vault.read(path)
        except OSError as error:
            self.tell(f"“{path.name}” cannot be read: {error.strerror}.")
            return
        self.page, self.lesson = path, None
        self.tell("")
        self.deselect_others()
        self.show_page(text)
        self.memorize.setEnabled(path.parent.name == "wiki")
        self.memorize.setChecked(vault.frontmatter(text)[0].get("memorize") == "true")
        self.show_buttons()

    def show_page(self, text):
        self.page_text = text
        markdown, self.sources = render(text)
        if self.page.is_relative_to(common.ROOT / "notes"):
            markdown = f"*Your own note, not a checked source.*\n\n{markdown}"
        self.show_markdown(markdown)

    def show_markdown(self, text, viewer=None):
        viewer = viewer or self.viewer
        viewer.setMarkdown(text)
        viewer.document().setDocumentMargin(12)
        theme.dress(viewer.document())

    def open_lesson(self, id):
        """Show a transcript. It is no page of the vault: nothing may change it or send it to Claude."""
        lesson = lessons.find(lessons.folder(), id)
        if not lesson:
            self.tell(f"There is no lesson {id} in {lessons.folder()}.")
            return
        self.page, self.sources, self.lesson = None, {}, lesson
        self.tell("")
        self.deselect_others()
        old, self.transcript = self.transcript, transcript_page(lesson, self.viewer)
        self.viewer.setDocument(self.transcript)
        if old:
            old.deleteLater()
        self.memorize.setEnabled(False)
        self.memorize.setChecked(False)
        self.show_buttons()

    def follow(self, url, note=None, sources=None):
        """Open a link in the page of the Library, or in a note of the Notebook with these sources."""
        if self.lesson and not note:
            open_web(url)
            return
        kind, _, value = url.toString().partition(":")
        sources = sources if note else self.sources
        if kind == "page":
            name = QUrl.fromPercentEncoding(value.encode())
            if name.startswith("lesson:"):
                self.show_library()
                self.open_lesson(name.removeprefix("lesson:"))
                return
            file = notes.goal(common.ROOT, name)
            if not file or not inside(common.ROOT / file, file.partition("/")[0]):
                self.tell(f"There is no page “{name}”.")
            elif note and file.startswith("notes/"):
                self.open_note(common.ROOT / file)
                self.select_note()
            else:
                if note and not file.startswith("raw/"):
                    self.show_library()
                if file.startswith(("raw/", "text/")):
                    self.open_source(file, "")
                else:
                    self.open_page(file)
        elif kind == "src" and value in sources:
            if note and not sources[value][0].startswith("raw/"):  # a text is shown in the Library
                self.show_library()
            self.open_source(*sources[value])
        elif kind == "verify":
            self.verify(int(value), note)
        else:
            open_web(url)

    def open_source(self, target, anchor):
        path = common.ROOT / target
        if not path.suffix:
            path = path.with_name(path.name + ".md")
        if path.suffix == ".pdf" and shutil.which("evince") and anchor.startswith("page="):
            QProcess.startDetached("evince", ["-i", anchor[5:], str(path)])
        elif path.suffix == ".md":
            self.show_markdown(vault.read(path))
            self.page, self.lesson = path, None
            self.tell("")
            self.deselect_others()
            self.memorize.setEnabled(False)
            self.show_buttons()
            self.viewer.find(anchor)
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))

    def verify(self, number, note=None):
        page = note or self.page  # another one may be shown by the time the question is answered
        if not page:
            return
        lines = vault.read(page).split("\n")
        answer = QMessageBox.question(
            self, "Mark as verified",
            f"Did you check this against the original source?\n\n{lines[number]}")
        if answer == QMessageBox.Yes:
            lines[number] = lines[number].replace("⚠️ verify", f"✅ verified {date.today()}", 1)
            page.write_text("\n".join(lines), encoding="utf-8", newline="\n")
            if note:
                self.take_up()
            else:
                self.open_page(page.relative_to(common.ROOT))
            self.refresh()

    def set_memorize(self, on):
        if not self.page:
            return
        self.memorize_page(self.page, on)

    def memorize_page(self, path, on):
        text = vault.read(path)
        value = "true" if on else "false"
        path.write_text(re.sub(r"^memorize:.*$", f"memorize: {value}", text, count=1,
                                    flags=re.MULTILINE), encoding="utf-8", newline="\n")
        self.refresh()

    def show_library(self):
        if self.tabs.currentWidget() is self.notebook:
            self.setWindowState(self.windowState() & ~Qt.WindowFullScreen)  # F11 works only in the editor
        self.tabs.setCurrentWidget(self.library)
