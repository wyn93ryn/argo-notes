"""Write one note, beside the transcript of its lesson. Text is never lost or written over without asking."""
import difflib
import os
import re
import stat
from collections import Counter
from pathlib import Path

import vault
from library import lessons
from look import film, theme
from look.pixels import PixelButton
from markup import journal, styles, symbols
from PySide6.QtCore import QEvent, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import (
    QFont,
    QGuiApplication,
    QIcon,
    QKeySequence,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextFormat,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from notebook.live import LiveText

LINE_END = re.compile("(\r\n|[\r\n\u2029\ufdd0\ufdd1])")  # what Qt takes for the end of a line
DELETED = "Not saved: the file was deleted elsewhere. Save writes it again."
MARKDOWN = QTextDocument.MarkdownDialectGitHub | QTextDocument.MarkdownNoHTML


def shown(document):
    """The document's text. toPlainText() would turn no-break spaces into plain ones."""
    return document.toRawText().replace("\u2029", "\n")


class Form:
    """How a file's text is stored, apart from what an editor shows: byte order mark and line endings."""

    def __init__(self, data):
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("it is not UTF-8 text") from None
        self.mark = "\ufeff" if text.startswith("\ufeff") else ""
        parts = LINE_END.split(text.removeprefix("\ufeff"))
        self.lines, self.ends = parts[::2], parts[1::2]
        usual = Counter(x for x in self.ends if x in ("\r\n", "\r", "\n")).most_common(1)
        self.end = usual[0][0] if usual else "\n"
        self.text = "\n".join(self.lines)

    def check(self, data):
        """Raise ValueError if an editor would not give these bytes back."""
        document = QTextDocument()
        document.setPlainText(self.text)
        if self.data(shown(document)) != data:
            raise ValueError("it has characters that would be lost")

    def data(self, text):
        """The bytes for an edited text; lines that were there before keep their own ending."""
        lines = text.split("\n")
        ends = [self.end] * (len(lines) - 1)
        if any(end != self.end for end in self.ends):
            for old, new, size in difflib.SequenceMatcher(None, self.lines, lines).get_matching_blocks():
                size = min(size, len(self.ends) - old, len(ends) - new)
                if size > 0:
                    ends[new:new + size] = self.ends[old:old + size]
        return (self.mark + "".join(x for pair in zip(lines, [*ends, ""], strict=True) for x in pair)).encode()


def read(path):
    """The file's bytes, or None if there is no file."""
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def write(path, data, old):
    """Put data in place of old (None: no file). False, and nothing written, if the file is not old any more."""
    target = Path(os.path.realpath(path))
    target.parent.mkdir(parents=True, exist_ok=True)
    mode = None
    if old is not None:
        try:
            mode = stat.S_IMODE(target.stat().st_mode)
        except FileNotFoundError:
            return False
        if not os.access(target, os.W_OK):
            raise PermissionError("the file is read-only")
    # Shortened, as a name holds 255 bytes
    part = target.with_name(os.fsencode(f".{target.name}")[:250].decode("utf-8", "ignore") + ".part")
    part.unlink(missing_ok=True)
    try:
        with os.fdopen(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o666 if mode is None else 0o600),
                       "wb") as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
        if mode is not None:
            os.chmod(part, mode)
        if old is None:
            try:
                os.link(part, target)  # unlike a rename, never replaces a file
            except FileExistsError:
                return False
        elif read(target) != old:
            return False
        else:
            os.replace(part, target)
        return True
    finally:
        part.unlink(missing_ok=True)


def show_headings(document):
    """Qt draws a heading that begins with a link, as every topic does, like ordinary text."""
    cursor, block = QTextCursor(document), document.begin()
    while block.isValid():
        if level := block.blockFormat().headingLevel():
            heading = QTextCharFormat()
            heading.setFontWeight(QFont.Bold)
            heading.setProperty(QTextFormat.FontSizeAdjustment, 4 - level)  # as Qt sizes the others
            cursor.setPosition(block.position())
            cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            cursor.mergeCharFormat(heading)
        block = block.next()


def reason(error):
    return getattr(error, "strerror", None) or str(error)


def transcript_page(lesson, viewer):
    """The lesson as a document for this viewer; an empty one without a lesson."""
    # Filled before it is shown: a long lesson is then laid out once, not at every step.
    page = QTextDocument(viewer)
    page.setDefaultFont(viewer.font())
    if lesson:
        try:
            page.setMarkdown(lessons.transcript(vault.read(lesson.path), lesson.id), MARKDOWN)
            show_headings(page)
            theme.dress(page)
        except OSError as error:
            page.setPlainText(f"The transcript cannot be shown: {reason(error)}.")
    return page


class Editor(QWidget):
    saved = Signal(object)  # Path: the file there now holds the text
    closed = Signal()
    link = Signal(QUrl)  # a time or link was clicked in the transcript

    def __init__(self, ask):
        """ask(question, answers) returns the chosen answer."""
        super().__init__()
        self.ask, self.asking = ask, False
        self.planner = None  # the tab that gets the tasks which are moved from here
        self.path = self.page = None  # page: the transcript's document
        self.disk = None  # the file's bytes when last read or written
        self.form, self.notice = Form(b""), ""
        self.touched = False  # edited or saved here since it was opened or left
        self.given_up, self.held = set(), False  # texts replaced here; one that undo brings back is held

        self.text = LiveText()
        self.seen = ""  # the text at the last signal; a new look alone also makes the signal textChanged
        self.text.installEventFilter(self)
        column = QWidget()
        QHBoxLayout(column).addWidget(self.text)
        self.transcript = QTextBrowser()
        self._size()
        self.transcript.document().setDocumentMargin(12)
        self.transcript.setOpenLinks(False)
        self.transcript.anchorClicked.connect(self.link)
        self.find = QLineEdit(placeholderText="Find in the transcript (Enter: next)", clearButtonEnabled=True)
        self.find.textChanged.connect(lambda: self._find(again=False))
        self.find.returnPressed.connect(lambda: self._find(again=True))
        self.beside = QWidget()
        side = QVBoxLayout(self.beside)
        side.addWidget(self.find)
        side.addWidget(self.transcript)
        split = QSplitter(childrenCollapsible=False)
        split.addWidget(column)
        split.addWidget(self.beside)
        split.setSizes([600, 500])

        self.state = QLabel(textFormat=Qt.PlainText, wordWrap=True)
        self.state.setMinimumWidth(1)  # a long name must not widen the window
        self.save_button, self.done_button = PixelButton("Save", "a"), PixelButton("Done")
        self.save_button.clicked.connect(lambda: self.save())
        self.done_button.clicked.connect(lambda: self._done())
        line = QHBoxLayout()
        line.addWidget(self.state, 1)
        self.symbol_button, symbol_menu = PixelButton("Symbol"), QMenu(self)
        self.symbol_button.setToolTip("Put a symbol where the cursor is")
        symbol_menu.aboutToShow.connect(lambda: self._fill_symbols(symbol_menu))
        self.symbol_button.setMenu(symbol_menu)
        self.style_button, style_menu = PixelButton("Style"), QMenu(self)
        self.style_button.setToolTip("Bold, italic, marked or in color: the chosen text, or the word at the cursor")
        style_menu.aboutToShow.connect(lambda: film.fill_styles(style_menu, self.restyle))
        self.style_button.setMenu(style_menu)
        self.journal_button, journal_menu = PixelButton("Journal"), QMenu(self)
        self.journal_button.setToolTip("Bullet journal: tasks, events and notes with their bullets; move open tasks to the planner; logs")
        journal_menu.aboutToShow.connect(lambda: self.fill_journal(journal_menu))
        self.journal_button.setMenu(journal_menu)
        line.addWidget(self.journal_button)
        line.addWidget(self.style_button)
        line.addWidget(self.symbol_button)
        line.addWidget(self.save_button)
        line.addWidget(self.done_button)
        layout = QVBoxLayout(self)
        layout.addWidget(split, 1)
        layout.addLayout(line)

        self.timer = QTimer(self, singleShot=True, interval=2000)
        self.timer.timeout.connect(self._autosave)
        self.text.textChanged.connect(self._edited)
        for key, action in ((QKeySequence.Save, self.save), (QKeySequence.Find, self._open_find),
                            (Qt.Key_F11, self._full_screen), (Qt.Key_Escape, self._escape)):
            QShortcut(QKeySequence(key), self, context=Qt.WidgetWithChildrenShortcut).activated.connect(action)
        for kind, key in styles.KEYS.items():
            QShortcut(QKeySequence(key), self.text, context=Qt.WidgetShortcut).activated.connect(lambda kind=kind: self.restyle(kind))
        for sign, key in journal.KEYS.items():
            QShortcut(QKeySequence(key), self.text, context=Qt.WidgetShortcut).activated.connect(lambda sign=sign: self.set_bullet(sign))
        self._typed()

    def open(self, path, lesson, draft=None):
        """Show a note, or a draft that becomes a file at path when saved. Call leave() first."""
        self.path, self.disk, self.notice = Path(path), None, ""
        problem = text = ""
        try:
            if draft is None:
                self.disk = self.path.read_bytes()
            data = self.disk if draft is None else draft.encode()
            self.form = Form(data)
            self.form.check(data)
            text = self.form.text
        except (OSError, ValueError) as error:
            problem = f"Cannot be edited: {reason(error)}."
            text = (self.disk or b"").decode("utf-8", errors="replace")
        self.text.setReadOnly(bool(problem))
        self.save_button.setEnabled(not problem)
        self.symbol_button.setEnabled(not problem)
        self.style_button.setEnabled(not problem)
        self.journal_button.setEnabled(not problem)
        self.text.setPlainText(text)
        self.text.peek = False
        self.touched, self.held = False, False
        self.given_up.clear()
        if problem:
            self.notice = problem
        elif draft and "\n\n\n\n" in text:  # the empty lines left for writing
            line = text[:text.index("\n\n\n\n")].count("\n") + 2
            self.text.setTextCursor(QTextCursor(self.text.document().findBlockByNumber(line)))
        self._typed()
        self._show_transcript(lesson)
        self.text.setFocus()

    def save(self):
        """Write the text, asking if the file changed elsewhere. True once the file and the text agree."""
        if self.path is None or self.text.isReadOnly() or self.asking:
            return False
        QGuiApplication.inputMethod().commit()  # a Korean syllable still being composed
        try:
            return self._store(ask=True)
        except (OSError, ValueError) as error:
            self._say(f"Not saved: {reason(error)}.")
            return False

    def leave(self):
        """True when it is safe to close; saves or asks if needed. Call it only to close or to open another."""
        if self.asking:
            return False
        QGuiApplication.inputMethod().commit()
        if not self.touched:
            return True
        if self.disk is None:
            safe = not self._unsaved() or self._save_or_discard(f"Save your changes to “{self.path.name}”?")
        else:
            safe = self._leave_file()
        if safe:
            self.touched = False
        return safe

    def _leave_file(self):
        try:
            if read(self.path) is None:
                self._say(DELETED)
                question = f"“{self.path.name}” was deleted elsewhere. Save writes it again."
            elif self.held:
                question = (f"Undo brought back a text you had replaced in “{self.path.name}”. "
                            "Save keeps it. Discard leaves the file as it is.")
            elif not self._unsaved():
                return True  # also if another program changed the file since: its text stays there
            else:
                return self._store(ask=True)
        except (OSError, ValueError) as error:
            self._say(f"Not saved: {reason(error)}.")
            question = f"“{self.path.name}” could not be saved: {reason(error)}. Try to save it again?"
        return self._save_or_discard(question)

    def _save_or_discard(self, question):
        answer = self._ask(question, ["Save", "Discard", "Cancel"])
        if answer == "Save":
            return self.save()
        if answer == "Discard":
            self.notice = ""
            if self._unsaved():
                self._replace_text(self.form.text)
            return True
        return False

    # Saving
    def _unsaved(self):
        return not self.text.isReadOnly() and shown(self.text.document()) != self.form.text

    def _typed(self):
        """The text or what is known of its file changed."""
        unsaved = self._unsaved()
        self.held = unsaved and (self.held or shown(self.text.document()) in self.given_up)
        if unsaved and self.disk is not None and not self.asking and not self.held:
            self.timer.start()
        else:
            self.timer.stop()
        name = self.path.name if self.path else ""
        new = self.disk is None and not self.text.isReadOnly()
        state = "Not saved yet" if unsaved or new else "Saved"
        if self.held:
            state = "Not saved: undo brought back a text you had replaced. Save keeps it, Done asks."
        self.state.setText(f"{name}: {self.notice or state}")

    def _edited(self):
        text = shown(self.text.document())
        if text == self.seen:
            return
        self.seen = text
        self.touched = True
        self._typed()

    def _say(self, notice):
        self.notice = notice
        self._typed()
        self.timer.stop()  # try again after more typing, not over and over

    def _ask(self, question, answers):
        """Ask, with nothing saved or asked meanwhile."""
        self.asking = True
        self.timer.stop()
        try:
            return self.ask(question, answers)
        finally:
            self.asking = False
            self._typed()

    def _autosave(self):
        if self._unsaved() and self.disk is not None and not self.asking and not self.held:
            try:
                self._store(ask=False)
            except (OSError, ValueError) as error:
                self._say(f"Not saved: {reason(error)}.")

    def _store(self, ask):
        """Make file and text agree. False if that needs an answer, or it was Cancel; raises what goes wrong."""
        known = self.disk
        while True:
            there = read(self.path)
            data = self.form.data(shown(self.text.document()))
            if there is None and not ask:
                self._say(DELETED)
                return False
            if there not in (None, known, data):
                self._say("Not saved: the file was changed elsewhere. Save asks which text to keep.")
                if not ask:
                    return False
                answer = self._ask(
                    f"“{self.path.name}” was changed elsewhere.\n\n“Keep mine” replaces it with your text. "
                    "“Load the other” replaces your text here.", ["Keep mine", "Load the other", "Cancel"])
                if answer == "Load the other":
                    other = Form(there)
                    other.check(there)
                    self._replace_text(other.text)
                    data = there
                elif answer == "Keep mine":
                    known = there
                    continue  # it may have changed again while the question was open
                else:
                    return False
            elif there != data and not write(self.path, data, there):
                continue
            break
        self.disk, self.form, self.notice = data, Form(data), ""
        self.form.text = shown(self.text.document())
        self.touched = True
        self.given_up.discard(self.form.text)
        self._typed()
        self.saved.emit(self.path)
        return True

    def _replace_text(self, text):
        """Unlike setPlainText, this can be undone."""
        self.given_up.add(shown(self.text.document()))
        cursor = QTextCursor(self.text.document())
        cursor.select(QTextCursor.Document)
        cursor.insertText(text)
        self.text.moveCursor(QTextCursor.Start)

    def _fill_symbols(self, menu):
        def add(part, label, name):
            part.addAction(theme.symbol(name), label, lambda: self.insert_symbol(name)).setIconVisibleInMenu(True)
        menu.clear()
        symbols.fill(menu, theme.symbol, add)

    def insert_symbol(self, name):
        if not self.text.isReadOnly():
            self.text.insertPlainText(symbols.embed(name))
            self.text.setFocus()

    def restyle(self, kind):
        self.text.restyle(kind)
        self.text.setFocus()

    # The bullet journal
    def _is_page(self):
        """Whether this is the file of a page of the planner, which has its own places for tasks."""
        return re.search(r"^## (?:Grid|To do)[ \t]*$", self.text.toPlainText(), re.MULTILINE) is not None and self.path.parent.parent.name == "Planner"

    def set_bullet(self, sign):
        self.text.rewrite(lambda line: journal.with_sign(line, sign))
        self.text.setFocus()

    def fill_journal(self, menu):
        menu.clear()
        if self._is_page():
            journal.fill(menu, lambda name: QIcon(theme.bullet(name)), self.set_bullet)
            return
        journal.fill(menu, lambda name: QIcon(theme.bullet(name)), self.set_bullet, theme.symbol,
                     lambda symbol: self.text.rewrite(lambda line: journal.with_mark(line, symbol)))
        if not self.planner:
            return
        menu.addSection("Open tasks in the chosen lines")
        count, today = len(self._tasks()), self.planner.today()
        what = f"{count} task{'' if count == 1 else 's'}"
        menu.addAction(f"Move {what} to today's planner", lambda: self.move_tasks(today)).setEnabled(bool(count))
        menu.addAction(f"Schedule {what} in the planner…", self.schedule).setEnabled(bool(count))
        menu.addSection("Logs")
        for label, make in ((f"Daily log: {today:%A}", journal.daily), (f"Monthly log: {today:%B}", journal.monthly), ("Future log: six months", journal.future)):
            menu.addAction(label, lambda make=make: self.insert_log(make(today)))

    def _tasks(self):
        """The texts of the open tasks in the chosen lines."""
        found = [x.text() for x in self.text._chosen_lines()]
        return [journal.text_of(x).strip() for x in found if journal.sign_of(x) == " " and journal.text_of(x).strip()]

    def schedule(self):
        if day := self.planner.pick(self.planner.today()):
            self.move_tasks(day, "<")

    def move_tasks(self, day, sign=">"):
        """Copy the open tasks of the chosen lines to a page of the planner; here they get the bullet that says so."""
        QGuiApplication.inputMethod().commit()
        tasks = self._tasks()
        if not tasks or self.text.isReadOnly():
            return
        try:
            self.planner.receive(day, tasks)
        except (OSError, ValueError) as error:
            self.state.setText(f"Nothing was moved to the planner: {reason(error)}.")
            return
        self.text.rewrite(lambda line: journal.with_sign(line, sign) if journal.sign_of(line) == " " and journal.text_of(line).strip() else line)
        if self.disk is not None:
            self._autosave()
        self.state.setText(f"{len(tasks)} task{'' if len(tasks) == 1 else 's'} put on the planner's page of {day.isoformat()}.")
        self.text.setFocus()

    def insert_log(self, text):
        """Write a log below the line of the cursor, with an empty line before and after it."""
        cursor = self.text.textCursor()
        cursor.movePosition(QTextCursor.EndOfBlock)
        block = cursor.block()
        above = "" if not block.text().strip() and (not block.previous().isValid() or not block.previous().text().strip()) else (
            "\n" if not block.text().strip() else "\n\n")
        below = "\n" if block.next().isValid() and block.next().text().strip() else ""
        cursor.insertText(above + text + below)
        cursor.movePosition(QTextCursor.Left, QTextCursor.MoveAnchor, len(below))
        self.text.setTextCursor(cursor)
        self.text.setFocus()

    def _size(self):
        self.text.setMaximumWidth(max(theme.scaled(760), 760))
        self.transcript.setFont(theme.text_font())

    def retheme(self):
        """Take the look that theme.apply() has set."""
        self._size()
        self.text.retheme()
        if self.page:
            self.page.setDefaultFont(self.transcript.font())
            theme.dress(self.page, links=True)

    # Transcript
    def _show_transcript(self, lesson):
        self.find.clear()
        self.find.hide()
        self.beside.setVisible(lesson is not None)
        old, self.page = self.page, transcript_page(lesson, self.transcript)
        self.transcript.setDocument(self.page)
        if old:
            old.deleteLater()

    def _open_find(self):
        if self.beside.isVisibleTo(self):
            self.find.show()
            self.find.setFocus()
            self.find.selectAll()

    def _find(self, again):
        cursor = self.transcript.textCursor()
        if not again:
            cursor.setPosition(cursor.selectionStart())  # the same place while the word is typed
        document, words = self.transcript.document(), self.find.text()
        found = document.find(words, cursor)
        if found.isNull():
            found = document.find(words)
        if found.isNull():
            cursor.clearSelection()
        self.transcript.setTextCursor(cursor if found.isNull() else found)

    # Keys
    def eventFilter(self, _watched, event):
        """Shift+Enter would put a character in the file that other programs do not take for a line end."""
        if event.type() == QEvent.KeyPress and event.matches(QKeySequence.InsertLineSeparator):
            if not self.text.isReadOnly():
                self.text.insertPlainText("\n")
            return True
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Return, Qt.Key_Enter) and not event.modifiers() & ~Qt.KeypadModifier:
            return bool(self.path) and not self._is_page() and self.text.go_on()
        return False

    def _escape(self):
        if self.find.isVisibleTo(self):
            self.find.hide()
            self.text.setFocus()
        else:
            self._done()

    def _done(self):
        if self.leave():
            if self.window().isFullScreen():
                self._full_screen()
            self.closed.emit()

    def _full_screen(self):
        window = self.window()
        window.setWindowState(window.windowState() ^ Qt.WindowFullScreen)
