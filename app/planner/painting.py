"""How the sheet looks: the paper, lines, arrows and highlights, and the part of the Grid that paints its cells."""
import functools
import html
import math

from look import film, theme
from look.theme import INK, U, mix
from markup import journal
from PySide6.QtCore import (
    QEvent,
    QPoint,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import (
    QColor,
    QFontMetrics,
    QIcon,
    QPainter,
    QPixmap,
    QRegion,
)
from PySide6.QtWidgets import QToolTip

from planner.model import COLUMNS, ROWS, Cell, name

PENS = {"ink": "text", "red": "love", "gold": "gold", "teal": "foam", "blue": "pine"}  # color of a line -> name in the theme


@functools.cache
def side():
    """The side of a square of the grid, in screen pixels: a line of writing fits in it. Measured once for each look."""
    return max(math.ceil(QFontMetrics(theme.text_font(13)).height() * 0.6) * 2, 20)


def grid(painter, rect, size, origin):
    """The lines of the paper."""
    color = mix(INK["surface"], INK["high"], 0.42)
    for x in range(origin.x() + (rect.left() - origin.x()) // size * size, rect.right() + 1, size):
        if x >= rect.left():
            painter.fillRect(x, rect.top(), 1, rect.height(), color)
    for y in range(origin.y() + (rect.top() - origin.y()) // size * size, rect.bottom() + 1, size):
        if y >= rect.top():
            painter.fillRect(rect.left(), y, rect.width(), 1, color)


def stroke(painter, x, y, length, down, pen):
    """A line in dots, from this point to the right or down."""
    style, color = pen
    color = INK[PENS[color]]

    def bar(start, long, off, thick):
        painter.fillRect(*((x + off, y + start, thick, long) if down else (x + start, y + off, long, thick)), color)
    if style == "thick":
        bar(-U, length + 2 * U, -U + 1, 2 * U)
    elif style == "double":
        bar(-U, length + 2 * U, -U, U)
        bar(-U, length + 2 * U, U, U)
    elif style == "thin":
        bar(0, length + U, 0, U)
    else:
        on = 3 * U if style == "dashed" else U
        gap = 2 * U
        for start in range(0, length, on + gap):
            bar(start, min(on, length + U - start), 0, U)


def sample(pen):
    shown = QPixmap(16, 16)
    shown.fill(Qt.transparent)
    painter = QPainter(shown)
    stroke(painter, 2, 7, 12, False, pen)
    painter.end()
    return QIcon(shown)


def shade(color, part=0.32):
    """A color as a highlighter leaves it on the paper."""
    return mix(INK["surface"], INK[PENS[color]], part * (0.5 if color == "ink" else 1))


def light_sample(color, edge):
    shown = QPixmap(16, 16)
    shown.fill(shade(color, 0.6))
    if edge:
        painter = QPainter(shown)
        painter.fillRect(4, 4, 8, 8, INK["surface"])
        painter.end()
    return QIcon(shown)


def draw_arrow(painter, one, other, pen):
    """An arrow with square corners from one box on the screen to another."""
    if one.intersects(other):
        return
    a, b, color = one.center(), other.center(), INK[PENS[pen[1]]]
    across = other.left() > one.right() or other.right() < one.left()
    if across:
        on = other.left() > one.right()
        start, end = (one.right() + 1, other.left()) if on else (one.left(), other.right() + 1)
        first, last = a.y(), b.y()
    else:  # one is above the other
        on = other.top() > one.bottom()
        start, end = (one.bottom() + 1, other.top()) if on else (one.top(), other.bottom() + 1)
        first, last = a.x(), b.x()
    tip = end - 4 * U if on else end + 4 * U
    middle = (start + tip) // 2 if first != last else tip
    for x, y, to, down in ((start, first, middle, False), (first, middle, last, True), (middle, last, tip, False)):
        # Along the way and beside it; for an arrow that goes down, x and y change places
        low, high = sorted((x, to))
        if low == high:
            continue
        if across:
            stroke(painter, *((low, y) if not down else (y, low)), high - low, down, pen)
        else:
            stroke(painter, *((y, low) if not down else (low, y)), high - low, not down, pen)
    for step in range(4):  # the head, in dots
        half = 3 - step
        at = tip + step * U if on else tip - (step + 1) * U
        painter.fillRect(*((at, last - half * U, U, (2 * half + 1) * U) if across else (last - half * U, at, (2 * half + 1) * U, U)), color)


class Painting:
    """The Grid as it is seen."""

    def _box_of(self, at):
        """The place of the box to tick."""
        cell, size = self.sheet.cells[at], side()
        place = self.rect_of((*at, at[0] + cell.rows - 1, at[1] + cell.columns - 1))
        if not self._parts(cell)[1]:
            return QRect(place.center() - QPoint(size // 2, size // 2), place.center() + QPoint(size // 2, size // 2))
        return QRect(place.left(), place.center().y() - size // 2, size, size)

    def _parts(self, cell):
        """(pictures, whether they stand at the left, with something after them)"""
        shown = (["box"] if cell.sign else []) + ([cell.symbol] if cell.symbol else [])
        return shown, bool(cell.text) or len(shown) > 1

    def _room(self, at):
        """How far the text of a cell may go: over the empty ones after it."""
        row, column = at
        cell = self.sheet.cells[at]
        last = column + cell.columns
        if not cell.merged:
            while last < COLUMNS and (row, last) not in self.covered:
                last += 1
        return last - 1

    def _width(self, at):
        """How many squares a cell takes with its text."""
        cell = self.sheet.cells.get(at, Cell())
        if cell.merged or not cell.filled:
            return cell.columns
        need = QFontMetrics(self.letters[False]).horizontalAdvance(film.parse(cell.text)[0]) + 4 + len(self._parts(cell)[0]) * side()
        return min(math.ceil(need / side()), self._room(at) - at[1] + 1)

    def _end_of(self, at):
        """The box on the screen where an arrow begins or ends."""
        cell = self.sheet.cells.get(at, Cell())
        return self.rect_of((*at, at[0] + cell.rows - 1, at[1] + self._width(at) - 1)).adjusted(0, 0, U - 1, U - 1)

    def _paint_lights(self, painter, top, left, bottom, right):
        for at, color in self.sheet.fills.items():
            if top <= at[0] < bottom and left <= at[1] < right:
                painter.fillRect(QRect(self.spot(*at) + QPoint(1, 1), QSize(side() - 1, side() - 1)), shade(color))

    def _paint_edges(self, painter):
        for box, color in self.sheet.edges.items():
            ink = QColor(INK[PENS[color]])
            ink.setAlpha(110)
            place = self.rect_of(box).adjusted(0, 0, U, U)
            band = QRegion(place.adjusted(-2 * U, -2 * U, 2 * U, 2 * U)) - QRegion(place.adjusted(2 * U, 2 * U, -2 * U, -2 * U))
            for part in band:
                painter.fillRect(part, ink)

    def _paint_cell(self, painter, at):
        cell, size = self.sheet.cells[at], side()
        row, column = at
        place = self.rect_of((row, column, row + cell.rows - 1, column + cell.columns - 1))
        if cell.merged:
            painter.fillRect(place.adjusted(1, 1, 0, 0), shade(self.sheet.fills[at]) if at in self.sheet.fills else INK["surface"])
        room = self.rect_of((row, column, row + cell.rows - 1, self._room(at)))
        painter.save()
        painter.setClipRect(room.adjusted(1, 0, 0, 1), Qt.IntersectClip)
        shown, at_left = self._parts(cell)
        x = place.left()
        for part in shown:
            wide = size if at_left else place.width()
            high = size if at_left else place.height()
            square = QRect(x, place.top() if not at_left else place.center().y() - size // 2 + 1, wide, high)
            if part == "box":
                tick = self.bullets[cell.sign]
                painter.drawPixmap(square.center() - QPoint(tick.width() // 2 - 1, tick.height() // 2 - 1), tick)
            else:
                dots = max((min(wide, high) - 2) // 16, 1) * 16  # whole dots
                spot = QRect(0, 0, dots, dots)
                spot.moveCenter(square.center() + QPoint(1, 1))
                theme.symbol(part).paint(painter, spot)
            x += size
        if cell.text:
            painter.setFont(self.letters[cell.sign in ("x", "-")])
            painter.setPen(INK["subtle" if cell.sign and cell.sign in journal.PAST else "text"])
            words = QRect(QPoint(x + 3, place.top() + 1), room.bottomRight() - QPoint(3 if cell.merged else 0, 0))
            text, pieces = film.parse(cell.text)
            if pieces:
                self._paint_styles(painter, at, words, text, pieces)
                painter.restore()
                return
            painter.drawText(words, (Qt.TextWordWrap if cell.rows > 1 else Qt.TextSingleLine) | Qt.AlignVCenter
                             | (Qt.AlignHCenter if cell.merged and not shown else Qt.AlignLeft), cell.text)
        painter.restore()

    def _paint_styles(self, painter, at, place, text, pieces):
        cell = self.sheet.cells[at]
        center = cell.merged and not self._parts(cell)[0]
        layout, high = film.lay_out(text, pieces, self.letters[cell.sign in ("x", "-")], place.width(), cell.rows > 1, center, self._hides(at))
        corner = QPointF(place.left(), place.top() + (place.height() - high) / 2)
        layout.draw(painter, corner)
        where = film.places(text)
        for start, end in self._hides(at):
            for bar in film.bars(layout, where[start], where[end]):
                film.cover(painter, bar.translated(corner))

    def paintEvent(self, _event):
        painter, view, size = QPainter(self.viewport()), self.viewport().rect(), side()
        wide, high = self.head
        top, left = self.verticalScrollBar().value(), self.horizontalScrollBar().value()
        bottom, right = min(top + view.height() // size + 1, ROWS), min(left + view.width() // size + 1, COLUMNS)
        end = self.spot(ROWS, COLUMNS)
        paper = QRect(wide, high, min(view.width(), end.x() + U) - wide, min(view.height(), end.y() + U) - high)
        painter.fillRect(paper, INK["surface"])
        grid(painter, paper, size, QPoint(wide, high))
        painter.setClipRect(QRect(QPoint(wide, high), view.bottomRight()))
        chosen = self.box()
        self._paint_lights(painter, top, left, bottom, right)
        for (one, other), pen in self.sheet.arrows.items():
            draw_arrow(painter, self._end_of(one), self._end_of(other), pen)
        if self.source and (goal := self.goal or self.active) != self.source:
            draw_arrow(painter, self._end_of(self.source), self._end_of(goal), self.pen)
        unseen, squares = self.hidden()
        for at, cell in self.sheet.cells.items():
            if at in unseen:
                continue
            seen = at[0] < bottom and at[0] + cell.rows > top and at[1] < right
            if seen and not (self.writer.writing and at == self.active and not self._parts(cell)[0]):
                self._paint_cell(painter, at)
        for at in squares:
            if top <= at[0] < bottom and left <= at[1] < right:
                film.cover(painter, QRectF(self.spot(*at).x() + 2, self.spot(*at).y() + 1, size - 3, size - 1))  # the grid stays
        place = self.rect_of(chosen)
        if chosen[2:] != chosen[:2]:
            tint = QColor(INK["gold"])
            tint.setAlpha(46)
            painter.fillRect(place.adjusted(1, 1, 0, 0), tint)
        self._paint_edges(painter)
        for lines, down in ((self.sheet.above, False), (self.sheet.left, True)):
            for at, pen in lines.items():
                if top <= at[0] <= bottom and left <= at[1] <= right:
                    spot = self.spot(*at)
                    stroke(painter, spot.x(), spot.y(), size, down, pen)
        ring = INK["gold" if self.writer.hasFocus() else "muted"]
        for part in (QRect(place.left(), place.top(), place.width() + U, U), QRect(place.left(), place.bottom() + 1, place.width() + U, U),
                     QRect(place.left(), place.top(), U, place.height() + U), QRect(place.right() + 1, place.top(), U, place.height() + U)):
            painter.fillRect(part, ring)
        painter.setClipping(False)
        painter.setFont(self._small())
        painter.fillRect(0, 0, view.width(), high, INK["base"])
        painter.fillRect(0, 0, wide, view.height(), INK["base"])
        for column in range(left, right):
            spot = QRect(self.spot(top, column).x(), 0, size, high)
            self._name(painter, spot, name(0, column)[:-1], chosen[1] <= column <= chosen[3])
        painter.fillRect(0, 0, wide, high, INK["base"])
        for row in range(top, bottom):
            self._name(painter, QRect(0, self.spot(row, left).y(), wide, size), str(row + 1), chosen[0] <= row <= chosen[2])
        painter.end()

    def _name(self, painter, place, text, on):
        if on:
            painter.fillRect(place.adjusted(1, 1, 0, 0), INK["overlay"])
        painter.setPen(INK["text" if on else "subtle"])
        painter.drawText(place, Qt.AlignCenter, text)

    def viewportEvent(self, event):
        if event.type() == QEvent.ToolTip:
            at = self.covered.get(self.square(event.pos()))
            text = film.parse(self.sheet.cells[at].text)[0] if at else ""
            if text and self.clipped(at) and not self._hides(at) and at not in self.hidden()[0]:
                QToolTip.showText(event.globalPos(), f"<p>{html.escape(text)}</p>", self)
            else:
                QToolTip.hideText()
            return True
        return super().viewportEvent(event)

    def clipped(self, at):
        """Whether the text of a cell is longer than its room."""
        cell, size = self.sheet.cells[at], side()
        room = (self._room(at) - at[1] + 1) * size - len(self._parts(cell)[0]) * size - 4
        need = QFontMetrics(theme.text_font(13)).boundingRect(QRect(0, 0, max(room, 1), 9999), Qt.TextWordWrap if cell.rows > 1 else 0, film.parse(cell.text)[0])
        return need.width() > room or need.height() > cell.rows * size
