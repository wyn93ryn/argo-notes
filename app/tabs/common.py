"""What the parts of the window share: the vault, buttons and icons, and slow work beside the window."""
import os
import sys
from pathlib import Path

from look.pixels import PixelButton
from PySide6.QtCore import QThread, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

ROOT = Path(__file__).resolve().parents[2]  # the vault


def button(text, action, color="w"):
    widget = PixelButton(text, color)
    widget.clicked.connect(lambda: action())
    return widget


def column(*widgets):
    box = QWidget()
    layout = QVBoxLayout(box)
    for item in widgets:
        if isinstance(item, list):
            row = QHBoxLayout()
            for widget in item:
                row.addWidget(widget)
            layout.addLayout(row)
        else:
            layout.addWidget(item)
    return box


def same_file(one, other):
    return os.path.realpath(one) == os.path.realpath(other)


def inside(path, folder):
    """Whether this path is in the vault's folder, also after following links."""
    return Path(os.path.realpath(path)).is_relative_to(os.path.realpath(ROOT / folder))


def open_web(url):
    if url.scheme() in ("http", "https"):
        QDesktopServices.openUrl(url)


class Work(QThread):
    """Something slow, beside the window. done: its result, or the error."""
    done = Signal(object)

    def __init__(self, parent, action):
        """action(go_on) stops early when go_on() says no."""
        super().__init__(parent)
        self.action = action

    def run(self):
        try:
            found = self.action(lambda: not self.isInterruptionRequested())
        except Exception as error:  # noqa: BLE001 - the window says what went wrong
            found = error
        if not self.isInterruptionRequested():
            self.done.emit(found)


def end(process):
    """Ask a program to stop. Windows cannot ask one without a window, so there it is ended at once."""
    if sys.platform == "win32":
        process.kill()
    else:
        process.terminate()


def count_of(number, what):
    return f"{number} {what}{'' if number == 1 else 's'}"
