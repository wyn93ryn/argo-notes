"""A sheet of square cells to write in, tick, stamp with symbols, merge and frame, with the keys of a spreadsheet.

Here is what the user does with keys, mouse and menus; editing.py changes the sheet, painting.py shows it.
"""
from datetime import date, datetime

from look import film, theme
from look.theme import INK
from markup import journal, styles, symbols
from PySide6.QtCore import (
    QEvent,
    QPoint,
    QRect,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QFontMetrics,
    QIcon,
    QKeySequence,
)
from PySide6.QtWidgets import QAbstractScrollArea, QFrame, QLineEdit, QMenu

from planner import model
from planner.editing import Editing
from planner.model import COLORS, COLUMNS, ROWS, STYLES, Cell, Sheet
from planner.painting import Painting, light_sample, sample, side

SIDES = {"box": "Box around", "all": "All lines", "above": "Above", "below": "Below", "left": "Left", "right": "Right", "none": "No lines"}
COVER = "Shift+F8"  # the key that puts the cellophane over the chosen squares
ERASE = "Ctrl+Delete"  # the key that empties the chosen squares of all
STEPS = {Qt.Key_Left: (0, -1), Qt.Key_Right: (0, 1), Qt.Key_Up: (-1, 0), Qt.Key_Down: (1, 0)}


def show(menu, place):
    """Let the user choose from a menu, then forget it."""
    menu.exec(place)
    menu.deleteLater()


class Writer(QLineEdit):
    """It has the keyboard all the time, also while cells are only chosen, so that the first letter typed is not lost,
    not even one that an input method is still putting together, as for Korean. Until then it is out of sight."""

    def __init__(self, sheet):
        super().__init__(sheet.viewport())
        self.sheet, self.writing = sheet, False
        self.hide_away()

    def hide_away(self):
        self.writing = False
        self.clear()
        self.setGeometry(-1000, -100, 100, 20)

    def event(self, event):
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Tab, Qt.Key_Backtab) and self.sheet.tab(event.key() == Qt.Key_Tab):
            return True
        return super().event(event)

    def keyPressEvent(self, event):
        if self.sheet.key(event):
            event.accept()
            return
        if not self.writing:
            if not event.text() or not event.text().isprintable() or event.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
                event.ignore()
                return
            self.sheet.write("")
        super().keyPressEvent(event)

    def inputMethodEvent(self, event):
        if not self.writing and (event.preeditString() or event.commitString()):
            self.sheet.write("")
        super().inputMethodEvent(event)

    def focusOutEvent(self, event):
        if event.reason() != Qt.PopupFocusReason:
            self.sheet.finish()
        super().focusOutEvent(event)
        self.sheet.viewport().update()

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.sheet.viewport().update()


class Grid(Painting, Editing, QAbstractScrollArea):
    changed = Signal()  # something on the sheet, also while writing
    chosen = Signal()  # other cells
    told = Signal(str)  # why something could not be done

    def __init__(self):
        super().__init__(frameShape=QFrame.NoFrame)
        self.sheet, self.covered = Sheet(), {}
        self.active, self.end = (0, 0), (0, 0)  # where the choice began, and its other corner
        self.film, self.peek = None, False  # the cellophane; whether it is lifted from the active cell
        self.pen = ("thin", "ink")
        self.last = ""  # the symbol put last
        self.source = self.goal = None  # while an arrow is drawn: where it begins, and the cell under the mouse
        self.day, self.clock = date.today(), datetime.now  # for the stamps
        self.before, self.after = [], []  # sheets, to undo and redo
        self.pressed = None  # the box of a task under the mouse button, or "drag"
        self.writer = Writer(self)
        self.writer.textEdited.connect(lambda: (self._fit(), self.changed.emit()))
        self.setFocusProxy(self.writer)
        self.viewport().setFocusProxy(self.writer)
        self.viewport().setMouseTracking(False)
        for bar in (self.horizontalScrollBar(), self.verticalScrollBar()):
            bar.setSingleStep(1)
            bar.valueChanged.connect(self._scrolled)
        self.setMinimumSize(480, 300)
        self.dress()

    # Looks
    def dress(self):
        side.cache_clear()
        self.head = QFontMetrics(self._small()).horizontalAdvance("200") + 10, side()  # the width and height of the names
        self.bullets = {sign: theme.bullet(name) for sign, (_, name, _) in journal.BULLETS.items()}
        self.letters = {done: theme.text_font(13) for done in (False, True)}
        self.letters[True].setStrikeOut(True)
        self.writer.setFont(self.letters[False])
        self.writer.setStyleSheet(f"QLineEdit {{ border: 0; border-image: none; background: {INK['surface'].name()}; padding: 0 2px; "
                                  f"min-height: 0; color: {INK['text'].name()}; }}")
        self._bars()
        self._fit()
        self.viewport().update()

    def _small(self):
        return theme.font(max(round(side() * 0.52), 11))

    def _bars(self):
        (wide, high), size = self.head, side()
        columns, rows = (self.viewport().width() - wide) // size, (self.viewport().height() - high) // size
        self.horizontalScrollBar().setPageStep(max(columns, 1))
        self.verticalScrollBar().setPageStep(max(rows, 1))
        self.horizontalScrollBar().setRange(0, max(COLUMNS - columns, 0))
        self.verticalScrollBar().setRange(0, max(ROWS - rows, 0))

    def _scrolled(self):
        self._fit()
        self.viewport().update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._bars()
        self._fit()

    def spot(self, row, column):
        """The corner of a square on the screen."""
        (wide, high), size = self.head, side()
        return QPoint(wide + (column - self.horizontalScrollBar().value()) * size, high + (row - self.verticalScrollBar().value()) * size)

    def rect_of(self, box):
        top, left, bottom, right = box
        return QRect(self.spot(top, left), self.spot(bottom + 1, right + 1) - QPoint(1, 1))

    def square(self, place):
        """The square at a point of the screen; -1 in the names of rows or columns."""
        (wide, high), size = self.head, side()
        row = (place.y() - high) // size + self.verticalScrollBar().value() if place.y() >= high else -1
        column = (place.x() - wide) // size + self.horizontalScrollBar().value() if place.x() >= wide else -1
        return min(row, ROWS - 1), min(column, COLUMNS - 1)

    def lay(self, film):
        """Put this cellophane over the cells, on or off. It is lifted from a cell that is chosen after that."""
        self.film = film
        film.changed.connect(self.cover_all)

    def cover_all(self):
        self.peek = False
        self.viewport().update()

    def erase(self):
        """Take away all that is in the chosen squares, so that they are as on a new page."""
        self.finish()  # so that Undo also brings back what was being written
        self.change(lambda sheet: sheet.wipe(self.box()))

    def cover_chosen(self):
        """Put the cellophane over the chosen squares, with all that is in them."""
        self.finish()
        self.change(lambda sheet: sheet.lay(self.box()))
        self.film.turn(True)

    def uncover_chosen(self):
        self.change(lambda sheet: sheet.uncover(self.box()))

    def uncover_page(self):
        self.change(lambda sheet: sheet.covers.clear())

    def fill_covers(self, menu):
        """What the cellophane can do with whole squares."""
        menu.addSection("Whole squares")
        top, left, bottom, right = self.box()
        menu.addAction(f"Cover the chosen squares\t{COVER}", self.cover_chosen)
        menu.addAction("Uncover the chosen squares", self.uncover_chosen).setEnabled(
            any(top <= r <= bottom and left <= c <= right for r, c in self.sheet.covers))
        menu.addAction("Uncover the whole page", self.uncover_page).setEnabled(bool(self.sheet.covers))
        whole = menu.addAction("Styles hide their whole square")
        whole.setCheckable(True)
        whole.setChecked(self.film.whole)
        whole.toggled.connect(self.film.hide_whole)

    def _extent(self, at):
        """The squares of a cell, also those that its text runs into."""
        cell = self.sheet.cells[at]
        return {(r, c) for r in range(at[0], at[0] + cell.rows) for c in range(at[1], at[1] + max(cell.columns, self._width(at)))}

    def _under(self, at):
        """Whether the cellophane is over all of this cell, lifted or not."""
        if not (self.film and self.film.on):
            return False
        cell, covers = self.sheet.cells[at], self.sheet.covers
        return bool(covers) and any((r, c) in covers for r in range(at[0], at[0] + cell.rows) for c in range(at[1], at[1] + cell.columns)) or (
            self.film.whole and any(self.film.covers(x[2]) for x in film.parse(cell.text)[1]))

    def _lifted(self):
        """The squares from which the cellophane is lifted: the cell that was clicked, or that is written in."""
        if not (self.peek or self.writer.writing) or self.active != self.end:
            return set()
        row, column = self.active
        if self.active in self.sheet.cells:
            return self._extent(self.active)
        before = max((c for r, c in self.sheet.cells if r == row and c < column), default=None)  # its text may run on to here
        if before is not None and self._under((row, before)) and self.active in (found := self._extent((row, before))):
            return found
        return {self.active}

    def hidden(self):
        """The cells that cannot be seen now, and all squares that are covered."""
        if not (self.film and self.film.on) or not (self.sheet.covers or self.film.whole):
            return set(), set()
        lifted, cells, squares = self._lifted(), set(), set(self.sheet.covers)
        for at in self.sheet.cells:
            if self._under(at) and at not in lifted:
                cells.add(at)
                squares |= self._extent(at)
        return cells, squares - lifted

    def _hides(self, at):
        """The parts of a cell's text that the cellophane hides now, if not the whole cell is hidden."""
        if not (self.film and self.film.on) or self.peek and at == self.active == self.end:
            return []
        return [x[:2] for x in film.parse(self.sheet.cells[at].text)[1] if self.film.covers(x[2])]

    # What is chosen
    def box(self):
        (a, b), (c, d) = self.active, self.end
        return self.sheet.grow((min(a, c), min(b, d), max(a, c), max(b, d)))

    def cell(self):
        return self.sheet.cells.get(self.active, Cell())

    def choose(self, at, end=None):
        """Choose a cell, or all from it to another square."""
        self.finish()
        self.active = self.covered.get(at, at)
        self.end = end or self.active
        self.peek = True
        self._tell()
        self.see(self.end)

    def _tell(self):
        here = self.cell()
        self.writer.setAccessibleName(f"{model.area(*self.box())} {journal.BULLETS[here.sign][0].lower() + ' ' if here.sign else ''}"
                                      f"{here.symbol} {here.text}")
        self.viewport().update()
        self.chosen.emit()

    def see(self, at):
        for bar, value in ((self.verticalScrollBar(), at[0]), (self.horizontalScrollBar(), at[1])):
            bar.setValue(max(min(bar.value(), value), value - bar.pageStep() + 1))

    def step(self, down, across, more=False):
        """To the next cell; more: choose up to it."""
        if more:
            before, (row, column) = self.box(), self.end
            while self.box() == before:
                row, column = row + down, column + across
                if not (0 <= row < ROWS and 0 <= column < COLUMNS):
                    break
                self.end = row, column
            self._tell()
            self.see(self.end)
            return
        cell, (row, column) = self.cell(), self.active
        row += cell.rows if down > 0 else down
        column += cell.columns if across > 0 else across
        if 0 <= row < ROWS and 0 <= column < COLUMNS:
            self.choose((row, column))
        else:
            self.choose(self.active)

    def tab(self, on):
        """False at the edge, so that the keyboard can leave the sheet."""
        if not on and self.active[1] == 0 or on and self.active[1] + self.cell().columns >= COLUMNS:
            return False
        self.finish()
        self.step(0, 1 if on else -1)
        return True

    def key(self, event):
        """Do what a key means for the cells. False: it is for the writing."""
        key, shift = event.key(), bool(event.modifiers() & Qt.ShiftModifier)
        if self.source and key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Escape):
            self.connect_to(self.active) if key != Qt.Key_Escape else self.stop_arrow()
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            self.finish()
            self.step(-1 if shift else 1, 0)
        elif self.writer.writing:
            kind = next((x for x, keys in styles.KEYS.items() if QKeySequence(event.keyCombination()) == QKeySequence(keys)), None)
            if kind:
                self.restyle(kind)
            elif key == Qt.Key_Escape:
                self.cancel()
            elif key in (Qt.Key_Up, Qt.Key_Down):
                self.finish()
                self.step(*STEPS[key])
            else:
                return False
        elif key in STEPS and not event.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            self.step(*STEPS[key], more=shift)
        elif key in (Qt.Key_PageUp, Qt.Key_PageDown):
            by = self.verticalScrollBar().pageStep() * (1 if key == Qt.Key_PageDown else -1)
            row = max(min((self.end if shift else self.active)[0] + by, ROWS - 1), 0)
            self.choose(self.active, (row, self.end[1])) if shift else self.choose((row, self.active[1]))
        elif key == Qt.Key_Home:
            to = (0 if event.modifiers() & Qt.ControlModifier else (self.end if shift else self.active)[0], 0)
            self.choose(self.active, to) if shift else self.choose(to)
        elif key == Qt.Key_F2:
            self.write()
        elif key == Qt.Key_Delete and event.modifiers() & Qt.ControlModifier:
            self.erase()
        elif key in (Qt.Key_Delete, Qt.Key_Backspace):
            self.clear()
        elif key == Qt.Key_Escape:
            self.choose(self.active)
        elif key == Qt.Key_Space and self.tasks():
            self.tick(self.tasks())
        elif event.matches(QKeySequence.SelectAll):
            self.active, self.end = (0, 0), (ROWS - 1, COLUMNS - 1)
            self._tell()
        else:
            for kind, keys in styles.KEYS.items():
                if event.modifiers() == Qt.ControlModifier and QKeySequence(event.keyCombination()) == QKeySequence(keys):
                    self.restyle(kind)
                    return True
            for keys, action in ((QKeySequence.Copy, self.copy), (QKeySequence.Cut, self.cut), (QKeySequence.Paste, self.paste),
                                 (QKeySequence.Undo, self.undo), (QKeySequence.Redo, self.redo)):
                if event.matches(keys):
                    action()
                    return True
            if event.modifiers() == Qt.ControlModifier and key == Qt.Key_Y:
                self.redo()
                return True
            return False
        return True

    # The mouse
    def mousePressEvent(self, event):
        self.writer.setFocus(Qt.MouseFocusReason)
        if self.source:
            at = self.square(event.position().toPoint())
            self.connect_to(at) if event.button() == Qt.LeftButton and min(at) >= 0 else self.stop_arrow()
            self.pressed = None
            return
        if event.button() != Qt.LeftButton:
            return
        place = event.position().toPoint()
        row, column = self.square(place)
        shift = bool(event.modifiers() & Qt.ShiftModifier)
        self.pressed = None
        if row < 0 or column < 0:  # a whole column, a whole row, or all
            self.finish()
            start = self.active if shift else (max(row, 0), max(column, 0))
            self.active = (0 if row < 0 else start[0], 0 if column < 0 else start[1])
            self.end = (ROWS - 1 if row < 0 else row, COLUMNS - 1 if column < 0 else column)
            self._tell()
            return
        unseen = self.covered.get((row, column), (row, column)) in self.hidden()[0]  # a click only lifts it, and ticks nothing
        self.choose(self.active if shift else (row, column), (row, column) if shift else None)
        on_box = not shift and not unseen and self.cell().task is not None and self._box_of(self.active).contains(place)
        self.pressed = self.active if on_box else "drag"

    def mouseMoveEvent(self, event):
        if self.source:
            at = self.square(event.position().toPoint())
            self.goal = self.covered.get(at, at) if min(at) >= 0 else None
            self.viewport().update()
            return
        if not self.pressed or not event.buttons() & Qt.LeftButton:
            return
        place = event.position().toPoint()
        (wide, high), view = self.head, self.viewport()
        for bar, at, low, most in ((self.horizontalScrollBar(), place.x(), wide, view.width()),
                                   (self.verticalScrollBar(), place.y(), high, view.height())):
            bar.setValue(bar.value() + (at >= most) - (at < low))
        end = self.square(QPoint(max(min(place.x(), view.width() - 1), wide), max(min(place.y(), view.height() - 1), high)))
        if self.covered.get(end, end) != self.active or self.pressed == "drag":
            self.pressed = "drag"
            if end != self.end:
                self.end = end
                self._tell()

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            if self.pressed not in (None, "drag"):
                self.tick([self.pressed])
            self.pressed = None

    def mouseDoubleClickEvent(self, event):
        at = self.square(event.position().toPoint())
        if event.button() == Qt.LeftButton and min(at) >= 0:
            if self.covered.get(at, at) != self.active:
                self.choose(at)  # the first click was on another cell
            if self.cell().task is not None and self._box_of(self.active).contains(event.position().toPoint()):
                self.pressed = self.active  # two clicks on a box tick it twice
                return
            self.write()

    def contextMenuEvent(self, event):
        at = self.square(event.pos())
        if event.reason() == event.Reason.Keyboard:
            place = self.rect_of(self.box()).bottomLeft()
        elif min(at) < 0:
            return
        else:
            place = event.pos()
            top, left, bottom, right = self.box()
            if not (top <= at[0] <= bottom and left <= at[1] <= right):
                self.choose(at)
        self.finish()
        menu = QMenu(self)
        self.fill(menu)
        show(menu, self.viewport().mapToGlobal(place))

    # Menus
    def fill(self, menu):
        """All that can be done with the chosen cells."""
        menu.addAction("Write", self.write)
        menu.addAction("Take the task box away" if self._all_tasks() else "Task box", self.toggle_tasks)
        self.fill_bullets(menu.addMenu(QIcon(self.bullets["o"]), "Bullet"))
        self.fill_symbols(menu.addMenu(theme.symbol("star"), "Symbol"))
        film.fill_styles(menu.addMenu(film.sample("bold"), "Style"), self.restyle)
        menu.addSeparator()
        merged = any(self.sheet.cells[at].merged for at in self.sheet.inside(self.box()))
        menu.addAction("Merge", self.merge).setEnabled(self.can_merge())
        menu.addAction("Unmerge", self.split).setEnabled(merged)
        self.fill_lines(menu.addMenu(sample(self.pen), "Lines"))
        self.fill_lights(menu.addMenu(light_sample("gold", False), "Highlight"))
        if self.film:
            top, left, bottom, right = self.box()
            if any(top <= r <= bottom and left <= c <= right for r, c in self.sheet.covers):
                menu.addAction("Take the cellophane off", self.uncover_chosen)
            else:
                menu.addAction(f"Cover with cellophane\t{COVER}", self.cover_chosen)
        self.fill_map(menu.addMenu(theme.symbol("network"), "Mind map"))
        self.fill_stamps(menu.addMenu(theme.symbol("clock"), "Stamp"))
        menu.addSeparator()
        for label, action, keys in (("Cut", self.cut, QKeySequence.Cut), ("Copy", self.copy, QKeySequence.Copy),
                                    ("Paste", self.paste, QKeySequence.Paste), ("Clear", self.clear, QKeySequence.Delete)):
            made = menu.addAction(f"{label}\t{QKeySequence(keys).toString(QKeySequence.NativeText)}")
            made.triggered.connect(action)
        menu.addAction(f"Erase everything here\t{ERASE}", self.erase)
        for action in menu.actions():
            action.setIconVisibleInMenu(True)

    def fill_symbols(self, menu):
        def add(part, label, symbol):
            part.addAction(theme.symbol(symbol), label, lambda: self.stamp(symbol)).setIconVisibleInMenu(True)
        menu.clear()
        if any(self.sheet.cells[at].symbol for at in self.sheet.inside(self.box())):
            menu.addAction("Take away", lambda: self.stamp(""))
            menu.addSeparator()
        if self.last:
            add(menu, f"{symbols.SYMBOLS[self.last][1]} again", self.last)
            menu.addSeparator()
        for title, names in symbols.DAY.items():
            names = names.split()
            part = menu.addMenu(theme.symbol(names[0]), title)
            for symbol in names:
                add(part, symbols.SYMBOLS[symbol][1], symbol)
        symbols.fill(menu.addMenu("All symbols"), theme.symbol, add)

    def fill_lines(self, menu):
        menu.clear()
        for which, label in SIDES.items():
            menu.addAction(label, lambda which=which: self.draw(which))
        menu.addSeparator()
        for title, choices, at in (("Type", STYLES, 0), ("Color", COLORS, 1)):
            part = menu.addMenu(sample(self.pen), f"{title}: {self.pen[at]}")
            for choice in choices:
                pen = (choice, self.pen[1]) if at == 0 else (self.pen[0], choice)
                action = part.addAction(sample(pen), choice.capitalize(), lambda pen=pen: self._take_pen(pen))
                action.setIconVisibleInMenu(True)
                action.setCheckable(True)
                action.setChecked(pen == self.pen)

    def _take_pen(self, pen):
        """A pen for the next lines. Those already around the chosen cells take it at once."""
        self.pen = pen
        old = self.sheet.copy()
        top, left, bottom, right = self.box()
        for lines, low, side_ in ((self.sheet.above, bottom + 1, right), (self.sheet.left, bottom, right + 1)):
            lines.update({at: pen for at in lines if top <= at[0] <= low and left <= at[1] <= side_})
        places = set(self.places())
        self.sheet.arrows.update({ends: pen for ends in self.sheet.arrows if set(ends) <= places})
        if old != self.sheet:
            self._done(old)
        self.chosen.emit()
