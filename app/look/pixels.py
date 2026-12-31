"""Drawing in the pixel style of the mascot, and buttons that use it."""
from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QFontMetrics, QPainter
from PySide6.QtWidgets import QComboBox, QPushButton, QSizePolicy, QTabBar, QTabWidget

from look.theme import DOWN, INK, U, box, font, label_font, label_on


def _face(widget, painter, color, pressed):
    """The button without its label; returns the color for that and how far it is pressed down."""
    w, h = widget.width() // U, widget.height() // U
    live, fill = widget.isEnabled(), INK["overlay" if color == "w" else color] if widget.isEnabled() else INK["w"]
    if live and widget.underMouse() and not pressed:
        fill = fill.lighter(108)
    box(painter, 0, 0, w, h, "k" if live else "high")
    ring = live and widget.hasFocus()
    if ring:
        box(painter, 1, 1, w - 2, h - 2, "text" if color == "y" else "y")
    x = 2 if ring else 1
    if not live:
        box(painter, x, x, w - 2 * x, h - 2 * x, fill)
    else:  # a rounded face: light from above, shade below; the other way round when pressed
        light, dark = fill.lighter(118), fill.darker(128)
        box(painter, x, x, w - 2 * x, h - 2 * x, fill.darker(112) if pressed else dark)
        box(painter, x, x + (2 if pressed else 0), w - 2 * x, h - 2 * x - (2 if pressed else 3), fill)
        if not pressed:
            painter.fillRect((x + 4) * U, x * U, (w - 2 * x - 8) * U, U, light)
            painter.fillRect((x + 3) * U, (x + 2) * U, 2 * U, U, light)
    return (label_on(fill) if color != "w" else INK["text"]) if live else INK["muted"], U if pressed else 0


def _arrow(painter, right, middle, color):
    for y, row in enumerate(DOWN):
        for x, dot in enumerate(row):
            if dot == "k":
                painter.fillRect(right - (len(row) - x) * U, middle + (y - 1) * U, U, U, color)


class PixelButton(QPushButton):
    def __init__(self, text="", color="w"):
        super().__init__(text)
        self.color = color  # a letter of the palette
        self.retheme()
        self.setIconSize(QSize(16, 16))
        self.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)

    def retheme(self):
        self.setFont(label_font(True))

    def sizeHint(self):
        size = QFontMetrics(self.font()).size(0, self.text()) if self.text() else QSize(0, 0)
        wide = size.width() + 12 * U + (11 * U if self.menu() else 0)
        if not self.icon().isNull():
            wide += self.iconSize().width() + (3 * U if self.text() else 0)
        return QSize(-(-wide // U) * U, -(-max(size.height() + 9 * U, self.iconSize().height() + U) // U) * U)

    minimumSizeHint = sizeHint

    def paintEvent(self, _event):
        painter = QPainter(self)
        color, down = _face(self, painter, self.color, self.isDown() or self.isChecked())
        place = self.rect().adjusted(0, down, 0, down)
        if self.menu():
            _arrow(painter, self.width() - 6 * U, place.center().y(), color)
            place.setRight(place.right() - 11 * U)
        if not self.icon().isNull():
            size = self.iconSize()
            left = 6 * U if self.text() else (self.width() - size.width()) // 2
            painter.drawPixmap(left, place.center().y() - size.height() // 2 + 1, self.icon().pixmap(size))
            place.setLeft(left + size.width())
        painter.setPen(color)
        painter.setFont(self.font())
        painter.drawText(place, Qt.AlignCenter, self.text())


class PixelChoice(QComboBox):
    """A list to choose from that looks like the buttons."""

    def __init__(self):
        super().__init__()
        self.retheme()

    def retheme(self):
        self.setFont(label_font(True))

    def sizeHint(self):
        size = super().sizeHint()
        return QSize(size.width() + 16 * U, -(-(max(16, self.fontMetrics().height()) + 9 * U) // U) * U)

    def paintEvent(self, _event):
        painter = QPainter(self)
        color, _ = _face(self, painter, "w", False)
        picture, left = self.itemIcon(self.currentIndex()), 6 * U
        if not picture.isNull():
            painter.drawPixmap(left, (self.height() - 16) // 2, picture.pixmap(16, 16))
            left += 22
        painter.setPen(color)
        painter.setFont(self.font())
        place = QRect(left, 0, self.width() - left - 15 * U, self.height())
        painter.drawText(place, Qt.AlignVCenter, painter.fontMetrics().elidedText(self.currentText(), Qt.ElideRight, place.width()))
        _arrow(painter, self.width() - 6 * U, self.height() // 2, color)


class TabRow(QTabBar):
    """Tabs of one width, with bold letters larger than those of buttons where there is room. Beside them, room stays free for more tabs."""

    WIDEST = 120

    def __init__(self):
        super().__init__()
        self.room, self.spare = 0, 0  # for all tabs together; how many more tabs would fit

    def _needed(self):
        return max((self.fontMetrics().horizontalAdvance(self.tabText(x)) for x in range(self.count())), default=0) + 18  # the frame and the gap

    def tabSizeHint(self, number):
        size = super().tabSizeHint(number)
        size.setWidth(max(self._needed(), min(self.room // max(self.count() + self.spare, 1), self.WIDEST)))
        return size

    def fit(self, room):
        self.room, usual = room, label_font().pixelSize()
        for size, self.spare in ((usual + 3, 2), (usual + 3, 1), (usual + 1, 2), (usual, 2), (10, 2), (10, 0)):
            self.setFont(font(size, True))
            if self._needed() * (self.count() + self.spare) <= room:
                break
        self.setIconSize(self.iconSize())  # Qt measures the tabs again, also if the letters stay the same
        self.updateGeometry()


class PixelTabs(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setTabBar(TabRow())

    def retheme(self):
        corner = self.cornerWidget()
        self.tabBar().fit(self.width() - (corner.sizeHint().width() + 2 * U if corner else 0))

    def resizeEvent(self, event):
        self.retheme()
        super().resizeEvent(event)
