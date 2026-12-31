"""The KRR tab: which text it shows, and what is done with what it finds."""
import os
from datetime import date
from pathlib import Path

import vault
from krr import analysis
from krr.panel import Krr
from library import lessons
from library.adding import is_web
from library.tree import renamed
from look import theme
from notebook import notes
from notebook.editor import reason, write
from planner import model
from PySide6.QtWidgets import QApplication, QMessageBox

from tabs import common
from tabs.common import count_of, same_file

FOLDER = "notes/KRR"  # where its results are kept
OLD = "notes/Extracts"


class KrrTab:
    def take_old_name(self):
        """The tab was called Extract until 2026-12-31. What was kept under that name goes along: settings, folder, and links to it."""
        if self.settings.contains("extract"):
            if not self.settings.contains("krr"):
                self.settings.setValue("krr", self.settings.value("extract"))
            self.settings.remove("extract")
        if not (common.ROOT / OLD).is_dir() or os.path.lexists(common.ROOT / FOLDER):
            return
        try:
            notes.rename(common.ROOT, OLD, Path(FOLDER).name)
        except (OSError, ValueError):
            return  # it stays as it is, and can be used as any folder
        self.move_links(OLD, FOLDER, False)
        for name in ("tree", "notebook"):
            if self.settings.contains(name):
                self.settings.setValue(name, sorted(renamed(x, OLD, FOLDER) for x in self.settings.value(name, [], list)))
        self.remember("symbols", {renamed(x, OLD, FOLDER): y for x, y in self.remembered("symbols").items()})

    def krr_tab(self):
        kept = self.remembered("krr")
        view = Krr(self.fill_texts, date.today, kept.get("view"), kept.get("size"), self.all_words)
        view.configured.connect(lambda name, size: self.remember("krr", {"view": name, "size": size}))
        view.asked.connect(self.read_closer)
        view.kept.connect(self.keep_krr)
        self.claude_buttons.append(view.closer)
        return view

    def fill_texts(self, menu):
        """The texts to choose from: what is open, what was copied, and all pages and notes."""
        self.start_menu(menu, None)
        opened = {x.relative_to(common.ROOT).as_posix(): where for x, where in ((self.note, "Notebook"), (self.page, "Library"))
                  if x and x.is_relative_to(common.ROOT) and x.is_file()}
        for file, where in opened.items():
            menu.addAction(f"Open in the {where}: {Path(file).stem}".replace("&", "&&"), lambda file=file: self.krr_file(file))
        copied = QApplication.clipboard().text()
        menu.addAction("What I copied", lambda: self.krr_text("Copied text", copied)).setEnabled(bool(copied.strip()))
        menu.addSeparator()
        pages = [(path, vault.frontmatter(vault.read(path))[0]) for path in vault.pages(common.ROOT)]
        menu.addAction("The whole Library", lambda: self.krr_files("My Library", self.pages_in(""))).setEnabled(bool(self.pages_in("")))
        for field, label in vault.FIELDS.items():
            part = menu.addMenu(theme.symbol(field), label)
            self.add_whole(part, "The whole field", label, self.pages_in(f"section:{field}"))
            for path, fields in pages:
                if f"field/{field}" in fields.get("tags", ""):
                    part.addAction(fields.get("title", path.stem).replace("&", "&&"),
                                   lambda file=f"wiki/{path.name}": self.krr_file(file))
            part.setEnabled(not part.isEmpty())
        mine, above = menu.addMenu(theme.symbol("quill"), "My notes"), {}
        self.add_whole(mine, "All my notes", "My notes", self.pages_in("folder:notes"))
        for _, label, kind, file in notes.listed(common.ROOT):
            part = above.get(file.rpartition("/")[0], mine)
            if kind == "folder":
                above[file] = part.addMenu(label.replace("&", "&&"))
                self.add_whole(above[file], "The whole folder", label, self.pages_in(f"folder:{file}"))
            else:
                part.addAction(label.replace("&", "&&"), lambda file=file: self.krr_file(file))
        mine.setEnabled(not mine.isEmpty())
        self.fill_lessons(menu.addMenu(theme.symbol("lessons"), "Lessons"),
                          lambda part, label, ids: part.addAction(label, lambda: self.krr_lessons(ids)))

    def add_whole(self, menu, what, title, files):
        """An entry for all of a field or folder, if it holds more than one page."""
        if len(files) > 1:
            menu.addAction(f"{what} ({len(files)} pages)", lambda: self.krr_files(title, files))
            menu.addSeparator()

    def pages_in(self, row):
        """The files of the pages and notes in "section:<field>" or "folder:<path>"; "" is the whole Library. Sources are left out, as they are
        long. Of all notes, those kept from KRR and planner pages are left out too."""
        kind, _, value = row.partition(":")
        if kind == "folder":
            skipped = (f"{FOLDER}/", f"{model.FOLDER}/") if value == "notes" else ()
            return [file for _, _, what, file in notes.listed(common.ROOT, value) if what == "page" and not file.startswith(skipped)]
        found = [f"wiki/{path.name}" for path in vault.pages(common.ROOT)
                 if not kind or f"field/{value}" in vault.frontmatter(vault.read(path))[0].get("tags", "")]
        return found + [file for file, field in notes.shelved(common.ROOT).items() if not kind or field == value]

    def krr_files(self, title, files):
        """Several pages as one text."""
        if self.editing() and any(same_file(common.ROOT / x, self.note) for x in files) and not self.editor.leave():
            return
        read = []
        for file in files:
            try:
                text = vault.read(common.ROOT / file)
            except OSError:  # such as a file removed just now
                continue
            read.append((vault.frontmatter(text)[0].get("title") or Path(file).stem, text))
        self.tabs.setCurrentWidget(self.krr)
        self.krr.open(f"{title}: {count_of(len(read), 'page')}", "", pages=read)
        self.krr.closer.setEnabled(self.krr.may_ask() and not self.claude_works() and not self.reads())

    def all_words(self):
        """The words of each sentence of the Library and the notes, for vectors. A page is read again only if it was changed."""
        found = {}
        for file in dict.fromkeys(self.pages_in("") + self.pages_in("folder:notes")):
            try:
                state = (common.ROOT / file).stat().st_mtime_ns
                found[file] = (self.words_read.get(file) if self.words_read.get(file, (0,))[0] == state else
                               (state, [x.words for x in analysis.analyse(file, vault.read(common.ROOT / file)).sentences]))
            except OSError:
                continue
        self.words_read = found
        return [line for _, lines in found.values() for line in lines]

    def readable(self, path):
        """The text of a source, for its record in the Library; else the page itself."""
        if path.parent == common.ROOT / "wiki/sources":
            original = common.ROOT / vault.frontmatter(vault.read(path))[0].get("file", "")
            return next((x for x in (common.ROOT / f"text/{path.stem}.md", original) if x.suffix in (".md", ".txt") and x.is_file()), path)
        return path

    def krr_file(self, file):
        path = common.ROOT / file
        if self.editing() and same_file(path, self.note) and not self.editor.leave():
            return
        try:
            text = vault.read(self.readable(path))
        except OSError as error:
            self.krr.state.setText(f"“{path.name}” cannot be read: {reason(error)}.")
        else:
            self.krr_text(vault.frontmatter(vault.read(path))[0].get("title") or path.stem, text, file)
        self.tabs.setCurrentWidget(self.krr)

    def krr_text(self, title, text, source=""):
        self.krr.open(title, text, source)
        self.krr.closer.setEnabled(self.krr.may_ask() and not self.claude_works() and not self.reads())

    def follow_source(self):
        """Read the text again when it was changed meanwhile. What Claude found stays, with a word about it."""
        view, path = self.krr, common.ROOT / self.krr.source
        if not view.source or is_web(view.source) or not path.is_file():
            return
        text = vault.read(self.readable(path))
        if text == view.text:
            return
        if view.made.by == "Claude":
            view.state.setText("The text was changed after Claude read it. Choose it again to read it anew.")
        else:
            self.krr_text(vault.frontmatter(vault.read(path))[0].get("title") or path.stem, text, view.source)

    def read_closer(self, prompt):
        made = self.krr.made
        if any(vault.PATIENT.search(x) for x in (prompt, " ".join(x.text for x in made.sentences))):
            QMessageBox.warning(self, "Not sent", "This looks like identifiable patient data.")
            return

        def then(code, text):
            if code == 0:
                self.krr.answer(made, text)
            else:
                self.krr.state.setText(f"Claude stopped (exit {code}). The Claude tab says why.")
            self.krr.closer.setEnabled(self.krr.may_ask())
        if self.run_claude(prompt, write=False, then=then):
            self.krr.state.setText("Claude is reading… this can take a few minutes. The Claude tab has a Stop button.")

    def keep_krr(self, title, text):
        """A new note in FOLDER; none is replaced."""
        name = lessons.file_name(title) or "KRR"
        for number in range(1, 1000):
            path = common.ROOT / f"{FOLDER}/{name}{f' {number}' if number > 1 else ''}.md"
            try:
                if write(path, text.encode(), None):
                    self.krr.state.setText(f"Kept as {path.relative_to(common.ROOT).as_posix()}.")
                    self.saved.start()
                    return
            except (OSError, ValueError) as error:
                self.krr.state.setText(f"Not kept: {reason(error)}.")
                return
