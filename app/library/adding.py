"""Choosing the files that are copied to the Library, with those beside them that seem to belong together."""
import html
import re
import unicodedata
from pathlib import Path
from urllib.parse import unquote, urlsplit

import ingest
import vault
from look.pixels import PixelButton, PixelChoice
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

KINDS = (".pdf", ".md", ".txt", ".html", ".htm", ".xml")
MOST = 20
PART = re.compile(r"(?:[\s_.\-(\[]+(?:supp\w*|appendix|appendices|annex|slides?|notes?|figures?|tables?|summary|translation|data|part|vol(?:ume)?|"
                  r"ch(?:apter)?|v|부록|요약|번역|자료|슬라이드|\d{1,3}|[a-z])[\])]*)+$", re.IGNORECASE)
LINKS = re.compile(r"""(?:href|src)\s*=\s*["']([^"'#?]+)|\]\(<?([^)>#?]+)|\[\[([^\]|#]+)""", re.IGNORECASE)


def is_web(source):
    return bool(re.match(r"https?://", str(source)))


def _name(path):
    return unicodedata.normalize("NFC", path.stem).casefold().strip()


def related(files):
    """The files in the same folders with nearly the same name, or that one of these pages links to."""
    files, found = [Path(x) for x in files if not is_web(x)], {}
    chosen = {x.resolve() for x in files}
    for file in files:
        name, near = _name(file), []
        base = PART.sub("", name)
        try:
            beside = sorted(x for x in file.parent.iterdir() if x.suffix.lower() in KINDS and not x.name.startswith(".") and x.is_file())
            linked = _linked(file)
        except OSError:
            continue
        for other in beside:
            theirs = _name(other)
            if len(base) >= 4 and PART.sub("", theirs) == base or len(name) >= 6 and re.match(rf"{re.escape(name)}[\W_]", theirs):
                near.append(other)
        for path in near + linked:
            if path.resolve() not in chosen and path.stat().st_size <= ingest.FILE_LIMIT:
                found[path.resolve()] = path
    return list(found.values())[:MOST]


def _linked(file):
    """The files in this folder, or in one inside it, that a page links to."""
    if file.suffix.lower() not in (".md", ".html", ".htm") or file.stat().st_size > ingest.LIMIT:
        return []
    found, folder = [], file.parent.resolve()
    for match in LINKS.finditer(vault.read(file)):
        name = unquote(html.unescape(next(filter(None, match.groups())))).strip()
        if urlsplit(name).scheme or len(name) > 500:
            continue
        for path in (file.parent / name, file.parent / f"{name}.md"):
            if path.suffix.lower() in KINDS and path.is_file() and path.resolve().is_relative_to(folder):
                found.append(path)
    return found


class Choose(QDialog):
    """Which files to copy, their titles, and the field of the Library."""

    def __init__(self, parent, sources, icon, field=""):
        super().__init__(parent)
        self.setWindowTitle("Add to the Library")
        self.list = QTreeWidget()
        self.list.setHeaderLabels(["Title (double-click to change)", "From"])
        self.list.setRootIsDecorated(False)
        self.list.setMinimumSize(620, 260)
        near = related(sources)
        for source in [*sources, *near]:
            web = is_web(source)
            item = QTreeWidgetItem(["(the title of the page)" if web else Path(source).stem,
                                    source if web else Path(source).name + ("  · related" if source in near else "")])
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable | Qt.ItemIsEditable)
            item.setCheckState(0, Qt.Checked)
            item.setData(0, Qt.UserRole, str(source))
            item.setToolTip(1, str(source))
            self.list.addTopLevelItem(item)
        self.first = [self.list.topLevelItem(x).text(0) for x in range(self.list.topLevelItemCount())]
        self.list.setColumnWidth(0, 320)
        self.list.itemDoubleClicked.connect(lambda item, _: self.list.editItem(item, 0))
        self.list.setEditTriggers(QTreeWidget.NoEditTriggers)
        self.list.itemChanged.connect(self._count)
        self.field = PixelChoice()
        for name, label in vault.FIELDS.items():
            self.field.addItem(icon(name), label, name)
        self.field.setCurrentIndex(max(self.field.findData(field), 0))
        self.add, cancel = PixelButton("Add", "a"), PixelButton("Cancel")
        self.add.clicked.connect(self.accept)
        cancel.clicked.connect(self.reject)
        self.add.setDefault(True)
        about = "Copies go to raw/; your own files stay where they are."
        if near:
            about += f" {len(near)} beside {'it seem' if len(sources) == 1 else 'them seem'}{'s' if len(near) == 1 else ''} to belong here too."
        row = QHBoxLayout()
        row.addWidget(QLabel("List under"))
        row.addWidget(self.field)
        row.addStretch(1)
        row.addWidget(cancel)
        row.addWidget(self.add)
        layout = QVBoxLayout(self)
        note = QLabel(about, wordWrap=True)
        for widget in (note, self.list):
            layout.addWidget(widget)
        layout.addLayout(row)
        self._count()

    def chosen(self):
        """(source, title) of each that is ticked. A web page without a title given has "" for it."""
        found = []
        for number, first in enumerate(self.first):
            item = self.list.topLevelItem(number)
            source, title = item.data(0, Qt.UserRole), item.text(0).strip()
            if item.checkState(0) == Qt.Checked:
                found.append((source, "" if is_web(source) and title == first else title or Path(source).stem))
        return found

    def _count(self):
        count = len(self.chosen())
        self.add.setText(f"Add {count} file{'' if count == 1 else 's'}")
        self.add.setEnabled(bool(count))
