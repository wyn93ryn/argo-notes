"""The Planner tab: a sheet of cells for each day, beside the month."""
import calendar
from datetime import date, datetime, timedelta
from pathlib import Path

from look import film, theme
from look.pixels import PixelButton
from look.theme import INK, U
from markup import journal
from notebook.editor import Form, reason, write
from notebook.editor import read as read_file
from PySide6.QtCore import QLocale, QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from planner import model
from planner.painting import grid
from planner.sheet import COVER, ERASE, Grid

SIDE = 281  # the width of the calendar: seven days and the last line of the grid


class Month(QWidget):
    """A month to choose a day from. A day with something written has a dot for each cell, up to three; a square means things left to do."""

    chosen = Signal(object)  # a date

    def __init__(self):
        super().__init__(focusPolicy=Qt.StrongFocus)
        self.day = self.today = date.today()
        self.pages = {}
        self.first = QLocale().firstDayOfWeek().value - 1  # 0 is Monday
        self.setFixedWidth(SIDE)
        self.setAccessibleName("Calendar")

    def show_day(self, day, today, pages):
        self.day, self.today, self.pages = day, today, pages
        self.setAccessibleDescription(f"{day:%A %d %B %Y}")
        self.setFixedHeight(self._size() * 6 + self._head() + 2)
        self.update()

    def _size(self):
        return SIDE // 7

    def _head(self):
        return theme.label_font().pixelSize() + 8

    def _before(self):
        """The days of the week before the first of the month."""
        return (self.day.replace(day=1).weekday() - self.first) % 7

    def place_of(self, number):
        at, size = number - 1 + self._before(), self._size()
        return QRect(at % 7 * size, self._head() + at // 7 * size, size, size)

    def mousePressEvent(self, event):
        place = event.position().toPoint()
        for number in range(1, calendar.monthrange(self.day.year, self.day.month)[1] + 1):
            if self.place_of(number).contains(place):
                self.chosen.emit(self.day.replace(day=number))
                return

    def keyPressEvent(self, event):
        step = {Qt.Key_Left: -1, Qt.Key_Right: 1, Qt.Key_Up: -7, Qt.Key_Down: 7}.get(event.key())
        if step:
            self.chosen.emit(self.day + timedelta(step))
        else:
            super().keyPressEvent(event)

    def paintEvent(self, _event):
        painter, size, head = QPainter(self), self._size(), self._head()
        painter.fillRect(0, head, 7 * size, 6 * size, INK["surface"])
        grid(painter, QRect(0, head, 7 * size + 1, 6 * size + 1), size, QPoint(0, head))
        painter.setFont(theme.font(theme.label_font().pixelSize() - 2, True))
        for number in range(7):
            week = (self.first + number) % 7
            painter.setPen(INK["love" if week == 6 else "answer" if week == 5 else "subtle"])
            painter.drawText(QRect(number * size, 0, size, head), Qt.AlignCenter, "MTWTFSS"[week])
        for number in range(1, calendar.monthrange(self.day.year, self.day.month)[1] + 1):
            place, day = self.place_of(number), self.day.replace(day=number)
            on, page = day == self.day, self.pages.get(number)
            if on:
                painter.fillRect(place.adjusted(1, 1, 0, 0), INK["rose"])
            if day == self.today:
                painter.setPen(INK["gold" if not on else "k"])
                for inset in (1, 2):
                    painter.drawRect(place.adjusted(inset, inset, -inset, -inset))
            week = day.weekday()
            painter.setPen(theme.label_on(INK["rose"]) if on else INK["love" if week == 6 else "answer" if week == 5 else "text"])
            painter.setFont(theme.label_font(on or day == self.today))
            painter.drawText(place.adjusted(5, 3, 0, 0), Qt.AlignLeft | Qt.AlignTop, str(number))
            if page:
                ink = theme.label_on(INK["rose"]) if on else INK["foam"]
                for dot in range(min(max(len(page.cells), 1), 3)):
                    painter.fillRect(place.left() + 6 + dot * 7, place.bottom() - 8, 2 * U, 2 * U, ink)
                if any(x.task is False for x in page.cells.values()):
                    painter.setPen(ink if on else INK["love"])
                    painter.drawRect(place.right() - 10, place.bottom() - 9, 5, 5)
        painter.end()
        if self.hasFocus():
            painter = QPainter(self)
            painter.setPen(INK["gold"])
            painter.drawRect(0, head, 7 * size, 6 * size)
            painter.end()


class PickDay(QDialog):
    """Asks for a day."""

    def __init__(self, parent, root, day, today):
        super().__init__(parent)
        self.setWindowTitle("Choose a day")
        self.root, self.today, self.day = root, today, day
        self.month, self.name = Month(), QLabel(alignment=Qt.AlignCenter)
        self.month.chosen.connect(self.show_day)
        back, on, take, stop = (PixelButton(x) for x in ("<", ">", "Choose", "Cancel"))
        back.clicked.connect(lambda: self.show_day(self.day.replace(day=1) - timedelta(1)))
        on.clicked.connect(lambda: self.show_day(self.day.replace(day=28) + timedelta(7)))
        take.clicked.connect(self.accept)
        stop.clicked.connect(self.reject)
        take.setDefault(True)
        layout = QVBoxLayout(self)
        for row in ((back, self.name, on), (self.month,), (take, stop)):
            line = QHBoxLayout()
            for widget in row:
                line.addWidget(widget, 1 if widget is self.name else 0)
            layout.addLayout(line)
        self.show_day(day)

    def show_day(self, day):
        self.day = day
        self.month.show_day(day, self.today, model.month(self.root, day.year, day.month))
        self.name.setText(f"<b>{day.day} {day:%B %Y}</b>")


def tasks_of(count):
    return f"{count} task{'' if count == 1 else 's'}"


def told(day):
    return f"{day:%a} {day.day} {day:%b}"


def send(root, day, cells):
    """Put these cells on the page of a day. OSError or ValueError if that cannot be done; then nothing is written."""
    path = Path(root) / model.file_of(day)
    old = read_file(path)
    form = Form(old or b"")
    if old is not None:
        form.check(old)
    page = model.new(day) if old is None else model.read(form.text)
    page.receive(cells)
    if not write(path, form.data(page.text()), old):
        raise ValueError("its page was changed elsewhere just now")


def earlier(root, day):
    """[(file, its bytes, form, sheet)] of the year before this day, for the pages with tasks left to do."""
    found = []
    for path in sorted((Path(root) / model.FOLDER).glob("*/*-*-*.md")):
        try:
            if not day - timedelta(366) <= date.fromisoformat(path.stem) < day:
                continue
            data = path.read_bytes()
            form = Form(data)
            form.check(data)
            page = model.read(form.text)
        except (OSError, ValueError):
            continue  # not a page of the planner
        if page.open_tasks():
            found.append((path, data, form, page))
    return found


class Planner(QWidget):
    changed = Signal()  # a file in notes/ was written
    edit = Signal(object)  # a file to be edited as a note

    def __init__(self, root, ask, cellophane=None):
        """root() is the vault. ask(question, answers) returns the chosen answer."""
        super().__init__()
        self.root, self.ask, self.film = root, ask, cellophane or film.Film()
        self.day, self.page = self.today(), None
        self.disk, self.form = None, Form(b"")  # the file as last read or written
        self.dirty = self.asking = False
        self.odd = ""  # why the page cannot be shown
        self.paper, self.month = Grid(), Month()
        self.paper.changed.connect(self._typed)
        self.paper.chosen.connect(self._chosen)
        self.paper.lay(self.film)
        self.paper.told.connect(lambda text: self.state.setText(f"{text}."))
        self.month.chosen.connect(self.go)
        self.name = QLabel(alignment=Qt.AlignCenter)
        back, on = PixelButton("<"), PixelButton(">")
        for widget, step, tip in ((back, -1, "The month before"), (on, 1, "The next month")):
            widget.setToolTip(tip)
            widget.setAccessibleName(tip)
            widget.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            widget.clicked.connect(lambda _, step=step: self.turn(step))
        now, write_now = PixelButton("Today"), PixelButton("Write now", "a")
        now.clicked.connect(lambda: self.go(self.today()))
        write_now.setToolTip("Write the time, and what you do now, in the chosen cell or the next empty one below")
        write_now.clicked.connect(self.write_now)
        self.sum, self.state = QLabel(wordWrap=True), QLabel(textFormat=Qt.PlainText, wordWrap=True)
        self.state.setMinimumWidth(1)
        self.save_button, self.note_button = PixelButton("Save"), PixelButton("Open in Notebook")
        self.save_button.clicked.connect(lambda: self.save(ask=True))
        self.note_button.clicked.connect(self._edit)
        side = QWidget()
        side.setFixedWidth(SIDE)
        column = QVBoxLayout(side)
        column.setContentsMargins(0, 0, 0, 0)
        self.journal_button, menu = PixelButton("Journal"), QMenu(self)
        self.journal_button.setToolTip("Bullet journal: tasks, events and notes with their bullets; move or schedule open tasks; logs")
        menu.aboutToShow.connect(lambda: self.fill_journal(menu))
        menu.aboutToHide.connect(self.paper.setFocus)
        self.journal_button.setMenu(menu)
        for sign, key in journal.KEYS.items():
            QShortcut(QKeySequence(key), self, context=Qt.WidgetWithChildrenShortcut).activated.connect(
                lambda sign=sign: self.odd or self.paper.set_bullet(sign))
        for row in ((back, self.name, on), (self.month,), (now, write_now), (self.journal_button,), (self.sum,), None, (self.state,), (self.save_button,),
                    (self.note_button,)):
            if row is None:
                column.addStretch(1)
                continue
            line = QHBoxLayout()
            for widget in row:
                line.addWidget(widget, 1 if widget is self.name else 0)
            column.addLayout(line)
        page = QVBoxLayout()
        page.addLayout(self._tools())
        page.addWidget(self.paper, 1)
        layout = QHBoxLayout(self)
        layout.addWidget(side)
        layout.addLayout(page, 1)
        self.timer = QTimer(self, singleShot=True, interval=1500)
        self.timer.timeout.connect(lambda: self.save(ask=False))
        self.clock = QTimer(self, interval=30_000)
        self.clock.timeout.connect(self._tell_time)
        self.clock.start()
        self.load()

    def _tools(self):
        """The day, the chosen cells, and what can be done with them."""
        self.title = QLabel()
        self.where = QLabel(alignment=Qt.AlignRight | Qt.AlignVCenter)
        self.task_button, self.symbol_button, self.style_button, self.merge_button, self.lines_button, self.undo_button, self.redo_button = (
            PixelButton(x) for x in ("Task box", "Symbol", "Style", "Merge", "Lines", "Undo", "Redo"))
        self.stamp_button, self.light_button = PixelButton("Stamp"), PixelButton("Highlight")
        for button, action in ((self.task_button, self.paper.toggle_tasks), (self.merge_button, self._merge),
                               (self.undo_button, self.paper.undo), (self.redo_button, self.paper.redo)):
            button.clicked.connect(lambda _, action=action: (action(), self.paper.setFocus()))
        for button, fill in ((self.symbol_button, self.paper.fill_symbols), (self.lines_button, self.paper.fill_lines),
                             (self.stamp_button, self.paper.fill_stamps), (self.light_button, self.paper.fill_lights),
                             (self.style_button, lambda menu: film.fill_styles(menu, self.paper.restyle))):
            menu = QMenu(button)
            menu.aboutToShow.connect(lambda menu=menu, fill=fill: (fill == self.paper.fill_symbols and self.paper.finish(), fill(menu)))
            menu.aboutToHide.connect(self.paper.setFocus)
            button.setMenu(menu)
        self.task_button.setToolTip("A box to tick in each chosen cell. Click it, or press Space, when the task is done")
        rows = QVBoxLayout()
        self.box_button, self.branch_button, self.arrow_button = PixelButton("Box"), PixelButton("Branch"), PixelButton("Arrow")
        for button, action, tip in (
                (self.box_button, self.paper.outline, "A framed box to write in, from the chosen cells"),
                (self.branch_button, self.paper.branch, "Another box beside the chosen one, with an arrow to it"),
                (self.arrow_button, self._arrow, "An arrow from the chosen cell to the one you click next")):
            button.setToolTip(tip)
            button.clicked.connect(lambda _, action=action: (action(), self.paper.setFocus()))
        self.erase_button = PixelButton("Erase")
        self.erase_button.setToolTip(f"Takes everything out of the chosen squares: text, tasks, symbols, lines, colors, arrows and covers ({ERASE})")
        self.erase_button.clicked.connect(lambda: (self.paper.erase(), self.paper.setFocus()))
        self.film_button = film.button(self.film, self, self.paper.fill_covers)
        QShortcut(QKeySequence(COVER), self, context=Qt.WidgetWithChildrenShortcut).activated.connect(self.paper.cover_chosen)
        for row in ((self.title, None, self.where, self.erase_button, self.undo_button, self.redo_button),
                    (self.task_button, self.symbol_button, self.stamp_button, self.style_button, None, self.film_button),
                    (self.box_button, self.branch_button, self.arrow_button, self.merge_button, self.lines_button, self.light_button, None)):
            line = QHBoxLayout()
            for widget in row:
                if widget is None:
                    line.addStretch(1)
                    continue
                if isinstance(widget, PixelButton):
                    widget.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
                line.addWidget(widget)
            rows.addLayout(line)
        return rows

    def _arrow(self):
        if self.paper.source:
            self.paper.stop_arrow()
        else:
            self.paper.start_arrow()

    def _merge(self):
        if self.paper.can_merge():
            self.paper.merge()
        else:
            self.paper.split()

    def _chosen(self):
        paper, box = self.paper, self.paper.box()
        self.arrow_button.color = "r" if paper.source else "w"
        self.arrow_button.update()
        if paper.source:
            self.where.setText(f"Arrow from {model.name(*paper.source)}: click its goal, Esc stops")
            return
        size = f"{box[2] - box[0] + 1} × {box[3] - box[1] + 1}"
        self.where.setText(model.area(*box) + (f"  ·  {size}" if size != "1 × 1" else ""))
        self.merge_button.setText("Unmerge" if paper.cell().merged and not paper.can_merge() else "Merge")
        self.merge_button.setEnabled(paper.can_merge() or paper.cell().merged)
        self.undo_button.setEnabled(bool(paper.before))
        self.redo_button.setEnabled(bool(paper.after))

    # The user's clock; a test sets another
    def now(self):
        return datetime.now()

    def today(self):
        return self.now().date()

    def path(self):
        return self.root() / model.file_of(self.day)

    # Showing
    def load(self):
        """Show the day as its file has it now. What was typed and not saved is lost, so save() first."""
        self.timer.stop()
        self.dirty, self.odd = False, ""
        self.page = model.new(self.day)
        try:
            self.disk = read_file(self.path())
            self.form = Form(self.disk or b"")
            if self.disk is not None:
                self.form.check(self.disk)
                self.page = model.read(self.form.text)
        except (OSError, ValueError) as error:
            self.odd = reason(error)
        self.paper.setEnabled(not self.odd)
        for button in (self.task_button, self.symbol_button, self.style_button, self.lines_button, self.stamp_button, self.light_button,
                       self.box_button, self.branch_button, self.arrow_button, self.erase_button, self.journal_button):
            button.setEnabled(not self.odd)
        self.paper.day, self.paper.clock = self.day, self.now
        self.paper.show_sheet(self.page)
        self.title.setText(f"<b>{self.day:%A}</b>, {self.day.day} {self.day:%B %Y}  ·  week {self.day.isocalendar().week}")
        self.show_month()
        self._say("")

    def reload(self):
        """Take what was changed elsewhere, such as in the Notebook."""
        if self.dirty or self.asking:
            return
        try:
            if read_file(self.path()) == self.disk:
                self.show_month()
                return
        except OSError:
            pass
        self.load()

    def show_month(self):
        pages = model.month(self.root(), self.day.year, self.day.month)
        self.month.show_day(self.day, self.today(), pages)
        self.name.setText(f"<b>{self.day:%B %Y}</b>")
        cells = [x for page in pages.values() for x in page.cells.values()]
        tasks = [x.task for x in cells if x.task is not None]
        filled = sum(x.filled for x in cells)
        self.sum.setText(f"This month: <b>{len(pages)}</b> day{'' if len(pages) == 1 else 's'} recorded, "
                         f"<b>{filled}</b> cell{'' if filled == 1 else 's'} filled, "
                         f"<b>{sum(tasks)}</b> of {len(tasks)} tasks done.")

    def _tell_time(self):
        if self.month.today != self.today():
            self.month.today = self.today()
            self.month.update()

    def _say(self, problem):
        name = self.path().name
        if self.odd:
            text = f"{name} cannot be shown here: {self.odd}. Nothing in it is changed. Edit it in the Notebook."
        elif problem:
            text = f"Not saved: {problem}."
        elif self.dirty:
            text = f"{name}: not saved yet"
        else:
            text = f"{name}: saved" if self.disk is not None else "Nothing written on this day yet."
        self.state.setText(text)
        self.save_button.setVisible(bool(problem))
        self.note_button.setEnabled(self.disk is not None or self.dirty)

    def dress(self):
        """Take the look that theme.apply() has set."""
        self.paper.dress()
        self._chosen()
        self.month.show_day(self.day, self.today(), self.month.pages)

    # Going to another day
    def go(self, day):
        if day == self.day:
            return True
        if not self.leave():
            return False
        self.day = day
        self.load()
        return True

    def turn(self, step):
        """The same day in another month, or its last."""
        number = self.day.year * 12 + self.day.month - 1 + step
        year, month = number // 12, number % 12 + 1
        if date.min.year < year < date.max.year:
            self.go(date(year, month, min(self.day.day, calendar.monthrange(year, month)[1])))

    def write_now(self):
        if not self.go(self.today()) or self.odd:
            return
        self.paper.finish()
        row, column = self.paper.active
        while (row, column) in self.paper.covered and row < model.ROWS - 1:
            row += 1
        if (row, column) not in self.paper.covered:
            self.paper.choose((row, column))
            self.paper.write(f"{self.now():%H:%M} ")

    # The bullet journal
    def fill_journal(self, menu):
        self.paper.finish()
        menu.clear()
        self.paper.fill_bullets(menu)
        menu.addSection("Open tasks")
        places, chosen = self.open_tasks()
        what = f"{'the chosen' if chosen else 'all'} {tasks_of(len(places))}"
        today = self.today()
        for day in dict.fromkeys((today, max(self.day, today) + timedelta(1))):
            if day != self.day:
                name = "today" if day == today else "tomorrow" if day == today + timedelta(1) else told(day)
                menu.addAction(f"Move {what} to {name}", lambda day=day: self.move_on(day)).setEnabled(bool(places))
        menu.addAction(f"Schedule {what}…", self.schedule).setEnabled(bool(places))
        left = sum(len(x[3].open_tasks()) for x in earlier(self.root(), self.day))
        menu.addAction(f"Bring {tasks_of(left)} from earlier days here", self.bring).setEnabled(bool(left))
        menu.addSection("Logs")
        menu.addAction(f"Monthly log: {self.day:%B}", lambda: self.paper.press(model.month_log(self.day)))
        menu.addAction("Future log: six months", lambda: self.paper.press(model.future_log(self.day)))

    def open_tasks(self):
        """(the open tasks among the chosen cells, or else all of the page, whether they are the chosen ones)"""
        chosen = [at for at in self.paper.tasks() if self.paper.sheet.cells[at].task is False]
        return chosen or self.paper.sheet.open_tasks(), bool(chosen)

    def pick(self, day):
        """Ask for a day; None if the user stops."""
        dialog = PickDay(self, self.root(), day, self.today())
        chosen = dialog.day if dialog.exec() == QDialog.Accepted else None
        dialog.deleteLater()
        return chosen

    def schedule(self):
        if (day := self.pick(self.day + timedelta(7))) and day != self.day:
            self.move_on(day, "<")

    def move_on(self, day, sign=">"):
        """Copy open tasks to the page of another day; here they get the bullet that says so."""
        self.paper.finish()
        places = self.open_tasks()[0]
        if self.odd or not places or day == self.day:
            return
        try:
            send(self.root(), day, [self.paper.sheet.cells[at] for at in places])
        except (OSError, ValueError) as error:
            self.state.setText(f"Nothing was moved to {told(day)}: {reason(error)}.")
            return

        def action(sheet):
            for at in places:
                sheet.put(at, sheet.cells[at].signed(sign))
        self.paper.change(action)
        if self.save(ask=False):
            self.state.setText(f"{tasks_of(len(places))} {'scheduled for' if sign == '<' else 'moved to'} {told(day)}.")

    def bring(self):
        """Copy what was left to do on earlier days to this page; there it gets the bullet for moved on."""
        self.paper.finish()
        if self.odd or not self.save(ask=True):
            return
        found = earlier(self.root(), self.day)
        cells = [page.cells[at] for *_, page in found for at in page.open_tasks()]
        try:
            self.paper.sheet.copy().receive(cells)
        except ValueError as error:
            self.state.setText(f"Nothing was brought here: {error}.")
            return
        self.paper.change(lambda sheet: sheet.receive(cells))
        if not self.save(ask=False):  # first here, so that no task can be lost
            return
        failed = []
        for path, data, form, page in found:
            for at in page.open_tasks():
                page.cells[at] = page.cells[at].signed(">")
            try:
                if not write(path, form.data(page.text()), data):
                    failed.append(path.name)
            except OSError:
                failed.append(path.name)
        self.load()  # also so that Undo cannot take the tasks away here, where alone they are open now
        self.changed.emit()
        self.state.setText(f"{tasks_of(len(cells))} brought here." + (f" Still open there too: {', '.join(failed)}." if failed else ""))

    def receive(self, day, tasks):
        """Tasks from a note, each a line of Markdown. OSError or ValueError if they cannot be put on the page of this day."""
        if self.day == day and self.dirty and not self.save(ask=False):
            raise ValueError("the planner has a page that is not saved")
        send(self.root(), day, [model.task(x) for x in tasks])
        if self.day == day:
            self.load()
        self.show_month()
        self.changed.emit()

    def _edit(self):
        if self.leave() and self.path().is_file():
            self.edit.emit(self.path())

    # Saving
    def _typed(self):
        self.dirty = True
        self.timer.start()
        self._say("")

    def _data(self):
        self.page = self.paper.now()
        return self.form.data(self.page.text())

    def save(self, ask):
        """Write the page. False if that needs an answer or something went wrong, None if the answer was Cancel."""
        self.timer.stop()
        if not self.dirty or self.asking:
            return not self.dirty
        try:
            data = self._data()
            if self.disk is None and not self.page:
                self.dirty = False  # an empty page needs no file
                self._say("")
                return True
            while True:
                there = read_file(self.path())
                if there not in (None, self.disk, data):
                    if not ask:
                        self._say("the file was changed elsewhere. Save asks which to keep")
                        return False
                    answer = self._ask(f"“{self.path().name}” was changed elsewhere.\n\n“Keep mine” replaces it with this page. "
                                       "“Load the other” replaces what is here.", ["Keep mine", "Load the other", "Cancel"])
                    if answer == "Load the other":
                        self.load()
                        return True
                    if answer != "Keep mine":
                        self._say("the file was changed elsewhere. Save asks which to keep")
                        return None
                    self.disk = there
                elif there == data or write(self.path(), data, there):
                    break
        except (OSError, ValueError) as error:
            self._say(reason(error))
            return False
        self.disk, self.form, self.dirty = data, Form(data), False
        self.show_month()
        self._say("")
        self.changed.emit()
        return True

    def leave(self):
        """Save before something else is shown. False: the user stays."""
        self.paper.finish()
        if (saved := self.save(ask=True)) is not False:
            return bool(saved)
        if self._ask(f"“{self.path().name}” is not saved. Leave it without what you wrote since?",
                     ["Discard", "Cancel"]) != "Discard":
            return False
        self.load()
        return True

    def _ask(self, question, answers):
        self.asking = True
        try:
            return self.ask(question, answers)
        finally:
            self.asking = False
