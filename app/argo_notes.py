"""Argo Notes: the desktop app for this vault. Usage: uv run app/argo_notes.py [argo-notes:// address]

What each folder beside this file holds is said in its __init__.py. Window is put together from the parts in tabs/.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import json
import os

import address
import vault
from about import About
from library import lessons
from look import looks, theme
from look.pixels import PixelButton, PixelChoice, PixelTabs
from planner import model
from PySide6.QtCore import (
    QEvent,
    QEventLoop,
    QObject,
    QSettings,
    Qt,
    QTimer,
    QUrl,
    Signal,
)
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)
from tabs import common
from tabs.adding import AddingTab
from tabs.claude import ClaudeTab
from tabs.common import button, inside, open_web
from tabs.files import Files
from tabs.health import HealthTab
from tabs.krr import KrrTab
from tabs.lessons import Lessons
from tabs.library import LibraryTab
from tabs.notebook import NotebookTab
from tabs.planner import PlannerTab
from tabs.review import ReviewTab
from tabs.settings import SettingsTab
from tabs.trees import Trees
from timer.bar import TimerBar


class Addresses(QObject):
    """On macOS an argo-notes:// address comes as an event soon after the start, not as an argument."""

    came = Signal(str)

    def eventFilter(self, _object, event):
        if event.type() == QEvent.FileOpen:
            self.came.emit(event.url().toString(QUrl.FullyEncoded))
            return True
        return False

    def first(self, milliseconds=500):
        """The address that this start is for, or nothing."""
        found, loop = [], QEventLoop()
        self.came.connect(found.append)
        self.came.connect(loop.quit)
        QTimer.singleShot(milliseconds, loop.quit)
        loop.exec()
        self.came.disconnect()
        return next(iter(found), "")


def prepare():
    """What differs between systems, before anything starts."""
    os.environ.setdefault("PYTHONUTF8", "1")  # for the scripts Argo starts
    if sys.platform == "darwin":  # an app opened from the Dock does not know where Homebrew puts programs
        os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", ""), "/opt/homebrew/bin", "/usr/local/bin"])
    elif sys.platform == "win32":  # or the taskbar would show Python's picture
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("argo-notes")


class Window(LibraryTab, Trees, NotebookTab, Files, KrrTab, Lessons, PlannerTab, AddingTab, ReviewTab, HealthTab, ClaudeTab, SettingsTab, QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = QSettings("argo-notes", "argo-notes")  # only how things are shown
        self.take_old_name()
        theme.apply(looks.Look.read(self.remembered("look")))
        self.shown = theme.state()
        QApplication.styleHints().colorSchemeChanged.connect(self.retheme)
        theme.desktop().changed.connect(self.retheme)
        self.setWindowTitle("Argo Notes")
        self.setWindowIcon(QIcon(str(common.ROOT / "assets/pixel/logo.svg")))
        self.resize(1100, 750)
        self.page, self.sources, self.current_card, self.process = None, {}, None, None
        self.new_page, self.page_text = None, ""
        self.then = None  # what is done with Claude's answer, if not the Claude tab shows it
        self.reader = None  # the process that reads a scanned source
        self.lesson = self.transcript = None  # the lesson shown in the Library, and its document
        self.draft = None  # the lesson id of a new note in the editor
        self.listener = None
        self.words_read = {}  # file -> (its time, the words of each sentence)
        self.claude_buttons = []
        self.outcomes = {}  # what each rating would do to the card shown
        self.listening = self.checking = None  # while lessons are read, and while the vault is checked
        self.checked, self.found = None, (0, 0)  # the state of the files at the last check, and its errors and warnings
        self.queue, self.copied, self.refused = [], [], []  # files still to add, and what became of the others
        self.setAcceptDrops(True)
        # Not at once: a question box that closes makes the window active before it has given its answer.
        self.activated = QTimer(self, singleShot=True, interval=0)
        self.activated.timeout.connect(self.update_list)
        self.tabs = PixelTabs()
        self.library, self.notebook, self.adding = self.library_tab(), self.notebook_tab(), self.add_tab()
        self.planner, self.krr, self.claude_page = self.planner_tab(), self.krr_tab(), self.claude_tab()
        self.editor.planner = self.planner
        self.review_page = self.review_tab()
        for page, label in ((self.library, "Library"), (self.notebook, "Notebook"),
                            (self.planner, "Planner"), (self.krr, "KRR"), (self.adding, "Add"),
                            (self.review_page, "Review"), (self.health_tab(), "Health"), (self.claude_page, "Claude"),
                            (self.settings_tab(), "Settings")):
            self.tabs.addTab(page, label)
        self.tabs.setTabToolTip(self.tabs.indexOf(self.krr), "Knowledge Representation & Reasoning: the core of a text, in six ways")
        self.tabs.setTabToolTip(self.tabs.indexOf(self.adding), "Add a source to the Library")
        self.about_button = button("About", self.show_about)
        self.tabs.setCornerWidget(self.about_button)
        self.timer = TimerBar(self.remembered("timer"), lambda kept: self.remember("timer", kept))
        whole = QWidget()
        layout = QVBoxLayout(whole)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.tabs, 1)
        layout.addWidget(self.timer)
        self.setCentralWidget(whole)
        self.refresh()
        self.tabs.currentChanged.connect(self.tab_changed)
        self.show_buttons()

    def show_about(self):
        box = About(self, theme.symbol("mascot").pixmap(128, 128), lambda url: open_web(QUrl(url)))
        box.exec()
        box.deleteLater()

    def tab_changed(self):
        """The planner and the Notebook may have the same file open: each saves before the other shows it."""
        if self.tabs.currentWidget() is self.planner:
            folder = common.ROOT / model.FOLDER
            if self.editing() and self.note.is_relative_to(folder):
                if not self.editor.leave():
                    self.tabs.setCurrentWidget(self.notebook)
                    return
                self.show_again()
            self.planner.reload()
        elif self.planner.dirty and not self.planner.leave():
            self.tabs.setCurrentWidget(self.planner)
            return
        elif (self.tabs.currentWidget() is self.notebook and self.note and not self.editing()
                and self.note.is_relative_to(common.ROOT / model.FOLDER)):
            self.show_again()
        self.activated.start()

    def remembered(self, name):
        """A dictionary kept in the settings; empty if it cannot be read."""
        try:
            kept = json.loads(self.settings.value(name, "{}", str))
        except ValueError:
            kept = {}
        return kept if isinstance(kept, dict) else {}

    def remember(self, name, kept):
        self.settings.setValue(name, json.dumps(kept, ensure_ascii=False))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.ActivationChange and self.isActiveWindow():
            self.activated.start()
        elif event.type() == QEvent.WindowStateChange:  # only the note fills the screen
            around = not (self.isFullScreen() and self.tabs.currentWidget() is self.notebook)
            for widget in (self.tabs.tabBar(), self.about_button, self.timer, self.notes_side, self.notes_head):
                widget.setVisible(around)

    def update_list(self):
        """List what other programs or the Notebook wrote meanwhile. The selections, places and pages shown stay."""
        if QApplication.activeModalWidget():
            return
        try:
            self.list_pages(again=True)
            if (self.page and self.page.is_relative_to(common.ROOT) and self.page.relative_to(common.ROOT).parts[0] in ("notes", "wiki")
                    and (text := vault.read(self.page)) != self.page_text):
                self.show_page(text)
        except OSError:  # such as a file removed just now; the next time will do
            pass
        self.update_notes()
        if self.tabs.currentWidget() is self.planner:
            self.planner.reload()
        elif self.tabs.currentWidget() is self.krr:
            self.follow_source()
        elif self.tabs.currentWidget() is not self.notebook:
            self.check()

    def retheme(self):
        """Take the look that was chosen, also when the system went from light to dark or back."""
        theme.apply()
        if self.shown == theme.state():
            return
        self.shown = theme.state()
        self.mascot.setPixmap(theme.symbol("mascot").pixmap(128, 128))
        self.show_claude()
        for widget in (self.sort_button, self.notes_sort):
            self.show_sorting(widget)
        self.tree.redraw()
        self.notes_tree.redraw()
        for number in range(self.deck.count()):
            self.deck.setItemIcon(number, theme.symbol(self.deck.itemData(number) or "star"))
        for viewer in (self.viewer, self.note_view, self.sample):
            viewer.setFont(theme.text_font())
            theme.dress(viewer.document(), links=True)
        theme.pictures(self.report.document())
        self.editor.retheme()
        self.planner.dress()
        self.krr.dress()
        self.timer.dress()
        self.show_look()
        for widget in self.findChildren(QWidget):
            if isinstance(widget, (PixelButton, PixelChoice)):
                widget.retheme()
            widget.update()
        self.tabs.retheme()  # last, as the button beside them has a new width

    def show_buttons(self):
        """What can be done with the page, lesson or note shown, and with the notes selected."""
        for name, widget in self.modes.items():
            widget.setChecked(name == self.mode)
            widget.color = "b" if name == self.mode else "w"
            widget.update()
        count = len(self.to_send())
        self.send_button.setEnabled(bool(count))
        self.send_button.setText("Send to Library" if not count else "Send note to Library" if count == 1
                                 else f"Send {count} notes to Library")
        self.summarize_note.setEnabled(bool(self.note) and not self.claude_works() and not self.reads())
        note = self.page and Path(os.path.normpath(self.page)).is_relative_to(common.ROOT / "notes")
        label = "Edit note"
        if self.lesson:
            label = "Open its note" if self.lesson.id in lessons.written(common.ROOT) else "Write a note"
        self.write_button.setText(label)
        self.viewer.editable = bool(note and not self.lesson)
        self.write_button.setEnabled(bool(note or self.lesson))
        self.summarize_button.setEnabled(not self.lesson and not self.claude_works() and not self.reads())

    def tell(self, text):
        """Explain something in a line, or clear that line. It is said in the Notebook if that is open."""
        here = self.notes_notice if text and self.tabs.currentWidget() is self.notebook else self.notice
        for notice in (self.notice, self.notes_notice):
            notice.setText(text if notice is here else "")
            notice.setVisible(bool(text) and notice is here)
        if text and here is self.notice:
            self.tabs.setCurrentWidget(self.library)

    def come_forward(self, token):
        """Raise the window. Wayland allows that only with a token from the program the user was in."""
        if token:
            os.environ["XDG_ACTIVATION_TOKEN"] = token  # where Qt looks for it
        try:
            self.setWindowState(self.windowState() & ~Qt.WindowMinimized)
            self.show()
            self.raise_()
            self.activateWindow()
        finally:
            if token:  # it is good for once, and must not reach the programs Argo starts
                os.environ.pop("XDG_ACTIVATION_TOKEN", None)

    def go(self, url, token=""):
        """Come to the front and open an argo-notes:// address. Any web page can send one."""
        self.come_forward(token)
        if not url:
            return
        if QApplication.activeModalWidget():
            self.tell("An address was not opened, because a question was open. Try again.")
            return
        kind, value = address.parse(url) or (None, url)
        if kind == "new":
            note = lessons.written(common.ROOT).get(value)
            if note and not inside(note, "notes"):
                self.tell(f"“{note.name}” leads outside the vault, so its address is not opened.")
            else:
                self.write_note(value)
        elif kind == "open":
            self.open_file(value)
        else:
            self.tell(f"Argo cannot open this address: {value[:200]}")

    def open_file(self, file):
        path, folder = common.ROOT / file, file.partition("/")[0]
        if not inside(path, folder):
            self.tell(f"“{file}” leads outside the vault, so it is not opened.")
        elif not os.path.isfile(path):  # unlike Path.is_file, takes names that are too long
            self.tell(f"There is no file “{file}”.")
        elif folder == "notes":
            self.edit(path)
        else:
            self.show_library()
            self.open_page(file)

    def choose(self, question, answers):
        """Ask in a box with these answers as buttons. Closing it means "Cancel"."""
        box = QMessageBox(QMessageBox.Question, "Argo Notes", question, parent=self)
        box.setTextFormat(Qt.PlainText)
        box.setIconPixmap(theme.symbol("mascot").pixmap(64, 64))
        buttons = {answer: PixelButton(answer) for answer in answers}
        for widget in buttons.values():
            box.addButton(widget, QMessageBox.ActionRole)
        # Also for Enter: a box that appears while the user types must change nothing.
        box.setDefaultButton(buttons["Cancel"])
        box.setEscapeButton(buttons["Cancel"])
        box.exec()
        chosen = next((answer for answer in answers if buttons[answer] is box.clickedButton()), "Cancel")
        box.deleteLater()
        return chosen

    def closeEvent(self, event):
        if not self.editor.leave() or not self.planner.leave():
            event.ignore()
            return
        self.stop()
        self.timer.stop()
        self.queue = []
        for work in (self.listening, self.checking):
            if work:
                work.requestInterruption()
                work.wait()
        self.listening = self.checking = None
        if self.reader:
            self.reader.blockSignals(True)
            common.end(self.reader)
            self.reader.waitForFinished(5000)  # it clears its temporary files
        if self.listener:
            self.listener.close()
        super().closeEvent(event)


def main():
    prepare()
    token = address.launch_token()
    app = QApplication(sys.argv)
    app.setApplicationName("Argo Notes")
    app.setDesktopFileName("argo-notes")
    url = next(iter(app.arguments()[1:]), "")
    if sys.platform == "darwin":  # only there, as it sees every event
        addresses = Addresses()
        app.installEventFilter(addresses)
        url = url or addresses.first()
    if address.hand_over(address.NAME, url, token):
        return
    listener = address.Listener(address.NAME)
    if not listener.listening:  # another Argo started just now
        if not address.hand_over(address.NAME, url, token):
            QMessageBox.warning(None, "Argo Notes", "Argo Notes seems to be open already, but it does not answer. "
                                                    "Close it, then try again.")
        return
    window = Window()
    window.listener = listener
    listener.received.connect(window.go)
    if sys.platform == "darwin":
        addresses.came.connect(window.go, Qt.QueuedConnection)  # a receiver may open a dialog
    if url:
        QTimer.singleShot(0, lambda: window.go(url))
    else:
        window.open_page("wiki/littles-law.md")
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
