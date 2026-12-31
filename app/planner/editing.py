"""What changes the sheet: writing, undoing, merging, mind maps, highlights, stamps, and copying."""
import json
from dataclasses import replace

from look import theme
from markup import journal, styles
from PySide6.QtCore import (
    QLocale,
    QMimeData,
    Qt,
)
from PySide6.QtGui import (
    QGuiApplication,
    QIcon,
)

from planner import model
from planner.model import COLUMNS, ROWS, Cell, Sheet, one_line
from planner.painting import light_sample, side

KIND = "application/x-argo-cells"
LIGHTS = ("gold", "red", "teal", "blue", "ink")
BOX = (2, 8)  # the rows and columns of a new box of a mind map


class Editing:
    """The Grid as it is changed."""

    def show_sheet(self, sheet):
        self.writer.hide_away()
        self.stop_arrow()
        self.sheet, self.before, self.after = sheet, [], []
        self.covered = sheet.cover()
        self.active = self.end = (0, 0)
        self.peek = False
        self.horizontalScrollBar().setValue(0)
        self.verticalScrollBar().setValue(0)
        self._tell()

    def _done(self, old):
        """The sheet was changed; old is as it was."""
        self.before = [*self.before[-99:], old]
        self.after = []
        self._again()

    def _again(self):
        self.covered = self.sheet.cover()
        self.active = self.covered.get(self.active, self.active)
        self._tell()
        self.changed.emit()

    def change(self, action):
        self.finish()
        old = self.sheet.copy()
        action(self.sheet)
        if self.sheet != old:
            self._done(old)

    def undo(self):
        self.finish()
        if self.before:
            self.after.append(self.sheet)
            self.sheet = self.before.pop()
            self._again()

    def redo(self):
        self.finish()
        if self.after:
            self.before.append(self.sheet)
            self.sheet = self.after.pop()
            self._again()

    def write(self, text=None):
        """Write in the active cell: go on with what it has, or begin with this text."""
        if self.writer.writing:
            return
        self.stop_arrow()
        self.end = self.active
        self.see(self.active)
        self.writer.writing = True
        self.writer.setText(self.cell().text if text is None else text)
        self._fit()
        self.writer.setFocus()
        self._tell()

    def _fit(self):
        """Put the line of writing on its cell; it grows with the text."""
        if not self.writer.writing:
            return
        cell, size = self.cell(), side()
        row, column = self.active
        place = self.rect_of((row, column, row + cell.rows - 1, column + cell.columns - 1))
        shown = bool(cell.sign) + bool(cell.symbol)
        left = place.left() + shown * size + 1
        wide = max(place.right() - left, self.writer.fontMetrics().horizontalAdvance(self.writer.text()) + 16, 3 * size)
        wide = max(min(wide, self.viewport().width() - left - 2), size)
        self.writer.setGeometry(left, place.top() + (place.height() - size) // 2 + 1, wide, size - 1)

    def finish(self):
        """Put what was written in its cell."""
        if not self.writer.writing:
            return
        QGuiApplication.inputMethod().commit()  # what an input method has not finished yet
        text = one_line(self.writer.text())
        old = self.sheet.copy()
        self.writer.hide_away()
        if text != self.cell().text:
            self.sheet.put(self.active, replace(self.cell(), text=text))
            self._done(old)
        self.viewport().update()

    def cancel(self):
        self.writer.hide_away()
        self.viewport().update()
        self.changed.emit()  # it may have been saved in between

    def now(self):
        """The sheet with what is being written."""
        sheet = self.sheet.copy()
        if self.writer.writing:
            sheet.put(self.active, replace(self.cell(), text=one_line(self.writer.text())))
        return sheet

    def clear(self):
        """Empty the cells; lines and merged cells stay, as in a spreadsheet."""
        def action(sheet):
            for at in sheet.inside(self.box()):
                sheet.put(at, Cell(rows=sheet.cells[at].rows, columns=sheet.cells[at].columns))
        self.change(action)

    def places(self):
        """The first squares of all chosen cells, also of the empty ones."""
        top, left, bottom, right = self.box()
        return [(r, c) for r in range(top, bottom + 1) for c in range(left, right + 1) if self.covered.get((r, c), (r, c)) == (r, c)]

    def tasks(self):
        return [at for at in self.sheet.inside(self.box()) if self.sheet.cells[at].task is not None]

    def _all_tasks(self):
        return len(self.tasks()) == len(self.places())

    def toggle_tasks(self):
        """A box to tick in every chosen cell; if all have one, none."""
        self.finish()
        places, task = self.places(), None if self._all_tasks() else False

        def action(sheet):
            for at in places:
                cell = sheet.cells.get(at, Cell())
                sheet.put(at, cell.signed("" if task is None else "x" if cell.task else " "))
        self.change(action)

    def set_bullet(self, sign):
        """Give the chosen cells that are not empty, or else all of them, this bullet; "" takes it away."""
        writing = self.writer.writing
        self.finish()
        places = [at for at in self.places() if self.sheet.cells.get(at, Cell()).filled] or self.places()

        def action(sheet):
            for at in places:
                sheet.put(at, sheet.cells.get(at, Cell()).signed(sign))
        self.change(action)
        if writing:
            self.write()

    def fill_bullets(self, menu):
        journal.fill(menu, lambda name: QIcon(theme.bullet(name)), self.set_bullet, theme.symbol, self.stamp)

    def tick(self, places):
        done = not all(self.sheet.cells[at].task for at in places)

        def action(sheet):
            for at in places:
                sheet.put(at, replace(sheet.cells[at], task=done))
        self.change(action)

    def stamp(self, symbol):
        """A symbol in every chosen cell; "" takes them away."""
        self.last = symbol or self.last
        self.finish()
        places = self.places()

        def action(sheet):
            for at in places:
                sheet.put(at, replace(sheet.cells.get(at, Cell()), symbol=symbol))
        self.change(action)

    def restyle(self, kind):
        """Give the text of the chosen cells a style, or take it away if all have it. "": without any.

        While writing: the chosen part of the line, or all of it.
        """
        if self.writer.writing:
            writer = self.writer
            text = writer.text()
            start, end = (writer.selectionStart(), writer.selectionEnd()) if writer.hasSelectedText() else (0, len(text))
            new, start, end = styles.change(text, start, end, kind, not styles.has(text, start, end, kind))
            writer.setText(new)
            writer.setSelection(start, end - start)
            self._fit()
            self.changed.emit()
            return
        places = [at for at in self.sheet.inside(self.box()) if self.sheet.cells[at].text]
        on = not all(styles.has(x, 0, len(x), kind) for x in (self.sheet.cells[at].text for at in places))

        def action(sheet):
            for at in places:
                text = sheet.cells[at].text
                sheet.put(at, replace(sheet.cells[at], text=styles.change(text, 0, len(text), kind, on)[0]))
        self.change(action)

    def can_merge(self):
        return len(self.places()) > 1

    def merge(self):
        if self.can_merge():
            self.change(lambda sheet: sheet.merge(self.box()))
            self.end = self.active = self.box()[:2]
            self._tell()

    def split(self):
        self.change(lambda sheet: sheet.split(self.box()))

    def draw(self, which):
        self.change(lambda sheet: sheet.draw(self.box(), which, self.pen))

    # A mind map: boxes, and arrows between them
    def outline(self):
        """Make one framed cell of the chosen ones; of a single square one with room for some words."""
        self.finish()
        box = self.box()
        top, left = box[:2]
        if box[:2] == box[2:]:
            wide = (top, left, top + BOX[0] - 1, left + BOX[1] - 1)
            others = self.sheet.copy()
            others.cells.pop(box[:2], None)
            others.fills.pop(box[:2], None)
            box = wide if others.is_free(wide) else box

        def action(sheet):
            if box[:2] != box[2:]:
                sheet.merge(box)
            sheet.draw(box, "box", self.pen)
        self.change(action)
        self.choose(box[:2])
        if not self.cell().filled:
            self.write()

    def branch(self):
        """Another box to the right of the chosen one, with an arrow to it, ready to write in."""
        self.finish()
        source, cell = self.active, self.cell()
        rows, columns = (cell.rows, cell.columns) if cell.merged else BOX
        left = source[1] + self._width(source) + 3
        top = next((r for r in range(source[0], ROWS - rows + 1) if self.sheet.is_free((max(r - 1, 0), left, min(r + rows, ROWS - 1), left + columns - 1))),
                   None)
        if top is None:
            self.told.emit("There is no room for a box to the right of this one")
            return False
        box = (top, left, top + rows - 1, left + columns - 1)

        def action(sheet):
            sheet.merge(box)
            sheet.draw(box, "box", self.pen)
            sheet.arrows[source, box[:2]] = self.pen
        self.change(action)
        self.choose(box[:2])
        self.see(box[2:])
        self.write()
        return True

    def start_arrow(self):
        """An arrow from the active cell to the one that is clicked next, or chosen with Enter."""
        self.finish()
        self.source, self.goal = self.active, None
        self.viewport().setMouseTracking(True)
        self.viewport().setCursor(Qt.CrossCursor)
        self.writer.setFocus()
        self._tell()

    def stop_arrow(self):
        if self.source:
            self.source = self.goal = None
            self.viewport().setMouseTracking(False)
            self.viewport().unsetCursor()
            self._tell()

    def connect_to(self, goal):
        source, goal = self.source, self.covered.get(goal, goal)
        self.stop_arrow()
        if source and goal != source:
            self.change(lambda sheet: sheet.arrows.update({(source, goal): self.pen}))
            self.choose(goal)

    def _touching(self):
        """The arrows from or to the chosen cells."""
        places = set(self.places())
        return [x for x in self.sheet.arrows if places & set(x)]

    def drop_arrows(self):
        gone = self._touching()
        self.change(lambda sheet: [sheet.arrows.pop(x) for x in gone])

    def fill_map(self, menu):
        menu.clear()
        menu.addAction("Box", self.outline)
        menu.addAction("Branch: a box with an arrow to it", self.branch)
        menu.addAction("Arrow from here to…", self.start_arrow)
        menu.addAction("Take its arrows away", self.drop_arrows).setEnabled(bool(self._touching()))

    # Highlights
    def light(self, color):
        """Highlight the chosen squares."""
        top, left, bottom, right = self.box()
        self.change(lambda sheet: sheet.fills.update({(r, c): color for r in range(top, bottom + 1) for c in range(left, right + 1)}))

    def light_edge(self, color):
        self.change(lambda sheet: sheet.edges.update({self.box(): color}))

    def unlight(self):
        self.change(lambda sheet: sheet.unlight(self.box()))

    def fill_lights(self, menu):
        menu.clear()
        for title, action in (("Squares", self.light), ("Edge of the box", self.light_edge)):
            menu.addSection(title)
            for color in LIGHTS:
                menu.addAction(light_sample(color, action == self.light_edge), color.capitalize(),
                               lambda action=action, color=color: action(color)).setIconVisibleInMenu(True)
        menu.addSeparator()
        menu.addAction("No highlight", self.unlight)

    # Stamps
    def press(self, stamp):
        """Put a small sheet where the active cell is, or at the next free place below. Nothing is written over."""
        self.finish()
        rows = max([r + x.rows for (r, _), x in stamp.cells.items()] + [r for r, _ in stamp.above])
        columns = max([c + x.columns for (_, c), x in stamp.cells.items()] + [c for _, c in stamp.left])
        left = min(self.active[1], COLUMNS - columns)
        top = next((r for r in range(self.active[0], ROWS - rows + 1) if self.sheet.is_free((r, left, r + rows - 1, left + columns - 1))), None)
        if top is None:
            self.told.emit("There is no room for this stamp below here")
            return False
        self.change(lambda sheet: sheet.add(stamp, top, left))
        self.choose((top, left), (top + rows - 1, left + columns - 1))
        self.see((top, left))
        return True

    def fill_stamps(self, menu):
        menu.clear()
        first = QLocale().firstDayOfWeek().value - 1
        for label, symbol, make in ((f"Time label: {self.clock():%H:%M}", "clock", lambda: model.time_label(self.clock())),
                                    (f"Calendar: {self.day:%B}", "sun", lambda: model.month_box(self.day, first)),
                                    (f"Week planner: week {self.day.isocalendar().week}", "ledger", lambda: model.week_box(self.day, first)),
                                    ("Claude", "claude", model.claude)):
            menu.addAction(theme.symbol(symbol), label, lambda make=make: self.press(make())).setIconVisibleInMenu(True)

    # Copying
    def copy(self, cut=False):
        box = self.box()
        top, left, bottom, right = box
        cells = self.sheet.inside(box)
        last_row, last_column = (max((at[x] for at in cells), default=self.active[x]) for x in (0, 1))
        data = QMimeData()
        data.setText("\n".join("\t".join(self.sheet.cells.get((r, c), Cell()).text for c in range(left, last_column + 1))
                               for r in range(top, last_row + 1)))
        kept = {"size": [bottom - top + 1, right - left + 1], "sheet": self.sheet.part(box).text(), "page": self.sheet.head, "arrows": []}
        if cut:  # arrows between these cells and others go along to the new place
            for (a, b), pen in self.sheet.arrows.items():
                here = [top <= r <= bottom and left <= c <= right for r, c in (a, b)]
                if here[0] != here[1]:
                    inner, outer = (a, b) if here[0] else (b, a)
                    kept["arrows"].append([[inner[0] - top, inner[1] - left], outer, here[0], pen])
        data.setData(KIND, json.dumps(kept).encode())
        QGuiApplication.clipboard().setMimeData(data)

    def cut(self):
        """Take the cells away with all they have, to paste them elsewhere."""
        self.finish()
        self.copy(cut=True)
        self.change(lambda sheet: sheet.wipe(self.box()))

    def paste(self):
        """Cells copied here with all they have; from elsewhere the text, a cell for each line and tab."""
        data = QGuiApplication.clipboard().mimeData()
        kept = None
        if data.hasFormat(KIND):
            kept = json.loads(bytes(data.data(KIND).data()))
            (rows, columns), block = kept["size"], model.read(kept["sheet"])
        elif data.hasText() and data.text().strip():
            lines = [x.split("\t") for x in data.text().rstrip("\n").splitlines()]
            rows, columns = len(lines), max(map(len, lines))
            if rows == columns == 1:  # only the words, so that a box or symbol stays
                self.change(lambda sheet: sheet.put(self.active, replace(self.cell(), text=one_line(lines[0][0]))))
                return
            block = Sheet()
            for r, line in enumerate(lines):
                for c, text in enumerate(line):
                    block.put((r, c), Cell(one_line(text)))
        else:
            return
        self.finish()
        top, left = self.box()[:2]
        place = (top, left, min(top + rows, ROWS) - 1, min(left + columns, COLUMNS) - 1)

        def action(sheet):
            if kept:
                sheet.wipe(place)
            else:
                sheet.split(sheet.grow(place))
                for at in sheet.inside(place):
                    del sheet.cells[at]
            sheet.add(block, top, left)
            for (row, column), outer, leaves, pen in kept["arrows"] if kept and kept["page"] == sheet.head else ():
                inner, outer = (top + row, left + column), tuple(outer)
                if inner[0] < ROWS and inner[1] < COLUMNS and not (place[0] <= outer[0] <= place[2] and place[1] <= outer[1] <= place[3]):
                    sheet.arrows[(inner, outer) if leaves else (outer, inner)] = tuple(pen)
            sheet.tidy()
        self.change(action)
        self.active, self.end = place[:2], place[2:]
        self._tell()
