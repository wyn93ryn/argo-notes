"""Argo's app tests: uv run pytest -c /dev/null --rootdir . -p no:cacheprovider -q app/tests"""
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "app"), str(REPO / "scripts")]
os.environ["QT_QPA_PLATFORM"] = "offscreen"
CONFIG = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
POSIX = pytest.mark.skipif(sys.platform == "win32", reason="uses a shell script or rights that Windows does not have")
os.environ["XDG_CONFIG_HOME"] = CONFIG.name  # where the app remembers which folders are open
for token in ("XDG_ACTIVATION_TOKEN", "DESKTOP_STARTUP_ID"):  # of the terminal the tests run in
    os.environ.pop(token, None)

if sys.platform == "win32":  # as on the other systems, a test writes the line ends that it says
    write_text = Path.write_text
    Path.write_text = lambda self, data, encoding="utf-8", errors=None, newline="\n": write_text(self, data, encoding, errors, newline)
    read_text = Path.read_text
    Path.read_text = lambda self, encoding="utf-8", errors=None, newline=None: read_text(self, encoding, errors, newline)

FOLDERS = ("wiki", "notes", "raw", "cards", "review", "decisions", "text")

if not sys.platform.startswith("linux"):  # settings are not in files there, and the user's own must stay as they are
    from PySide6 import QtCore

    class Settings(QtCore.QSettings):
        def __init__(self, *_names):
            super().__init__(str(Path(CONFIG.name) / "argo-notes.ini"), QtCore.QSettings.IniFormat)
    QtCore.QSettings = Settings

# As korean-lesson-stt's to_md writes it.
LESSON = """---
title: "파이썬 1강"
type: transcript
url: "https://www.youtube.com/watch?v=abcdefghijk"
channel: "코딩 채널"
playlist: "Python"
retrieved: 2026-12-27
---

# 파이썬 1강

YouTube 강의를 자동으로 받아쓴 글이라 틀린 곳이 있을 수 있습니다.

## 0:00:00

**0:00:00** 안녕하세요. 오늘은 변수를 배웁니다.

## References

- [파이썬 1강](https://www.youtube.com/watch?v=abcdefghijk)
"""


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    yield app
    app.clipboard().clear()  # what Python put there must not outlive Python: it would crash at the end


def wait_until(condition, milliseconds=2000):
    """Process Qt events until the condition holds or the time is up; says whether it holds."""
    from PySide6.QtCore import QCoreApplication
    end = time.monotonic() + milliseconds / 1000
    while not condition() and time.monotonic() < end:
        QCoreApplication.processEvents()
        time.sleep(0.005)
    return bool(condition())


def wait(milliseconds):
    """Process Qt events for this long."""
    wait_until(lambda: False, milliseconds)


@pytest.fixture
def lesson_folder(tmp_path):
    where = tmp_path / "Korean Lessons"
    (where / "Python").mkdir(parents=True)
    (where / "Python" / "파이썬 1강.md").write_text(LESSON, encoding="utf-8")
    return where


@pytest.fixture
def answers():
    """What the user will answer, in order. A question that was not expected fails the test, and so does
    an answer that was never asked for."""
    class Answers(list):
        unexpected = ()

        def ask(self, question, choices):
            if not self or self[0] not in choices:
                self.unexpected += (question,)
                raise AssertionError(f"Asked {question!r} with {choices}; answers left: {list(self)}")
            return self.pop(0)

    given = Answers()
    yield given
    assert not given.unexpected and not given


@pytest.fixture
def editor(qapp, answers):
    from notebook.editor import Editor
    from PySide6.QtTest import QTest
    widget = Editor(answers.ask)
    widget.resize(1100, 700)
    widget.show()
    widget.activateWindow()
    QTest.qWaitForWindowActive(widget)  # keys only reach the active window
    yield widget
    widget.close()
    widget.deleteLater()


@pytest.fixture
def vault_root(tmp_path):
    """An empty vault."""
    root = tmp_path / "vault"
    for name in FOLDERS:
        (root / name).mkdir(parents=True)
    (root / "assets").symlink_to(REPO / "assets")
    return root


@pytest.fixture
def window(qapp, answers, vault_root, lesson_folder, monkeypatch):
    """Argo with an empty vault and one lesson."""
    import argo_notes
    from PySide6.QtCore import QEvent, QSettings
    from tabs import common
    monkeypatch.setattr(common, "ROOT", vault_root)
    monkeypatch.setenv("ARGO_LESSONS", str(lesson_folder))
    monkeypatch.setattr(shutil, "which", lambda name: pytest.fail(f"looked for {name}"))
    QSettings("argo-notes", "argo-notes").clear()
    widget = argo_notes.Window()
    widget.editor.ask = answers.ask
    yield widget
    widget.editor.touched = False
    widget.close()
    widget.deleteLater()
    # Without this it stays until the last test, and every change of the look is made to all windows so far.
    qapp.sendPostedEvents(None, QEvent.DeferredDelete)


@pytest.fixture
def opened(monkeypatch):
    """The addresses sent to the browser."""
    from PySide6.QtGui import QDesktopServices
    urls = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: urls.append(url.toString()))
    return urls


@pytest.fixture
def system(qapp, monkeypatch):
    """Set the system to light or dark. The display of these tests has no such setting, so its signal is sent."""
    from look import theme
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    def switch(dark):
        monkeypatch.setattr(theme, "is_dark", lambda: dark)
        QApplication.styleHints().colorSchemeChanged.emit(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    yield switch
    monkeypatch.undo()
    theme.apply()


@pytest.fixture
def view(window, vault_root, monkeypatch):
    """The planner on DAY, at 14:20."""
    from datetime import datetime

    from planner import panel
    from sheets import DAY
    monkeypatch.setattr(panel.Planner, "now", lambda self: datetime(2026, 12, 30, 14, 20))
    view = window.planner
    view.day = DAY
    view.load()
    window.show()
    window.tabs.setCurrentWidget(view)
    view.paper.setFocus()
    return view


@pytest.fixture
def paper(view):
    return view.paper


@pytest.fixture
def right_click(paper, monkeypatch):
    from planner import sheet
    from PySide6.QtGui import QContextMenuEvent
    from PySide6.QtWidgets import QApplication
    from sheets import entries, middle

    def click(at, choice=None):
        seen = []

        def show(menu, _place):
            seen.extend(x for x, action in entries(menu).items() if action.isEnabled())
            if choice:
                entries(menu)[choice].trigger()
            menu.deleteLater()
        monkeypatch.setattr(sheet, "show", show)
        place = middle(paper, at)
        QApplication.sendEvent(paper.viewport(), QContextMenuEvent(QContextMenuEvent.Mouse, place, paper.viewport().mapToGlobal(place)))
        return seen
    return click


@pytest.fixture
def first_look(qapp):
    """The look is the first one again after the test."""
    from look import looks, theme
    yield
    theme.apply(looks.Look())
