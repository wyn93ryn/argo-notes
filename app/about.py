"""The About box: what Argo Notes is, its version, who makes it, and where, also as a QR code."""
import re
import subprocess
import tomllib
from pathlib import Path

import segno
import vault
from look import theme
from look.pixels import PixelButton
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QVBoxLayout

HOME = Path(__file__).resolve().parent.parent
DOT, EDGE = 6, 4  # screen pixels of a dot of the code, and the dots of white around it that readers need


def web_address(remote):
    """The https address of a GitHub repository from what git calls it, without any name or password in it; or nothing."""
    found = re.fullmatch(r"(?:https?://(?:[^/@]+@)?|ssh://git@|git@)github\.com[/:]([\w.-]+)/([\w.-]+?)(?:\.git)?/?", remote.strip())
    return f"https://github.com/{found[1]}/{found[2]}" if found else ""


def facts(home=HOME):
    """(version, maker, address, whether that is a repository's). pyproject.toml says it, or git where the repository is."""
    project = tomllib.loads((home / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    maker, urls = project["authors"][0]["name"], project.get("urls", {})
    repository = web_address(urls.get("Repository", ""))
    if not repository and (home / ".git").exists():
        try:
            asked = subprocess.run(["git", "-C", str(home), "remote", "get-url", "origin"], capture_output=True, text=True, check=False, timeout=5, **vault.QUIET)
            repository = web_address(asked.stdout)
        except (OSError, subprocess.TimeoutExpired):
            pass
    return project["version"], maker, repository or f"https://github.com/{maker}", bool(repository)


def qr_code(text):
    """Always dark on white, as not every reader takes a light code on a dark page."""
    rows = list(segno.make(text, error="m", micro=False).matrix_iter(border=EDGE))
    image = QImage(len(rows), len(rows), QImage.Format_RGB32)
    for y, row in enumerate(rows):
        for x, dark in enumerate(row):
            image.setPixelColor(x, y, QColor("black" if dark else "white"))
    return image.scaled(len(rows) * DOT, len(rows) * DOT)


class About(QDialog):
    def __init__(self, parent, picture, open_web):
        """picture: the mascot. open_web(url) opens a link in the browser."""
        super().__init__(parent)
        self.setWindowTitle("About Argo Notes")
        version, maker, self.address, has_repository = facts()
        mascot, title = QLabel(), QLabel("Argo Notes", textFormat=Qt.PlainText)
        mascot.setPixmap(picture)
        title.setFont(theme.font(28, bold=True))
        profile = f"https://github.com/{maker}"
        ink = theme.INK["pine"].name()

        def link(url, text):
            return f'<a style="color:{ink}" href="{url}">{text}</a>'
        self.text = QLabel(
            f"Version <b>{version}</b><br>Made by {link(profile, f'@{maker}')} on GitHub<br><br>"
            + (f"Repository<br>{link(self.address, self.address)}" if has_repository else
               f"No repository on GitHub yet, so this leads to the maker's page:<br>{link(self.address, self.address)}"),
            textFormat=Qt.RichText, wordWrap=True)
        self.text.setTextInteractionFlags(Qt.TextBrowserInteraction)
        self.text.setMinimumWidth(300)
        self.text.linkActivated.connect(open_web)
        self.code = QLabel()
        self.code.setPixmap(QPixmap.fromImage(qr_code(self.address)))
        self.code.setAccessibleName(f"QR code of {self.address}")
        self.code.setToolTip("Scan with a phone to open the address")
        self.copy, close = PixelButton("Copy address"), PixelButton("Close", "a")
        self.copy.clicked.connect(self._copy)
        close.clicked.connect(self.accept)
        close.setDefault(True)
        words = QVBoxLayout()
        for widget in (mascot, title, self.text):
            words.addWidget(widget)
        words.addStretch(1)
        top, below = QHBoxLayout(), QHBoxLayout()
        top.addLayout(words, 1)
        top.addSpacing(16)
        top.addWidget(self.code, 0, Qt.AlignTop)
        below.addStretch(1)
        below.addWidget(self.copy)
        below.addWidget(close)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.addLayout(top)
        layout.addLayout(below)

    def _copy(self):
        QGuiApplication.clipboard().setText(self.address)
        self.copy.setText("Copied")
        QTimer.singleShot(1500, self, lambda: self.copy.setText("Copy address"))
