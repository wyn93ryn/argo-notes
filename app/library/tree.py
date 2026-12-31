"""The tree of the Library and of the Notebook: categories and folders that open and close. Categories can be dragged into another order,
and what is in them into other folders, playlists or categories."""
import re
import unicodedata

from look.theme import U
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QDrag, QDragLeaveEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QTreeWidget,
    QTreeWidgetItem,
)

KIND, VALUE, SYMBOL = Qt.UserRole, Qt.UserRole + 1, Qt.UserRole + 2
# Kinds of rows: "section" and "playlist" only hold others, "folder" is one in notes/,
# "page" is a file in the vault, "lesson" a lesson's id, and "nothing" a line of text.
HOLDERS = ("section", "folder", "playlist")


def key(item):
    return (item.data(0, KIND), item.data(0, VALUE)) if item else None


def place_of(item):
    """The key of a row and of the one above it. A page with two fields is there twice."""
    return key(item), key(item.parent()) if item else None


def renamed(name, old, new):
    """The key "folder:<path>" after a folder got another path."""
    old = f"folder:{old}"
    return f"folder:{new}{name[len(old):]}" if name == old or name.startswith(f"{old}/") else name


def _by_name(row):
    """Letters in any case, and 2 before 10."""
    parts = re.split(r"([0-9]+)", unicodedata.normalize("NFC", row[1]).casefold())
    return [int(x) if i % 2 else x for i, x in enumerate(parts)]


def in_order(rows, descending=False, depth=1):
    """The rows from this depth on by name, each with those below it. Folders and playlists come first."""
    groups = []
    for row in rows:
        if row[0] <= depth or not groups:
            groups.append([row])
        else:
            groups[-1].append(row)
    if groups and groups[0][0][0] < depth:  # the row that holds these
        return groups[0][:1] + in_order(rows[1:], descending, depth)
    groups.sort(key=lambda group: _by_name(group[0]), reverse=descending)
    groups.sort(key=lambda group: group[0][2] not in ("folder", "playlist"))
    return [row for group in groups for row in (group[0], *in_order(group[1:], descending, depth + 1))]


class Tree(QTreeWidget):
    dropped = Signal(str, str, str)  # a row, the one it was in, and the one it goes into, each as "kind:value"
    rearranged = Signal(str, str)  # a category, and the one it was dropped above, or "" for the end
    toggled = Signal()  # self.changed is different

    def __init__(self, symbol, icon, changed=()):
        """symbol(kind, value, label, that of the row above) names the picture of a row that holds others, and
        icon(name) gives it. changed: the rows not open or closed as by default."""
        super().__init__()
        self.symbol, self.icon, self.changed = symbol, icon, set(changed)
        self.rows = []  # (depth, label, kind, value)
        self.marks, self.drawn = {}, None  # pictures of rows that hold no others, by value; and what is shown
        self.dragged = self.target = None
        self.goal = None  # while a row is dragged: the frame around the one that would take it
        self.pressed = (None, None)  # as from place_of(), the row the mouse went down on
        self.grip = None  # where it did, if that row can be dragged
        self.before = None  # what was selected then, as from chosen()
        self.gap = None  # while a category is dragged: the number of the category it would go above
        self.setHeaderHidden(True)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerItem)
        self.setExpandsOnDoubleClick(False)  # a click does it
        self.setDragDropMode(QAbstractItemView.InternalMove)
        self.setDropIndicatorShown(False)  # paintEvent does it
        self.setAutoExpandDelay(600)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.itemClicked.connect(lambda item, _: item.childCount() and item.setExpanded(not item.isExpanded()))
        self.itemExpanded.connect(self._note)
        self.itemCollapsed.connect(self._note)

    def items(self):
        found, waiting = [], [self.topLevelItem(i) for i in reversed(range(self.topLevelItemCount()))]
        while waiting:
            item = waiting.pop()
            found.append(item)
            waiting += [item.child(i) for i in reversed(range(item.childCount()))]
        return found

    def fill(self, rows, selected=None):
        """Show these rows. selected: the key of a row and of the one above it in the tree."""
        self.rows, self.drawn = rows, (rows, dict(self.marks))
        self.blockSignals(True)
        self.clear()
        above = []
        for depth, label, kind, value in rows:
            item = QTreeWidgetItem([label])
            item.setToolTip(0, label)
            item.setData(0, KIND, kind)
            item.setData(0, VALUE, value)
            del above[depth:]
            if kind in HOLDERS:
                symbol = self.symbol(kind, value, label, above[-1].data(0, SYMBOL) if above else "")
                item.setData(0, SYMBOL, symbol)
                item.setIcon(0, self.icon(symbol))
            elif value in self.marks:
                item.setIcon(0, self.icon(self.marks[value]))
            flags = Qt.ItemIsEnabled
            if kind in ("folder", "page", "lesson"):
                flags |= Qt.ItemIsSelectable
            if kind in HOLDERS:
                flags |= Qt.ItemIsDropEnabled
            if kind != "nothing":
                flags |= Qt.ItemIsDragEnabled
            item.setFlags(flags)
            if above:
                above[-1].addChild(item)
            else:
                self.addTopLevelItem(item)
            above.append(item)
        items = self.items()
        if selected and (item := self._same(items, *selected)):
            self.setCurrentItem(item)
        for item in items:  # after the selection, which opens the folders around it
            if item.childCount():
                item.setExpanded(self._open(item))
        self.blockSignals(False)

    def chosen(self):
        """What fill() takes to select the same row again."""
        return next((place_of(x) for x in self.selectedItems()), None)

    def refill(self, rows):
        """Show these rows; the selection and the place stay."""
        if (rows, self.marks) == self.drawn:
            return
        selected, others = self.chosen(), [place_of(x) for x in self.selectedItems()]
        item, seen = self.itemAt(1, 1), []
        while item:
            seen.append(place_of(item))
            item = self.itemBelow(item)
        self.fill(rows, selected)
        self.doItemsLayout()  # else the scroll bar does not know the new length yet
        items = self.items()
        self.blockSignals(True)
        for place in others[1:]:
            if item := self._same(items, *place):
                item.setSelected(True)
        self.blockSignals(False)
        for place in seen:
            item = self._same(items, *place)
            if item and self._visible(item):
                self.scrollToItem(item, QAbstractItemView.PositionAtTop)
                break

    def redraw(self):
        """The symbols are others; the selection and the place stay."""
        self.drawn = None
        self.refill(self.rows)

    def show_row(self, kind, value, parent=None):
        """Select a row, opening the folders around it, without a signal that it was chosen."""
        item = self._same(self.items(), (kind, value), parent)
        if not item:
            return
        above = item.parent()
        while above:
            above.setExpanded(True)
            above = above.parent()
        if item.flags() & Qt.ItemIsSelectable:
            self.blockSignals(True)
            self.setCurrentItem(item)
            self.blockSignals(False)
        self.scrollToItem(item)

    def moved(self, old, new):
        """A folder has another path: it and those in it stay open or closed."""
        self.changed = {renamed(x, old, new) for x in self.changed}

    @staticmethod
    def _same(items, wanted, parent):
        """A page with two fields is there twice: prefer the one below the same row."""
        same = [x for x in items if key(x) == wanted]
        return next((x for x in same if key(x.parent()) == parent), same[0] if same else None)

    @staticmethod
    def _visible(item):
        while item := item.parent():
            if not item.isExpanded():
                return False
        return True

    # Open or closed: at first only the outermost rows are open
    def _open(self, item):
        return (item.parent() is None) != (":".join(key(item)) in self.changed)

    def _note(self, item):
        if item.isExpanded() != self._open(item):
            self.changed ^= {":".join(key(item))}
            self.toggled.emit()

    # Dragging. Qt's own way would move the row itself, also when the file cannot be moved.
    def mousePressEvent(self, event):
        place = event.position().toPoint()
        item = self.itemAt(place)
        self.pressed, self.before = place_of(item), self.chosen()
        draggable = item and item.flags() & Qt.ItemIsDragEnabled
        self.grip = place if draggable and event.button() == Qt.LeftButton else None
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        """Qt drags only rows that can be selected, which categories and playlists cannot."""
        if self.grip is None or not event.buttons() & Qt.LeftButton:
            super().mouseMoveEvent(event)
        elif (event.position().toPoint() - self.grip).manhattanLength() >= QApplication.startDragDistance():
            self.grip = None
            self.startDrag(Qt.MoveAction)

    def startDrag(self, _actions):
        item = self._same(self.items(), *self.pressed)
        if not item or not item.flags() & Qt.ItemIsDragEnabled:
            return
        if not item.parent() and item.data(0, KIND) in ("section", "folder"):
            self._drag_category(item)
            return
        self.dragged, self.target = place_of(item), None
        drag = QDrag(self)
        drag.setMimeData(self.mimeData([item]))
        drag.setPixmap(self.viewport().grab(self.visualItemRect(item)))
        try:
            drag.exec(Qt.MoveAction)
        finally:
            (dragged, origin), self.dragged = self.dragged, None
            self._show_goal(None)
        if self.target:
            self.dropped.emit(":".join(dragged), ":".join(origin), self.target)

    def _drag_category(self, item):
        """All categories are closed meanwhile, so that they fit beside each other."""
        pixmap = self.viewport().grab(self.visualItemRect(item))
        name, rows, selected = ":".join(key(item)), self.rows, self.before
        drag = QDrag(self)
        drag.setMimeData(self.mimeData([item]))
        drag.setPixmap(pixmap)
        self.gap, self.target = -1, None
        self.blockSignals(True)
        self.collapseAll()
        self.blockSignals(False)
        try:
            drag.exec(Qt.MoveAction)
        finally:
            self.gap = None
            self.fill(rows, selected)
        if self.target is not None:
            self.rearranged.emit(name, self.target)
        if item := next((x for x in self.items() if ":".join(key(x)) == name), None):
            self.scrollToItem(item)

    def _gap_at(self, place):
        return sum(self.visualItemRect(self.topLevelItem(i)).center().y() < place.y()
                   for i in range(self.topLevelItemCount()))

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.goal:
            painter = QPainter(self.viewport())
            color, (x, y, w, h) = self.palette().highlight().color(), self.goal.getRect()
            for part in ((x + U, y, w - 2 * U, U), (x + U, y + h - U, w - 2 * U, U), (x, y + U, U, h - 2 * U), (x + w - U, y + U, U, h - 2 * U)):
                painter.fillRect(*part, color)  # no corners, as on every box
            painter.end()
        if self.gap is not None and self.gap >= 0:
            last = self.gap == self.topLevelItemCount()
            rect = self.visualItemRect(self.topLevelItem(self.gap - last))
            y = max(rect.bottom() if last else rect.top(), 1)
            painter = QPainter(self.viewport())
            painter.fillRect(0, max(y - U, 0), self.viewport().width(), 2 * U, self.palette().highlight().color())
            painter.end()

    def dragLeaveEvent(self, event):
        super().dragLeaveEvent(event)
        self._show_goal(None)
        if self.gap is not None:
            self.gap = -1

    def goal_at(self, place):
        """The row that takes what is dragged when it is dropped here, or None."""
        item = self.itemAt(place)
        if item and item.data(0, KIND) in ("page", "lesson"):
            item = item.parent()
        if not item or not self.dragged:
            return None
        dragged, origin = self.dragged
        above = item
        while above:
            if key(above) == dragged:  # a folder cannot go into itself
                return None
            above = above.parent()
        kind, value = key(item)
        if dragged[0] in ("lesson", "playlist"):
            takes = kind == "playlist" or (kind, value) == ("section", "lessons")
        elif dragged[1].startswith("notes/") and not (origin and origin[0] == "section"):
            takes = kind == "folder"
        else:
            takes = kind == "section" and value != "lessons"
        return item if takes and (kind, value) != origin else None

    def _show_goal(self, item):
        self.goal = self.visualItemRect(item) if item else None
        self.viewport().update()

    def dragMoveEvent(self, event):
        if self.gap is not None:
            self.gap = self._gap_at(event.position().toPoint())
            self.viewport().update()
            event.setDropAction(Qt.MoveAction)
            event.accept()
            return
        super().dragMoveEvent(event)  # scrolls and opens folders
        goal = self.goal_at(event.position().toPoint()) if event.source() is self else None
        self._show_goal(goal)
        if goal:
            event.setDropAction(Qt.MoveAction)
            event.accept()
        else:
            event.ignore()

    def dropEvent(self, event):
        if self.gap is not None:
            item = self.topLevelItem(self._gap_at(event.position().toPoint()))
            self.target = ":".join(key(item)) if item else ""
        else:
            goal = self.goal_at(event.position().toPoint()) if event.source() is self else None
            self.target = ":".join(key(goal)) if goal else None
        event.setDropAction(Qt.MoveAction)
        event.accept()
        super().dragLeaveEvent(QDragLeaveEvent())  # ends the scrolling
