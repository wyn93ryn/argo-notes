"""The sea behind the head of the Library: far things blurred, near ones sharp, and light that glows."""
import random

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPixmap,
    QRadialGradient,
)
from PySide6.QtWidgets import QWidget

from look import theme
from look.theme import INK, mix

U = theme.U


def faded(color, alpha):
    color = QColor(color)
    color.setAlphaF(alpha)
    return color


def _layer(w, h):
    image = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    return image


def _blurred(image, by):
    """Out of focus, as what is far away."""
    small = image.scaled(max(image.width() // by, 1), max(image.height() // by, 1), Qt.IgnoreAspectRatio,
                         Qt.SmoothTransformation)
    return small.scaled(image.size(), Qt.IgnoreAspectRatio, Qt.SmoothTransformation)


def _glow(painter, x, y, radius, color, alpha):
    light = QRadialGradient(QPointF(x, y), radius)
    light.setColorAt(0, faded(color, alpha))
    light.setColorAt(0.35, faded(color, alpha * 0.4))
    light.setColorAt(1, faded(color, 0))
    painter.fillRect(QRectF(x - radius, y - radius, 2 * radius, 2 * radius), light)


def _hills(painter, w, base, high, color, chance):
    """Islands on the horizon, in steps."""
    x = 0
    while x < w:
        wide, tall = chance.randint(40, 110), chance.randint(high // 2, high)
        for i in range(0, wide, 2):
            up = round(tall * (1 - (2 * i / wide - 1) ** 2) + chance.random() * 2)
            painter.fillRect(x + i, base - up, 2, up, color)
        x += wide + chance.randint(20, 120)


CORAL = (".x...x", ".x.x.x", ".xxx.x", "..xxxx", "...xx.", "...x..", "...x..")
SPRIG = ("x.x", "xxx", ".x.", ".x.")


def _bands(painter, w, top, bottom, one, other, number):
    """From one color to another in flat steps, as few colors would have it."""
    for i in range(number):
        first = top + (bottom - top) * i // number
        painter.fillRect(0, first, w, bottom - first, mix(one, other, i / (number - 1)))


def _figure(painter, x, y, rows, color):
    """A small figure by the rules of scripts/hd_art.py: flat, with an outline."""
    dots = {(x + i, y + j) for j, row in enumerate(rows) for i, dot in enumerate(row) if dot == "x"}
    for i, j in dots:
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if (i + dx, j + dy) not in dots:
                painter.fillRect(i + dx, j + dy, 1, 1, INK["k"])
    for i, j in dots:
        painter.fillRect(i, j, 1, 1, color)


def paint(w, h, dark):
    """The scene as an image of this many screen pixels. The text on it must stay easy to read."""
    chance = random.Random(7)  # the same sea every time
    pw, ph = max(w // U, 2), max(h // U, 2)
    horizon, sun_x = round(ph * 0.58), round(pw * 0.78)
    sun_y = round(ph * (0.27 if dark else 0.42))
    base, glow = INK["base"], INK["gold"] if not dark else INK["text"]
    warm = mix(base, INK["rose"] if not dark else INK["iris"], 0.3)
    far = _layer(pw, ph)
    painter = QPainter(far)
    _bands(painter, pw, 0, horizon, base, warm, 9)
    if dark:
        for _ in range(pw // 7):
            painter.fillRect(chance.randrange(pw), chance.randrange(max(horizon - 6, 1)), 1, 1, faded(INK["text"], chance.choice((0.25, 0.4, 0.7))))
    size = 9 if dark else 12
    painter.setPen(Qt.NoPen)
    painter.setBrush(mix(glow, INK["light"], 0.45))
    painter.drawEllipse(sun_x - size, sun_y - size, 2 * size, 2 * size)
    if dark:  # craters
        for x, y, r in ((-4, -3, 2), (3, 2, 3), (2, -5, 1)):
            painter.setBrush(mix(glow, INK["iris"], 0.35))
            painter.drawEllipse(sun_x + x - r, sun_y + y - r, 2 * r, 2 * r)
    puff = faded(mix(INK["light"], warm, 0.3), 0.13 if dark else 0.62)
    for _ in range(max(pw // 90, 1)):  # clouds, flat below
        x, y = chance.randrange(pw), chance.randrange(2, max(horizon - 20, 3))
        for i, (left, wide) in enumerate(((9, 8), (7, 13), (2, 21), (0, 26), (0, 26))):
            painter.fillRect(x + left, y + i, wide, 1, puff)
    painter.end()
    islands = _layer(pw, ph)
    painter = QPainter(islands)
    _hills(painter, pw, horizon, 14, mix(warm, INK["k"], 0.22 if dark else 0.13), chance)
    painter.end()
    near = _layer(pw, ph)
    painter = QPainter(near)
    _bands(painter, pw, horizon, ph, mix(warm, INK["foam"], 0.3), mix(base, INK["pine"], 0.34 if dark else 0.42), 6)
    for _ in range(pw * (ph - horizon) // 130):  # waves, longer when nearer
        y = chance.randrange(horizon + 1, max(ph, horizon + 2))
        long = 2 + (y - horizon) // 4
        painter.fillRect(chance.randrange(pw), y, long * 2, 1, faded(INK["light"], 0.14 if dark else 0.45))
    for y in range(horizon + 1, ph):  # the light's path on the water
        spread = 5 + (y - horizon) // 2
        for _ in range(3):
            painter.fillRect(sun_x + chance.randint(-spread, spread) - 3, y, chance.randint(2, 7), 1, faded(glow, 0.45))
    painter.end()
    front = _layer(max(pw // 2, 1), max(ph // 2, 1))  # near things have dots as large as those of the mascot
    painter = QPainter(front)
    low = front.height()
    rock = mix(INK["pine"], INK["dark"], 0.45)
    _figure(painter, 1, low - 11, CORAL, INK["love"])
    _figure(painter, 34, low - 8, SPRIG, INK["gold"])
    for y, wide in ((4, 37), (3, 39), (2, 40), (1, 42)):  # the ledge the mascot stands on
        painter.fillRect(0, low - y, wide + 1, 1, INK["k"])
        painter.fillRect(0, low - y, wide, 1, mix(rock, INK["foam"], 0.35) if y == 4 else rock)
    painter.end()

    whole = QImage(w, h, QImage.Format_RGB32)
    whole.fill(base)
    painter = QPainter(whole)
    everything = QRect(0, 0, pw * U + U, ph * U + U)
    painter.drawImage(everything, far)
    painter.setRenderHint(QPainter.SmoothPixmapTransform)
    painter.drawImage(everything, _blurred(islands, 3))
    painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
    painter.drawImage(everything, near)
    mist = QLinearGradient(0, (horizon - 8) * U, 0, (horizon + 10) * U)  # hides where sea and sky meet
    mist.setColorAt(0, faded(warm, 0))
    mist.setColorAt(0.5, faded(mix(warm, INK["light"], 0.12 if dark else 0.5), 0.6))
    mist.setColorAt(1, faded(warm, 0))
    painter.fillRect(0, (horizon - 8) * U, w, 18 * U, mist)
    ship = theme.symbol("ship").pixmap(32, 32).toImage()
    painter.drawImage(QPointF(w * 0.6, horizon * U - 27), _blurred(ship, 2))
    _glow(painter, sun_x * U, sun_y * U, h * 1.1, glow, 0.5 if dark else 0.6)
    painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
    painter.drawImage(QRect(0, h - low * 2 * U, front.width() * 2 * U, low * 2 * U), front)
    painter.end()
    return whole


class Scene(QWidget):
    """A widget with the sea behind what is in it."""

    def __init__(self):
        super().__init__()
        self.view = None  # the picture and what it was made for

    def paintEvent(self, _event):
        made_for = (self.size(), theme.shade())
        if not self.view or self.view[0] != made_for:
            self.view = made_for, QPixmap.fromImage(paint(self.width(), self.height(), theme.night()))
        painter = QPainter(self)
        painter.drawPixmap(0, 0, self.view[1])
        painter.end()
