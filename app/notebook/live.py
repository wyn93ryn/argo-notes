"""Edit Markdown that looks like the finished page. The signs of Markdown show only where the cursor is,
or, when shown as code, everywhere.

Only the look changes: the text in the editor is always the text of the file.
"""
import re
from dataclasses import dataclass, field

from look import film, theme
from look.film import places
from look.theme import INK, U
from markup import journal, styles, symbols
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QPainter,
    QSyntaxHighlighter,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import QPlainTextEdit, QWidget

SIZE = 15
SIZES = {1: 24, 2: 20, 3: 17}
TONES = {1: "love", 2: "answer", 3: "iris"}
PLAIN, FRONT, CODE = 0, 1, 2  # what a line leaves open; CODE + 0 to 3 says which sign ends the code
INLINE = re.compile(
    r"(?P<code>(?P<tick>`+)(?!`)(?P<incode>.+?)(?<!`)(?P=tick)(?!`))"
    r"|(?P<embed>!\[\[(?:assets/pixel/)?(?P<name>[a-z-]+)\.svg(?:\|(?P<size>\d{1,4}))?\]\])"
    r"|(?P<wiki>\[\[(?P<slug>[^\]|]+)(?:\|(?P<label>[^\]]+))?\]\])"
    r"|(?P<note>\[\^[^\]\s]+\])"
    r"|(?P<link>(?<!!)\[(?P<words>[^\]]+)\]\((?P<url>[^)\s]*)\))"
    r"|(?P<web>https?://[^\s<>)]+)"
    r"|(?P<sign>⚠️|⚠|✅)")
CALLOUTS = {"warning": "warning", "caution": "warning", "danger": "warning", "note": "quill", "tip": "idea",
            "question": "question", "success": "check"}


@dataclass
class Line:
    """How a line looks: spans of (start, end, kind), and pictures of (start, name, size)."""
    state: int = PLAIN
    spans: list = field(default_factory=list)
    pictures: list = field(default_factory=list)
    back: str = ""  # "code" or "quote": what is painted behind the whole line


def read(text, before=PLAIN, first=False, cursor=None):
    """Read one line. before: the state of the line above. cursor: its place in this line, if it is here."""
    line, end = Line(), len(text)

    def near(start, stop):
        return cursor is not None and start <= cursor <= stop

    def picture(start, stop, name, size):
        line.spans.append((start, stop, "hidden"))
        line.pictures.append((start, name, size))
    if (first and text.rstrip() == "---") or before == FRONT:
        line.state = PLAIN if before == FRONT and text.rstrip() in ("---", "...") else FRONT
        line.spans.append((0, end, "dim"))
        return line
    fence = re.match(r" {0,3}(```+|~~~+)", text)
    if before >= CODE:
        line.back = "code"
        sign = "`~"[before - CODE]
        closed = fence and fence[1][0] == sign and not text[fence.end():].strip()
        line.state = PLAIN if closed else before
        line.spans.append((0, end, "dim" if closed else "code"))
        return line
    if fence and not (fence[1][0] == "`" and "`" in text[fence.end():]):
        line.state, line.back = CODE + "`~".index(fence[1][0]), "code"
        line.spans.append((0, end, "dim"))
        return line

    start = 0
    if heading := re.match(r" {0,3}(#{1,6})(?:\s+|$)", text):
        line.spans.append((0, end, f"h{len(heading[1])}"))
        line.spans.append((0, heading.end(), "dim" if cursor is not None or heading.end() == end else "hidden"))
        start = heading.end()
    elif re.fullmatch(r" {0,3}([-*_])(\s*\1){2,}\s*", text):
        line.spans.append((0, end, "dim"))
        return line
    elif quote := re.match(r" {0,3}>\s?(?:\[!(\w+)\][-+]?\s?)?", text):
        line.back, start = "quote", quote.end()
        if near(0, start) or start == end:  # an empty line keeps its height
            line.spans.append((0, start, "dim"))
        elif quote[1]:
            picture(0, start, CALLOUTS.get(quote[1].lower(), "pin"), 32)
        else:
            line.spans.append((0, start, "hidden"))
        if quote[1]:
            line.spans.append((start, end, "title"))
    elif re.match(r"\s*\|", text):
        line.spans.append((0, end, "table"))
    elif item := re.match(r"(\s*)([-*+]|\d{1,9}[.)])\s+(\[[ xX<>on-]\](?:\s+|$))?", text):
        mark, start = item.start(2), item.end()
        if item[3] and item[2] in "-*+":
            sign = item[3][1].lower()
            if near(mark, start):
                line.spans.append((mark, start, "dim"))
            else:
                picture(mark, start, f"bullet-{journal.BULLETS[sign][1]}", 18)
            if sign in journal.PAST:
                line.spans.append((start, end, "dim"))
        elif item[2] in "-*+" and not near(mark, mark + 1):
            picture(mark, mark + 1, "dot", 6)
        else:
            line.spans.append((mark, item.end(2), "dim"))

    taken = [False] * (end + 1)  # by code and links, in which * and _ mean nothing
    for found in INLINE.finditer(text, start):
        a, b, kind = found.start(), found.end(), found.lastgroup
        kind = next(x for x in ("code", "embed", "wiki", "note", "link", "web", "sign") if found[x])
        if kind == "embed" and found["name"] not in symbols.SYMBOLS:
            continue
        inside = {"code": "incode", "wiki": "label" if found["label"] else "slug", "link": "words"}.get(kind)
        for i in range(a, b):
            taken[i] = kind != "link" or not found.start("words") <= i < found.end("words")
        if kind == "embed" and not near(a, b):
            picture(a, b, found["name"], symbols.whole(int(found["size"] or 128)))
        elif kind == "sign" and not near(a, b) and text.strip() != found[0]:
            picture(a, b, "check" if found[0] == "✅" else "warning", 16)
        elif kind in ("embed", "sign"):
            line.spans += [(a, b, "dim")] if kind == "embed" else []
        else:
            line.spans.append((a, b, "code" if kind == "code" else "link"))
            if inside:
                sign = "dim" if near(a, b) else "hidden"
                line.spans += [(a, found.start(inside), sign), (found.end(inside), b, sign)]
    for a, b, opening, closing, kind in styles.marks(text, taken, start):
        sign = "dim" if near(a, b) else "hidden"
        line.spans += [(a, b, kind), (a, a + opening, sign), (b - closing, b, sign)]
    return line


def _tall(high):
    """Unseen letters that make the line high enough for a picture."""
    return theme.exact(round(high * 0.8) if high > 16 else 1)


def looks(kinds, room=None, tight=0, code=False):
    """The format for all these kinds together. room: (width, height) that a picture needs.

    tight: how much closer hidden letters move, so that they take no room.
    code: letters of one size and width.
    """
    made = QTextCharFormat()
    if "hidden" in kinds:
        letters = theme.exact(1)
        if room:
            letters = _tall(room[1])
        letters.setLetterSpacing(QFont.AbsoluteSpacing, room[0] if room else -tight)
        made.setForeground(QColor(0, 0, 0, 0))
        made.setFont(letters)
        return made
    level = next((int(x[1]) for x in kinds if re.fullmatch(r"h\d", x)), 0)
    letters = theme.text_font(SIZE if code else SIZES.get(level, SIZE), bool(level) or bool({"bold", "title"} & kinds),
                              code or bool({"code", "table"} & kinds))
    letters.setItalic(letters.italic() or "italic" in kinds)
    letters.setStrikeOut("struck" in kinds)
    letters.setUnderline("link" in kinds and "dim" not in kinds)
    color = "subtle" if "dim" in kinds else "answer" if "link" in kinds else TONES.get(level, "iris") if level else "text"
    if (tone := next((x for x in styles.COLORS if x in kinds), None)) and "dim" not in kinds:
        color = styles.COLORS[tone]
    made.setForeground(INK[color])
    made.setFont(letters)
    if "marked" in kinds:
        made.setBackground(theme.mark())
    return made


class Style(QSyntaxHighlighter):
    def __init__(self, editor):
        super().__init__(editor.document())
        self.editor, self.known = editor, {}
        self.tiny = QFontMetricsF(theme.exact(1))

    def line(self, block):
        """(how this block looks, its places as Qt counts them)"""
        line, at = self._line(block)
        if self.editor.code:  # every sign is shown, and nothing is a picture
            line.spans = [(a, b, "dim" if kind == "hidden" else kind) for a, b, kind in line.spans]
            line.pictures, line.back = [], ""
        return line, at

    def _line(self, block):
        text, cursor = block.text(), self.editor.place
        at = places(text)
        here = cursor.position() - block.position()
        inside = 0 <= here <= at[-1] and cursor.block() == block
        before = max(block.previous().userState(), PLAIN) if block.previous().isValid() else PLAIN
        here = next(i for i, x in enumerate(at) if x >= here) if inside else None
        return read(text, before, not block.previous().isValid(), here), at

    def highlightBlock(self, text):
        line, at = self.line(self.currentBlock())
        self.setCurrentBlockState(line.state)
        kinds = [frozenset()] * len(text)
        for start, end, kind in line.spans:
            for i in range(start, end):
                kinds[i] |= {kind}
        rooms = {start: (max(size + 3, 9) - round(QFontMetricsF(_tall(size)).horizontalAdvance(text[start])), size)
                 for start, _, size in line.pictures}
        start = 0
        for i in range(1, len(text) + 1):
            if i == len(text) or kinds[i] != kinds[start] or i in rooms or start in rooms:
                tight = 0
                if "hidden" in kinds[start] and start not in rooms:
                    tight = round(self.tiny.horizontalAdvance(text[start:i]) / (at[i] - at[start]), 2)
                look = kinds[start], rooms.get(start), tight
                if look not in self.known:
                    self.known[look] = looks(*look, self.editor.code)
                self.setFormat(at[start], at[i] - at[start], self.known[look])
                start = i


class Numbers(QWidget):
    """The numbers of the lines, beside the text."""

    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(event.rect(), INK["overlay"])
        painter.setFont(self.editor.font())
        here = self.editor.textCursor().blockNumber()
        for block, place, *_ in self.editor._blocks():
            painter.setPen(INK["text" if block.blockNumber() == here else "subtle"])
            painter.drawText(QRectF(0, place.top(), self.width() - 8, self.editor.fontMetrics().height()),
                             Qt.AlignRight, str(block.blockNumber() + 1))


class LiveText(QPlainTextEdit):
    def __init__(self):
        super().__init__(readOnly=True)
        self.code = False  # shown as code: all signs, letters of one width, and numbers of lines
        self.numbers = Numbers(self)
        self.setFont(theme.text_font(SIZE))
        self.document().setDocumentMargin(12)
        self.place = QTextCursor(self.document())  # where signs are shown; it waits while the mouse is down
        self.held = False
        self.film, self.peek = None, False  # the cellophane; whether it is lifted where the cursor is
        self.style_of = Style(self)
        self.cursorPositionChanged.connect(self._follow)
        self.blockCountChanged.connect(self._make_room)
        self.updateRequest.connect(lambda: self.numbers.update())

    def set_code(self, on):
        """Show the text as code, or live."""
        if on == self.code:
            return
        self.code = on
        self.numbers.setVisible(on)
        self.retheme()
        self.centerCursor()

    def _make_room(self):
        wide = self.fontMetrics().horizontalAdvance("0" * max(len(str(self.blockCount())), 2)) + 16 if self.code else 0
        self.setViewportMargins(wide, 0, 0, 0)
        self.numbers.setGeometry(self.contentsRect().left(), self.contentsRect().top(), wide, self.contentsRect().height())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._make_room()

    def retheme(self):
        self.setFont(theme.text_font(SIZE, code=self.code))
        self._make_room()
        self.style_of.tiny = QFontMetricsF(theme.exact(1))
        self.style_of.known.clear()
        self.style_of.rehighlight()

    def go_to(self, words, part):
        """Put the cursor in the line that is most like these words. part: how far down it is, 0 to 1."""
        wanted, lines = set(re.findall(r"\w+", words)), self.toPlainText().split("\n")

        def fit(number):
            found = set(re.findall(r"\w+", lines[number]))
            return len(wanted & found) / len(wanted | found), -abs(number / len(lines) - part)
        if wanted and fit(best := max(range(len(lines)), key=fit))[0]:
            cursor = QTextCursor(self.document().findBlockByNumber(best))
            cursor.movePosition(QTextCursor.EndOfBlock)
            self.setTextCursor(cursor)
            self.centerCursor()

    def lay(self, film):
        """Put this cellophane over the text, on or off."""
        self.film = film
        film.changed.connect(self.cover_all)

    def cover_all(self):
        self.peek = False
        self.viewport().update()

    def _bars(self):
        """Where the cellophane hides something. What the cursor is in can be seen."""
        if not (self.film and self.film.on):
            return
        cursor = self.textCursor()
        for block, place, line, at in self._blocks():
            layout, here = block.layout(), cursor.position() - block.position()
            written = layout.preeditAreaPosition() if layout.preeditAreaText() else None  # a Korean syllable being written
            for start, end, kind in line.spans:
                if not self.film.covers([kind]) or self.peek and cursor.block() == block and at[start] <= here <= at[end]:
                    continue
                more = [len(layout.preeditAreaText()) if written is not None and at[x] > written else 0 for x in (start, end)]
                for bar in film.bars(layout, at[start] + more[0], at[end] + more[1]):
                    yield bar.translated(place.topLeft())

    def _chosen_lines(self):
        """The blocks that are chosen, or that of the cursor, without code and the header of the file."""
        cursor = self.textCursor()
        first, last = cursor.selectionStart(), cursor.selectionEnd()
        block = self.document().findBlock(first)
        while block.isValid() and block.position() < max(last, first + 1):
            look = self.style_of._line(block)[0]
            front = look.state == FRONT or block.previous().isValid() and block.previous().userState() == FRONT
            if look.back != "code" and look.state < CODE and not front:
                yield block
            block = block.next()

    def rewrite(self, change):
        """Change the beginning of the chosen lines, each with change(line). What follows stays where the cursor is."""
        if self.isReadOnly():
            return 0
        blocks = list(self._chosen_lines())
        if len(blocks) > 1:
            blocks = [x for x in blocks if x.text().strip()]
        cursor, count = QTextCursor(self.document()), 0
        cursor.beginEditBlock()
        for block in blocks:
            old = block.text()
            if (new := change(old)) == old:
                continue
            same = 0  # letters at the end that stay
            while same < min(len(old), len(new)) and old[-1 - same] == new[-1 - same]:
                same += 1
            cursor.setPosition(block.position())
            cursor.setPosition(block.position() + places(old)[len(old) - same], QTextCursor.KeepAnchor)
            cursor.insertText(new[:len(new) - same])
            count += 1
        cursor.endEditBlock()
        return count

    def go_on(self):
        """Begin the next line with a bullet, after a line that has one. False: Enter does what it always does."""
        cursor = self.textCursor()
        block, line = cursor.block(), cursor.block().text()
        if self.isReadOnly() or cursor.hasSelection() or block not in list(self._chosen_lines()) or (new := journal.after(line)) is None:
            return False
        if cursor.position() - block.position() < places(line)[journal.ITEM.match(line).start("text")]:
            return False  # before or in the bullet
        cursor.beginEditBlock()
        if new:
            cursor.insertText(f"\n{new}")
        else:
            cursor.setPosition(block.position())
            cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
            cursor.removeSelectedText()
        cursor.endEditBlock()
        self.setTextCursor(cursor)
        self.ensureCursorVisible()
        return True

    def restyle(self, kind):
        """Give the chosen text, or the word at the cursor, a style, or take it away. "": without any."""
        cursor = self.textCursor()
        if self.isReadOnly():
            return
        if not cursor.hasSelection():
            cursor.select(QTextCursor.WordUnderCursor)
        first, last = cursor.selectionStart(), cursor.selectionEnd()
        found, block = [], self.document().findBlock(first)
        while block.isValid() and block.position() < max(last, first + 1):
            text, at = block.text(), places(block.text())
            look = self.style_of._line(block)[0]
            front = look.state == FRONT or block.previous().isValid() and block.previous().userState() == FRONT
            if look.back != "code" and not front:
                start = next(i for i, x in enumerate(at) if x >= first - block.position())
                end = max((i for i, x in enumerate(at) if x <= last - block.position()), default=0)
                start = max(start, styles.BEFORE.match(text).end())
                if text[start:end].strip():
                    found.append((block, text, start, end))
            block = block.next()
        if not found:
            return
        on = not all(styles.has(text, start, end, kind) for _, text, start, end in found)
        cursor.beginEditBlock()
        ends = []
        for block, text, start, end in found:
            new, start, end = styles.change(text, start, end, kind, on)
            if new != text:
                cursor.setPosition(block.position())
                cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
                cursor.insertText(new)
            at = places(new)
            ends += [block.position() + at[start], block.position() + at[end]]
        cursor.endEditBlock()
        cursor.setPosition(ends[0])
        cursor.setPosition(ends[-1], QTextCursor.KeepAnchor)
        self.setTextCursor(cursor)

    def _follow(self):
        self.peek = True
        if self.film and self.film.on:
            self.viewport().update()
        if self.held or self.place.position() == self.textCursor().position():
            return
        old, self.place = self.place.block(), QTextCursor(self.textCursor())
        for block in {old.blockNumber(): old, self.place.blockNumber(): self.place.block()}.values():
            if block.isValid():
                self.style_of.rehighlightBlock(block)
        self.viewport().update()

    # The mouse
    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if not self.isReadOnly() and self._tick(event.position()):
                return
            self.held = True  # else the text would move away under the mouse
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        if event.button() == Qt.LeftButton:
            self.held = False
            self._follow()

    def _tick(self, point):
        """Tick or clear the box at this point."""
        for block, name, place, start in self._pictures():
            if name in ("bullet-task", "bullet-done") and place.contains(point):
                cursor = QTextCursor(self.document())
                cursor.setPosition(block.position() + start + block.text()[start:].index("[") + 1)
                cursor.movePosition(QTextCursor.NextCharacter, QTextCursor.KeepAnchor)
                cursor.insertText(" " if name == "bullet-done" else "x")
                return True
        return False

    # Drawing
    def _blocks(self):
        """(block, its place, how it looks) for all that can be seen."""
        block = self.firstVisibleBlock()
        while block.isValid():
            place = self.blockBoundingGeometry(block).translated(self.contentOffset())
            if place.top() > self.viewport().height():
                return
            yield block, place, *self.style_of.line(block)
            block = block.next()

    def _pictures(self):
        for block, place, line, at in self._blocks():
            layout = block.layout()
            for start, name, size in line.pictures:
                spot = at[start]
                if layout.preeditAreaText() and spot >= layout.preeditAreaPosition():
                    spot += len(layout.preeditAreaText())  # a Korean syllable still being written
                row = layout.lineForTextPosition(spot)
                if row.isValid():
                    x = place.left() + row.cursorToX(spot)[0]
                    y = place.top() + row.y() + (row.height() - size) / 2
                    yield block, name, QRectF(round(x), round(y), size, size), at[start]

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        for _, place, line, _ in self._blocks():
            if line.back:
                painter.fillRect(QRectF(8, place.top(), self.viewport().width() - 16, place.height()), INK["overlay"])
            if line.back == "quote":
                painter.fillRect(QRectF(8, place.top(), U, place.height()), INK["iris"])
        painter.end()
        super().paintEvent(event)
        painter = QPainter(self.viewport())
        for _, name, place, _ in self._pictures():
            if name == "dot":
                painter.fillRect(place, INK["subtle"])
            elif name.startswith("bullet-"):
                painter.drawPixmap(place.topLeft(), theme.bullet(name.removeprefix("bullet-")))
            else:
                size = round(place.width())
                picture = theme.symbol(name).pixmap(size, size)
                painter.drawPixmap(QPointF(place.topLeft()), picture)
        for bar in self._bars():
            film.cover(painter, bar)
        painter.end()
