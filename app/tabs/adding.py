"""The Add tab, and files copied to the Library by hand or by dropping them."""
import hashlib
import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit

import ingest
import vault
from library.adding import KINDS, Choose, is_web
from library.tree import VALUE
from look import theme
from PySide6.QtCore import QProcess, Qt, QTimer, QUrl
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QWidget,
)

from tabs import common
from tabs.claude import command_prompt
from tabs.common import button, count_of


def make_slug(title):
    return "-".join(re.findall(r"[a-z0-9]+", title.lower())[:8])


def slug_for(title, source):
    """The short name of a source; a title in Korean gives none, so then it comes from the source itself."""
    slug = make_slug(title)
    if len(re.sub(r"[^a-z]", "", slug)) >= 3:
        return slug
    data = source.encode()
    if not re.match(r"https?://", source):
        data = Path(source).expanduser().read_bytes()
    return "-".join(filter(None, ("source", slug, hashlib.sha256(data).hexdigest()[:8])))


class AddingTab:
    def add_tab(self):
        self.source = QLineEdit(placeholderText="File path or https:// address")
        self.title = QLineEdit()
        self.published = QLineEdit(placeholderText="e.g. 2026-02-26 (optional)")
        form = QWidget()
        layout = QFormLayout(form)
        row = QWidget()
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.addWidget(self.source)
        line.addWidget(button("Browse…", self.browse))
        layout.addRow("Source", row)
        layout.addRow("Title", self.title)
        layout.addRow("Published", self.published)
        self.write_pages = QCheckBox("Then have Claude write wiki pages (sends the source to Anthropic)")
        layout.addRow(self.write_pages)
        self.add_button = button("Add source", self.add_source, "a")
        layout.addRow(self.add_button)
        web = button("Summarize web page or PDF into a note (sends it to Anthropic)", self.summarize_source)
        self.claude_buttons.append(web)
        layout.addRow(web)
        self.added = QLabel(wordWrap=True)
        layout.addRow(self.added)
        self.stop_reading = button("Stop reading", self.stop_reader)
        self.stop_reading.hide()
        layout.addRow(self.stop_reading)
        return form

    def note_from_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a PDF to summarize", str(Path.home()), "PDF (*.pdf *.PDF)")
        if path:
            self.source.setText(path)
            self.title.setText(Path(path).stem)
            self.published.clear()
            self.tabs.setCurrentWidget(self.adding)
            self.summarize_source()

    def choose_files(self, field=""):
        paths, _ = QFileDialog.getOpenFileNames(self, "Choose files to copy to the Library", str(Path.home()),
                                                f"Sources ({' '.join(f'*{x} *{x.upper()}' for x in KINDS)})")
        if paths:
            self.offer_files(paths, field)

    def offer_files(self, sources, field=""):
        """Show these and the files related to them; add those that stay ticked."""
        if self.queue or self.reads():
            self.tell("Files are still being added. Try again in a moment.")
            return
        dialog = Choose(self, sources, theme.symbol, field or self.settings.value("field", "", str))
        if self.confirm(dialog):
            self.settings.setValue("field", dialog.field.currentData())
            self.add_files(dialog.chosen(), dialog.field.currentData())
        dialog.deleteLater()

    def confirm(self, dialog):
        return dialog.exec() == QDialog.Accepted

    def add_files(self, chosen, field):
        """Copy these, (source, title), one after the other."""
        self.queue, self.copied, self.refused = list(chosen), [], []
        self.total = len(self.queue)
        self.tell(f"Adding {count_of(self.total, 'file')}…")
        QTimer.singleShot(0, lambda: self.add_next(field))

    def add_next(self, field):
        if not self.queue:
            self.files_added(field)
            return
        (source, title), web = self.queue[0], is_web(self.queue[0][0])
        name, records = source if web else Path(source).name, set((common.ROOT / "wiki/sources").glob("*.md"))

        def then(file):
            record = f"wiki/sources/{file.stem}.md"
            new = common.ROOT / record not in records
            if new or ingest.shown(common.ROOT, record, field):
                self.copied.append((file.stem, new))
            else:
                self.refused.append(f"“{name}” is in the Library already")
            go_on()

        def failed(reason):
            self.refused.append(f"“{name}”: {reason}")
            go_on()

        def go_on():
            self.queue = self.queue[1:]
            QTimer.singleShot(0, lambda: self.add_next(field))
        self.store(source, lambda: title or (web and (ingest.web_title(source) or unquote(Path(urlsplit(source).path).stem))),
                   lambda: ingest.stored(source, common.ROOT) if web else ingest.same(source, common.ROOT), then, field, failed)

    def files_added(self, field):
        new = [x for x, fresh in self.copied if fresh]
        ingest.together(common.ROOT, new)
        self.refresh()
        said = [f"{count_of(len(self.copied), 'file')} now in the Library, under {vault.FIELDS[field]}."] if self.copied else []
        if self.refused:
            said.append(f"Not added: {'; '.join(self.refused[:5])}{f'; and {len(self.refused) - 5} more' if self.refused[5:] else ''}.")
        self.added.setText("")
        if self.copied:
            self.tree.show_row("page", f"wiki/sources/{self.copied[0][0]}.md", ("section", field))
        self.tell(" ".join(said))

    @staticmethod
    def dropped_sources(data):
        """What can be added of the files or the link that is dragged."""
        urls = [x for x in data.urls() if x.isLocalFile() or x.scheme() in ("http", "https")]
        if not urls and re.fullmatch(r"https?://\S+", data.text().strip()):
            urls = [QUrl(data.text().strip())]
        return [x.toLocalFile() if x.isLocalFile() else x.toString(QUrl.FullyEncoded) for x in urls
                if not x.isLocalFile() or Path(x.toLocalFile()).suffix.lower() in KINDS and os.path.isfile(x.toLocalFile())]

    def dragEnterEvent(self, event):
        if self.tabs.currentWidget() in (self.library, self.adding) and event.source() is None and self.dropped_sources(event.mimeData()):
            event.setDropAction(Qt.CopyAction)
            event.accept()

    def dropEvent(self, event):
        sources = list(dict.fromkeys(self.dropped_sources(event.mimeData())))
        event.setDropAction(Qt.CopyAction)
        event.accept()
        item = self.tree.itemAt(self.tree.viewport().mapFrom(self, event.position().toPoint())) if self.tree.isVisible() else None
        while item and item.parent():
            item = item.parent()
        field = item.data(0, VALUE) if item and item.data(0, VALUE) in vault.FIELDS else ""
        # The program it comes from waits until the drop is over
        QTimer.singleShot(0, lambda: self.offer_files(sources, field))

    def browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a source", str(Path.home()),
                                              "Sources (*.pdf *.PDF *.md *.txt *.html *.xml)")
        if path:
            self.source.setText(path)
            if not self.title.text():
                self.title.setText(Path(path).stem)

    def add_source(self):
        source, title = self.source.text().strip(), self.title.text().strip()
        if not source or not title:
            self.added.setText("A source and a title are needed.")
            return
        write = self.write_pages.isChecked()

        def then(file):
            if write:
                self.run_claude(command_prompt("ingest", file.relative_to(common.ROOT).as_posix()), write=True)
        self.store(source, lambda: title, lambda: None, then)

    def summarize_source(self):
        """One summary page, with citations, of a web page or a PDF."""
        source, title = self.source.text().strip(), self.title.text().strip()
        web = re.match(r"https?://", source)
        if not web and not source.lower().endswith(".pdf"):
            self.added.setText("Choose a PDF, or paste a web address that starts with https://, first.")
            return

        def then(file):
            self.run_claude(command_prompt("summarize", file.relative_to(common.ROOT).as_posix()), write=True,
                            new_page=f"wiki/summary-{file.stem}.md")
        self.store(source, lambda: title or (ingest.web_title(source) if web else Path(source).stem),
                   lambda: ingest.stored(source, common.ROOT) if web else ingest.same(source, common.ROOT), then)

    def store(self, source, title, known, then, field="", failed=None):
        """Put a source in raw/ and call then(its file). title() and known(), the file if it is there, may take time.

        field: where the Library lists it. failed(reason) is called if it was not added; without it, the Add tab says so."""
        if self.reads() or self.queue and not failed:
            return
        failed = failed or (lambda reason: self.added.setText(f"Not added: {reason}"))
        slug, published = "", not field and self.published.text().strip() or "unknown"
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            file = known()
            if not file:
                if not (title := title()):
                    failed("this page has no usable title. Type one, then try again")
                    return
                slug = slug_for(title, source)
                if field and ((common.ROOT / f"wiki/sources/{slug}.md").exists() or list((common.ROOT / "raw").glob(f"{slug}.*"))):
                    slug += f"-{hashlib.sha256(source.encode()).hexdigest()[:8]}"  # another source with this title
                file = ingest.ingest(source, slug, title, published, root=common.ROOT, field=field)
        except ingest.Scanned:
            self.read_scan([source, "--slug", slug, "--title", title, "--published", published, "--field", field], then, failed)
            return
        except Exception as error:  # noqa: BLE001 - show every failure to the user
            failed(str(error))
            return
        finally:
            QApplication.restoreOverrideCursor()
        self.stored(file, then, field)

    def stored(self, file, then, field=""):
        if field:  # what is typed in the Add tab stays
            then(file)
            return
        self.added.setText(f"Stored as {file.relative_to(common.ROOT).as_posix()}")
        for box in (self.source, self.title, self.published):
            box.clear()
        then(file)

    def read_scan(self, arguments, then, failed):
        self.reader = QProcess(self)
        self.reader.finished.connect(lambda code, status: self.scan_read(code, status, then, failed, arguments[-1]))
        self.reader.readyReadStandardError.connect(self.show_reading)
        self.said, self.stopped = "", False
        self.added.setText("This PDF has scanned pages. They are read on this computer…")
        self.add_button.setEnabled(False)
        for widget in self.claude_buttons:
            widget.setEnabled(False)
        self.stop_reading.show()
        # = keeps a title that begins with a hyphen from being taken for an option
        source, *rest = arguments
        options = [f"{name}={value}" for name, value in zip(rest[::2], rest[1::2], strict=True)]
        self.reader.start(sys.executable, [ingest.__file__, *options, f"--root={common.ROOT}", "--", source])

    def show_reading(self):
        self.said += bytes(self.reader.readAllStandardError()).decode(errors="replace")
        if found := re.findall(r"^page (\d+) of (\d+)\r?$", self.said, re.MULTILINE):
            self.added.setText(f"Reading scanned pages on this computer: {found[-1][0]} of {found[-1][1]} done.")
            if self.queue and self.tabs.currentWidget() is self.library:
                self.tell(f"File {self.total - len(self.queue) + 1} of {self.total} is a scan: page {found[-1][0]} of {found[-1][1]} is read. "
                          "The Add tab has a Stop button.")

    def scan_read(self, code, status, then, failed, field):
        self.show_reading()
        file = bytes(self.reader.readAllStandardOutput()).decode(errors="replace").strip()
        self.reader = None
        self.stop_reading.hide()
        self.add_button.setEnabled(True)
        for widget in self.claude_buttons:
            widget.setEnabled(not self.claude_works())
        self.krr.closer.setEnabled(self.krr.may_ask() and not self.claude_works())
        self.show_buttons()
        if code == 0 and status == QProcess.NormalExit:
            self.stored(Path(file), then, field)
        else:
            reason = "stopped" if self.stopped else (self.said.strip().splitlines() or ["it could not be read"])[-1].removeprefix("ingest failed: ")
            failed(reason)

    def reads(self):
        return self.reader is not None

    def stop_reader(self):
        if self.reader:
            self.queue = self.queue[:1]  # the others are not begun
            self.stopped = True  # on Windows the program cannot say so itself
            common.end(self.reader)
