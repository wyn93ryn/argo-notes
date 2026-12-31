"""A cellophane to lay over a text, like the red one used to learn by heart: it hides what has the chosen styles.

It only paints over the text. In the planner it can also hide whole squares. The text and its file stay as they are.
"""
from functools import lru_cache

from markup import styles
from PySide6.QtCore import QObject, QPoint, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import (
    QFont,
    QIcon,
    QKeySequence,
    QPainter,
    QPixmap,
    QShortcut,
    QTextCharFormat,
    QTextCursor,
    QTextFormat,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import QMenu

from look.pixels import PixelButton
from look.theme import INK, Page, U, box, label_font, mark, mix, styles_of

KEY = "F8"
parse = lru_cache(maxsize=4096)(styles.parse)


class Film(QObject):
    changed = Signal()

    def __init__(self, kinds=(), whole=False):
        """whole: in the planner, a style hides all of its square, not only the letters that have it."""
        super().__init__()
        self.on, self.whole = False, whole
        self.kinds = {x for x in kinds if x in styles.KINDS} or {"marked", "red"}

    def covers(self, kinds):
        return self.on and bool(self.kinds & set(kinds))

    def turn(self, on=None):
        self.on = not self.on if on is None else on
        self.changed.emit()

    def choose(self, kind, on):
        """Whether it hides this style; to choose one also lays it on."""
        self.kinds = self.kinds | {kind} if on else self.kinds - {kind}
        self.on = self.on or on
        self.changed.emit()

    def hide_whole(self, whole):
        self.whole = whole
        self.changed.emit()

    def fill(self, menu, more=None):
        """more(menu) adds what only one place can do."""
        def show():
            first.setText(f"{'Take it off' if self.on else 'Lay it on'}\t{KEY}")
        menu.clear()
        first = menu.addAction("", lambda: self.turn())
        show()
        menu.addSection("It hides")
        for kind, label in styles.KINDS.items():
            action = menu.addAction(sample(kind), label)
            action.setCheckable(True)
            action.setChecked(kind in self.kinds)
            action.toggled.connect(lambda on, kind=kind: (self.choose(kind, on), show()))
        if more:
            more(menu)


class Menu(QMenu):
    """A menu that stays open while things in it are ticked."""

    def mouseReleaseEvent(self, event):
        action = self.actionAt(event.position().toPoint())
        if action and action.isCheckable() and action.isEnabled():
            action.trigger()
        else:
            super().mouseReleaseEvent(event)


def button(film, over, more=None):
    """A button with the menu of the cellophane, which looks pressed while it is on. over: where the key works. more: as for Film.fill."""
    made, menu = PixelButton("Cellophane"), Menu(over)
    made.setToolTip("Hides what has the styles you choose, to learn by heart. A click lifts it from one place")
    menu.aboutToShow.connect(lambda: film.fill(menu, more))
    made.setMenu(menu)

    def show():
        made.color = "r" if film.on else "w"
        made.update()
    film.changed.connect(show)
    show()
    QShortcut(QKeySequence(KEY), over, context=Qt.WidgetWithChildrenShortcut).activated.connect(lambda: film.turn())
    return made


def sample(kind):
    """A small picture of a style."""
    shown = QPixmap(16, 16)
    shown.fill(Qt.transparent)
    painter = QPainter(shown)
    if kind in styles.COLORS:
        box(painter, 1, 1, 6, 6, INK[styles.COLORS[kind]])
    else:
        look = looks({kind}, label_font())
        painter.setFont(look.font())
        painter.setPen(INK["text"])
        if kind == "marked":
            painter.fillRect(1, 1, 14, 14, look.background())
        painter.drawText(shown.rect(), Qt.AlignCenter, "A")
    painter.end()
    return QIcon(shown)


def fill_styles(menu, change):
    """The styles to give a text. change(kind) takes a style away where all has it; "" takes all away."""
    menu.clear()
    for kind, label in styles.KINDS.items():
        key = f"\t{styles.KEYS[kind]}" if kind in styles.KEYS else ""
        menu.addAction(sample(kind), label + key, lambda kind=kind: change(kind)).setIconVisibleInMenu(True)
    menu.addSeparator()
    menu.addAction("Without style", lambda: change(""))


def looks(kinds, letters):
    """The format of a piece of text with these styles, in this font."""
    made, letters = QTextCharFormat(), QFont(letters)
    if "bold" in kinds:
        letters.setBold(True)
    if "italic" in kinds:
        letters.setItalic(True)
    if "struck" in kinds:
        letters.setStrikeOut(True)
    made.setFont(letters)
    if color := next((x for x in styles.COLORS if x in kinds), None):
        made.setForeground(INK[styles.COLORS[color]])
    if "marked" in kinds:
        made.setBackground(mark())
    return made


def lay_out(text, pieces, letters, wide, wrap, center, unseen=()):
    """A text with its styles, ready to be drawn; its place as Qt counts letters is places().

    unseen: (start, end) of what is under the cellophane. It is not drawn, as a tall letter could stick out of the cover.
    """
    made = QTextLayout(text, letters)
    option = QTextOption(Qt.AlignHCenter if center else Qt.AlignLeft)
    option.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere if wrap else QTextOption.NoWrap)
    made.setTextOption(option)
    at, formats = places(text), []
    for start, end, kinds in pieces:
        one = QTextLayout.FormatRange()
        one.start, one.length, one.format = at[start], at[end] - at[start], looks(kinds, letters)
        formats.append(one)
    for start, end in unseen:
        one = QTextLayout.FormatRange()
        one.start, one.length = at[start], at[end] - at[start]
        one.format.setForeground(Qt.transparent)
        formats.append(one)
    made.setFormats(formats)
    made.beginLayout()
    high = 0
    while (line := made.createLine()).isValid():
        line.setLineWidth(wide)
        line.setPosition(QPointF(0, high))
        high += line.height()
    made.endLayout()
    return made, high


def places(text):
    """For each place in the text the one that Qt counts: an emoji may be two characters there."""
    found = [0]
    for letter in text:
        found.append(found[-1] + (2 if ord(letter) > 0xFFFF else 1))
    return found


def bars(layout, start, end):
    """Where the letters from start to end are, in each line of a laid out text."""
    found = []
    for number in range(layout.lineCount()):
        line = layout.lineAt(number)
        first, last = max(start, line.textStart()), min(end, line.textStart() + line.textLength())
        if first < last:
            left, right = sorted((line.cursorToX(first)[0], line.cursorToX(last)[0]))
            found.append(QRectF(left, line.y(), right - left, line.height()))
    return found


def cover(painter, place):
    """The cellophane over a piece of text."""
    place = place.adjusted(-1, 0, 1, 0).toAlignedRect()
    color = mix(INK["surface"], INK["love"], 0.55)
    painter.fillRect(place, color)
    painter.fillRect(place.left(), place.bottom() - U + 1, place.width(), U, color.darker(118))


class Reader(Page):
    """A page under the cellophane. A click lifts it from one piece, and another click puts it back."""

    def __init__(self, film):
        super().__init__()
        self.film, self.lifted = film, set()
        self.known = self.joined = None  # (the state of the document, its pieces), and those under the cellophane
        self.hit = None  # the piece under the mouse button
        film.changed.connect(self.cover_all)

    def cover_all(self):
        self.lifted = set()
        self.viewport().update()

    def setMarkdown(self, text):
        self.lifted, self.known, self.joined = set(), None, None
        super().setMarkdown(text)

    def _styled(self):
        """[(start, end, kinds, whether it is a link)] of all in the document that has a style."""
        document = self.document()
        if self.known and self.known[0] == document.revision():
            return self.known[1]
        found, block = [], document.begin()
        while block.isValid():
            table = QTextCursor(block).currentTable()
            look = block.blockFormat()
            # what is bold in itself: headings, the first row of a table, and the title of a callout
            bold = (look.headingLevel() or table and table.cellAt(block.position()).row() == 0
                    or look.hasProperty(QTextFormat.BlockQuoteLevel) and block.text().startswith("\ufffc"))
            pieces = block.begin()
            while not pieces.atEnd():
                piece = pieces.fragment()
                look = piece.charFormat()
                kinds = styles_of(look) | ({"bold"} if look.fontWeight() >= QFont.Bold and not bold else set())
                if kinds:
                    found.append((piece.position(), piece.position() + piece.length(), kinds, look.isAnchor()))
                pieces += 1
            block = block.next()
        self.known = document.revision(), found
        return found

    def pieces(self):
        """[(start, end, whether it is a link)] under the cellophane; what hangs together is one."""
        state = self.document().revision(), self.film.on, frozenset(self.film.kinds)
        if self.joined and self.joined[0] == state:
            return self.joined[1]
        found = []
        for start, end, kinds, link in self._styled():
            if not self.film.covers(kinds):
                continue
            if found and found[-1][1] == start and self.document().characterAt(start) != "\u2029":
                found[-1] = (found[-1][0], end, link or found[-1][2])
            else:
                found.append((start, end, link))
        self.joined = state, found
        return found

    def _bars(self, piece):
        block = self.document().findBlock(piece[0])
        corner = self.document().documentLayout().blockBoundingRect(block).topLeft()
        corner -= QPointF(self.horizontalScrollBar().value(), self.verticalScrollBar().value())
        return [x.translated(corner) for x in bars(block.layout(), piece[0] - block.position(), piece[1] - block.position())]

    def _seen(self):
        """The pieces in the part of the page that is on the screen."""
        first = self.cursorForPosition(QPoint(0, 0)).block()
        last = self.cursorForPosition(self.viewport().rect().bottomRight()).block()
        return [x for x in self.pieces() if x[1] > first.position() and x[0] < last.position() + last.length()]

    def _at(self, point):
        return next((x for x in self._seen() if any(bar.contains(point) for bar in self._bars(x))), None)

    def paintEvent(self, event):
        super().paintEvent(event)
        if not self.film.on:
            return
        painter = QPainter(self.viewport())
        for piece in self._seen():
            for bar in self._bars(piece) if piece[0] not in self.lifted else ():
                cover(painter, bar)
        painter.end()

    def mousePressEvent(self, event):
        piece = self._at(event.position()) if event.button() == Qt.LeftButton else None
        self.hit = piece and piece[0] if not piece or piece[0] not in self.lifted or not piece[2] else None  # a link can be followed then
        if self.hit is None:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.hit is None:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self.hit is None:
            super().mouseReleaseEvent(event)
            return
        self.lifted ^= {self.hit}
        self.hit = None
        self.viewport().update()

    def mouseDoubleClickEvent(self, event):
        if self._at(event.position()):
            self.mousePressEvent(event)
        else:
            super().mouseDoubleClickEvent(event)
