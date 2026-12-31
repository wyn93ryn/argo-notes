"""The Review tab's pictures: a card drawn in pixels with the mascot, and the forgetting curve of what it holds."""
import math
import re
from datetime import timedelta

from look import theme
from look.theme import INK, U, box, font
from PySide6.QtCore import QRect, QRectF, Qt, QVariantAnimation
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QTextOption
from PySide6.QtWidgets import QSizePolicy, QWidget

import review

THEME = {"ai": "g", "humanities": "y", "medicine": "r", "navigation": "b"}
STRONG = (1, 3, 7, 21, 90)  # days of stability that fill one heart more
LINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")
WRAP = QTextOption()
WRAP.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)  # inside a word only if it is longer than a line


def plain(text):
    """The text for the card, and the mark "not verified" or "verified" with its date, or nothing."""
    mark = "not verified" if "⚠" in text else ""
    if found := re.search(r"✅\s*(verified [\d-]+)", text):
        mark = mark or found[1]
    text = re.sub(r"⚠\ufe0f?\s*verify|✅\s*verified [\d-]+|\[\^\w+\]|\*\*", "", text)
    return " ".join(LINK.sub(lambda m: m[2] or m[1], text).split()), mark


def span(time):
    minutes = max(round(time.total_seconds() / 60), 1)
    if minutes < 60:
        return f"{minutes} min"
    if minutes < 24 * 60:
        return f"{round(minutes / 60)} h"
    days = round(minutes / 60 / 24)
    if days < 60:
        return f"{days} day{'' if days == 1 else 's'}"
    return f"{round(days / 30.4)} months" if days < 700 else f"{days / 365:.1f} years"


def hearts(stability):
    return sum((stability or 0) >= days for days in STRONG)


def framed(painter, x, y, w, h, color, inside="w"):
    """A frame with light on its upper edge and shade on its lower one. x to h in picture pixels."""
    fill = INK[color]
    box(painter, x, y, w, h, "k")
    box(painter, x + 1, y + 1, w - 2, h - 2, fill.darker(125))
    box(painter, x + 1, y + 1, w - 2, h - 3, fill.lighter(122))
    box(painter, x + 2, y + 2, w - 4, h - 4, fill)
    box(painter, x + 6, y + 6, w - 12, h - 12, fill.darker(130))
    box(painter, x + 7, y + 7, w - 14, h - 14, "k")
    box(painter, x + 8, y + 8, w - 16, h - 16, inside)


def lamp(painter, rect, color):
    """Light that falls into a frame from the upper left, and shade in the far corner."""
    light = QLinearGradient(rect.topLeft(), rect.bottomRight())
    for place, name, alpha in ((0, color, 0.2), (0.45, color, 0.0), (1, "k", 0.13)):
        tint = QColor(INK[name])
        tint.setAlphaF(alpha)
        light.setColorAt(place, tint)
    painter.fillRect(rect, light)


class PixelCard(QWidget):
    TOP = 48  # screen pixels above the card, where the mascot's head is; it stands on the line below the title
    LINE = TOP + 78
    BELOW = 62  # screen pixels for the hearts and the source

    def __init__(self, icon):
        super().__init__()
        self.icon = icon  # icon(name) gives a picture
        self.card, self.answered, self.width_now = None, False, 1.0
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.turn = QVariantAnimation(self, startValue=0.0, endValue=1.0, duration=240)
        self.turn.valueChanged.connect(self._turned)
        self.show_card(None)

    def show_card(self, card, message=""):
        """card: as from review.due(), or None with a message instead."""
        self.turn.stop()
        self.card, self.answered, self.width_now, self.message = card, False, 1.0, message
        self._changed()

    def show_answer(self):
        self.answered = True
        self.turn.start()
        self._changed()

    def _turned(self, step):
        self.width_now = max(abs(1 - 2 * step), 0.04)  # narrow in the middle, as a card seen from its edge
        self.update()

    def _changed(self):
        self.parts = self._parts()
        self.setAccessibleName(" ".join(text for text, *_ in self.parts))
        self._fit()
        self.update()

    def _parts(self):
        """What is written on the card: text, bold, color."""
        if not self.card:
            return [(self.message, True, "text")] if self.message else []
        parts = [(plain(self.card["question"])[0], True, "text")]
        if self.answered:
            answer, mark = plain(self.card["answer"])
            parts.append((answer, True, "answer"))
            if mark:
                text = "NOT VERIFIED: check the source" if mark == "not verified" else mark.capitalize()
                parts.append((text, True, "r" if mark == "not verified" else "answer"))
        return parts

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit()

    def _inside(self):
        """The room for text, in screen pixels: left, top and width."""
        return 34, self.LINE + 14, max(self.width() - 76, 60)

    def _fit(self):
        """Choose the largest letters that fit. If none does, the card grows and the tab scrolls."""
        _, top, width = self._inside()
        room = self.height() - top - self.BELOW
        for self.size_now in (32, 28, 25, 22, 19, 17, 15):
            needed = sum(h for *_, h in self._lines(width))
            if needed <= room:
                break
        self.setMinimumHeight(max(330, top + needed + self.BELOW if needed > room else 0))

    def _lines(self, width):
        """Each part with its height in screen pixels."""
        sheet = QImage(1, 1, QImage.Format_ARGB32_Premultiplied)
        painter, found = QPainter(sheet), []
        for text, bold, color in self.parts:
            painter.setFont(font(self.size_now, bold))
            size = painter.boundingRect(QRectF(0, 0, width, 100_000), text, WRAP)
            found.append((text, bold, color, math.ceil(size.height()) + self.size_now // 2))
        painter.end()
        return found

    def paintEvent(self, _event):
        if self.width_now == 1:
            self._draw(QPainter(self))
            return
        whole = QImage(self.size(), QImage.Format_ARGB32_Premultiplied)
        whole.fill(Qt.transparent)
        self._draw(QPainter(whole))
        width = max(round(self.width() * self.width_now / 2 / U) * 2 * U, 2 * U)
        QPainter(self).drawImage(QRect((self.width() - width) // 2, 0, width, self.height()), whole)

    def _draw(self, painter):
        w, h = self.width() // U - 5, self.height() // U - 5
        field = self.card["field"] if self.card else ""
        color, top = THEME.get(field, "a"), self.TOP // U
        for step in range(5, 0, -1):  # a soft shadow
            shade = QColor(INK["dark"])
            shade.setAlphaF(0.07)
            box(painter, step - 1, top + step, w + 1, h - top, shade)
        framed(painter, 0, top, w, h - top, color)
        lamp(painter, QRect(9 * U, (top + 9) * U, (w - 18) * U, (h - top - 18) * U), color)
        for x in (3, w - 6):  # studs of brass
            for y in (top + 3, h - 6):
                painter.fillRect((x - 1) * U, (y - 1) * U, 5 * U, 5 * U, INK["k"])
                painter.fillRect(x * U, y * U, 3 * U, 3 * U, INK["y"].darker(125))
                painter.fillRect(x * U, y * U, 2 * U, 2 * U, INK["y"])
                painter.fillRect(x * U, y * U, U, U, INK["y"].lighter(135))
        painter.fillRect(28, self.LINE, w * U - 56, U, INK[color])
        painter.fillRect(28, self.LINE + U, w * U - 56, U, INK["high"])
        painter.drawPixmap(w * U - 164, self.LINE - 125, self.icon("mascot").pixmap(128, 128))
        if self.card:
            self._draw_ends(painter, w * U, h * U, field)
        left, top, width = self._inside()
        for text, bold, ink, height in self._lines(width):
            self._write(painter, text, QRect(left, top, width, height), bold, ink, self.size_now)
            top += height
        painter.end()

    def _draw_ends(self, painter, w, h, field):
        """The title above the text, and the hearts and the source below it."""
        painter.drawPixmap(30, self.LINE - 53, self.icon(field or "folder").pixmap(48, 48))
        self._write(painter, self.card["topic"], QRect(90, self.LINE - 38, w - 270, 26), True, "text", 18, Qt.AlignLeft)
        heart = self.icon("heart").pixmap(32, 32)
        for number in range(len(STRONG)):
            painter.setOpacity(1 if number < hearts(self.card["stability"]) else 0.22)
            painter.drawPixmap(28 + number * 33, h - 52, heart)
        painter.setOpacity(1)
        source = plain(self.card["source"])[0] if self.answered else self.card["stage"]
        self._write(painter, source, QRect(204, h - 46, w - 234, 20), False, "subtle", 14, Qt.AlignRight)

    @staticmethod
    def _write(painter, text, place, bold, ink, size, line=None):
        """line: where to put the text if it must stay on one line."""
        painter.setFont(font(size, bold))
        painter.setPen(INK[ink])
        if line:
            painter.drawText(place, line, painter.fontMetrics().elidedText(text, Qt.ElideRight, place.width()))
        else:
            painter.drawText(QRectF(place), text, WRAP)


class Curve(QWidget):
    """How likely the card is still known: since its first review, and after the answer that would be given now."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(69 * U)
        self.past, self.next, self.now = [], None, None

    def show_curve(self, past, following, now):
        """past: (time, stability) after each review; following: (stability, due) for an answer now, or None."""
        self.past, self.next, self.now = past, following, now
        self.update()

    def points(self, count):
        """For each column its time and recall from 0 to 1 (None before the first review), and the time of a column."""
        start = self.past[0][0] if self.past else self.now
        end = max(self.next[1], self.now + max((self.now - start) / 4, timedelta(days=7)))
        step = (end + (end - start) * 0.08 - start) / count
        steps = [*self.past, (self.now, self.next[0])]
        found = []
        for number in range(count):
            time = start + step * number
            last = next(((at, stability) for at, stability in reversed(steps) if at <= time), None)
            found.append((time, last and review.recall(last[1], (time - last[0]).total_seconds() / 86400)))
        return found, start, step

    def paintEvent(self, _event):
        painter = QPainter(self)
        w, h = self.width() // U, self.height() // U
        framed(painter, 0, 0, w, h, "g")
        if not self.next:
            return
        left, top, wide, high = 34, 12, w - 50, h - 32
        lamp(painter, QRect(9 * U, 9 * U, (w - 18) * U, (h - 18) * U), "g")
        found, start, step = self.points(wide)
        low = min(0.7, min(value for _, value in found if value is not None) - 0.03)

        def level(value):
            return top + round((1 - value) / (1 - low) * high)

        def dot(x, y, ink, tall=1):
            painter.fillRect((left + x) * U, y * U, U, tall * U, INK[ink])
        for x in range(0, wide, 3):
            dot(x, level(review.TARGET), "r")
        today = round((self.now - start) / step)
        for y in range(top, top + high + 1, 2):
            dot(today, y, "k")
        before = None
        for x, (time, value) in enumerate(found):
            if value is None:
                continue
            y = level(value)
            first, last = (y, y) if before is None else (min(before, y), max(before, y))
            future = time > self.now
            under = QColor(INK["y" if future else "g"])
            under.setAlphaF(0.12 if future else 0.2)
            painter.fillRect((left + x) * U, y * U, U, (top + high - y) * U, under)
            if not future or x % 6 < 4 or last - first > 1:
                dot(x, first, "y" if future else "g", last - first + 2)
            before = y
        due = min(round((self.next[1] - start) / step), wide - 1)
        painter.drawPixmap((left + due) * U - 8, (top + high) * U + 3, theme.symbol("star").pixmap(16, 16))
        painter.setFont(font(12))
        painter.setPen(INK["text"])
        for value in (1, review.TARGET):
            painter.drawText(QRect(9 * U, (level(value) - 3) * U, 23 * U, 8 * U), Qt.AlignRight | Qt.AlignVCenter,
                             f"{value:.0%}")
        place = (h - 18) * U
        painter.drawText(QRect((left + today) * U + 3, place, 90, 8 * U), Qt.AlignLeft | Qt.AlignVCenter, "now")
        if due - today > 50:
            painter.drawText(QRect((left + due) * U - 212, place, 200, 8 * U),
                             Qt.AlignRight | Qt.AlignVCenter, "next review")
