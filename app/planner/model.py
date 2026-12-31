"""The planner's pages: one Markdown file a day, notes/Planner/2026/2026-12-30.md, which can also be edited as a note.

A page is a sheet of square cells, named as in a spreadsheet. "## Grid" has a line for each cell that is not empty:
"- [ ] **B3** call the lab", "- **C4** ![[assets/pixel/coffee.svg|16]] with Kim", "- **B6:D8** merged cells".
A bullet of a journal is in the place of the box, "- [>] **B3** call the lab": see journal.py.
"## Lines" has the lines drawn, "- **B3:D3** above, thick, red", and what is highlighted: squares, "- **B3:D4** fill, gold", and the
edge of a box, "- **B3:D4** edge, teal". Squares under the cellophane are "- **B3:D4** cellophane". An arrow goes from cell to cell: "- **B3** arrow to **H5**, thin, ink".
A page of the first planner, with "## To do", "## Log" and "## Notes", is read as such a sheet too.
"""
import calendar
import re
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from itertools import groupby
from pathlib import Path

import vault
from markup import journal, symbols

FOLDER = "notes/Planner"
ROWS, COLUMNS = 200, 52
STYLES, COLORS = ("thin", "thick", "dashed", "dotted", "double"), ("ink", "red", "gold", "teal", "blue")
AREA = r"\*\*([A-Z]{1,2}[1-9]\d{0,2})(?::([A-Z]{1,2}[1-9]\d{0,2}))?\*\*"
PARTS = re.compile(r"(?P<head>.*?)^## Grid[ \t]*(?:\n(?P<cells>.*?))?(?:^## Lines[ \t]*(?:\n(?P<lines>.*))?)?\Z", re.DOTALL | re.MULTILINE)
CELL = re.compile(rf"[-*] (?:{journal.SIGN} )?{AREA}(?: !\[\[assets/pixel/([a-z-]+)\.svg(?:\|\d+)?\]\])?(?: (.*))?")
PEN = rf"({'|'.join(STYLES)}), ({'|'.join(COLORS)})"
LINE = re.compile(rf"[-*] {AREA} (?:(above|left), {PEN}|(fill|edge), ({'|'.join(COLORS)})|arrow to {AREA}, {PEN}|(cellophane))")

# The first planner
OLD = re.compile(r"(?P<head>.*?)^## To do[ \t]*\n(?P<todo>.*?)^## Log[ \t]*\n(?P<log>.*?)"
                 r"(?:^## Symbols[ \t]*\n(?P<symbols>.*?))?^## Notes[ \t]*(?:\n(?P<notes>.*))?\Z", re.DOTALL | re.MULTILINE)
TASK = re.compile(r"[-*] \[([ xX])\] (.*)")
ENTRY = re.compile(r"[-*] ((?:[01]\d|2[0-3]):[0-5]\d) (.*)")
STAMP = re.compile(r"[-*] !\[\[assets/pixel/([a-z-]+)\.svg\|(16|32)\]\] (Top|To do|Notes|After 23:00|(?:[01]\d|2[0-3]):00), "
                   r"line (\d{1,4}), square ([1-9]\d{0,3})")
RIGHT = 20  # the column where its right half begins


def name(row, column):
    letters = chr(65 + column % 26)
    return (chr(64 + column // 26) if column >= 26 else "") + letters + str(row + 1)


def area(top, left, bottom, right):
    return name(top, left) + (f":{name(bottom, right)}" if (top, left) != (bottom, right) else "")


def place(text):
    letters = text.rstrip("0123456789")
    column = ord(letters[-1]) - 65 + (26 * (ord(letters[0]) - 64) if len(letters) > 1 else 0)
    return int(text[len(letters):]) - 1, column


def one_line(text):
    return " ".join(text.splitlines()).strip()


@dataclass(frozen=True)
class Cell:
    text: str = ""
    task: bool | None = None  # whether it is done; None: it has no box
    symbol: str = ""
    rows: int = 1  # more if it is merged
    columns: int = 1
    bullet: str = ""  # another one than the box of a task

    @property
    def filled(self):
        return bool(self.text or self.symbol or self.sign)

    @property
    def sign(self):
        """Its bullet as in the file; "": it has none."""
        return self.bullet if self.task is None else "x" if self.task else " "

    def signed(self, sign):
        return replace(self, task={" ": False, "x": True}.get(sign), bullet="" if sign in " x" else sign)

    @property
    def merged(self):
        return self.rows * self.columns > 1


@dataclass
class Sheet:
    head: str = ""  # all above the cells, kept as it is
    cells: dict = field(default_factory=dict)  # (row, column) -> Cell, of its first square; without the empty ones
    above: dict = field(default_factory=dict)  # (row, column) -> (style, color) of the line above this square
    left: dict = field(default_factory=dict)
    fills: dict = field(default_factory=dict)  # (row, column) -> the color of a highlighted square
    edges: dict = field(default_factory=dict)  # a box -> the color of its highlighted edge
    covers: dict = field(default_factory=dict)  # (row, column) -> True for a square that the cellophane hides when it is on
    arrows: dict = field(default_factory=dict)  # (first square of a cell, that of another) -> (style, color)

    def __bool__(self):
        return bool(self.cells or self.above or self.left or self.fills or self.edges or self.covers or self.arrows)

    def copy(self):
        return Sheet(self.head, dict(self.cells), dict(self.above), dict(self.left), dict(self.fills), dict(self.edges), dict(self.covers), dict(self.arrows))

    def cover(self):
        """Each square that has something, or is merged -> the first square of its cell."""
        return {(r, c): at for at, cell in self.cells.items()
                for r in range(at[0], at[0] + cell.rows) for c in range(at[1], at[1] + cell.columns)}

    def put(self, at, cell):
        if cell.filled or cell.merged:
            self.cells[at] = cell
        else:
            self.cells.pop(at, None)

    def open_tasks(self):
        return sorted(at for at, cell in self.cells.items() if cell.task is False)

    def receive(self, cells):
        """Put these in the first column, below all that is at the left of the page."""
        wide = 12
        used = [r + x.rows for (r, c), x in self.cells.items() if c < wide]
        used += [r + 1 for r, c in (*self.fills, *self.covers) if c < wide] + [r for r, c in self.above if c < wide]
        used += [r + 1 for r, c in self.left if c < wide] + [box[2] + 1 for box in self.edges if box[1] < wide]
        top = max(used, default=0)
        if top + len(cells) > ROWS:
            raise ValueError("there is no room left on that page")
        for row, cell in enumerate(cells, top):
            self.put((row, 0), replace(cell, rows=1, columns=1))

    def inside(self, box):
        """The first squares of the cells in this box, in order."""
        top, left, bottom, right = box
        return sorted(at for at in self.cells if top <= at[0] <= bottom and left <= at[1] <= right)

    def grow(self, box):
        """The box with all of every merged cell that it touches."""
        while True:
            top, left, bottom, right = box
            for (r, c), cell in self.cells.items():
                if cell.merged and r <= bottom and c <= right and r + cell.rows > top and c + cell.columns > left:
                    top, left = min(top, r), min(left, c)
                    bottom, right = max(bottom, r + cell.rows - 1), max(right, c + cell.columns - 1)
            if box == (top, left, bottom, right):
                return box
            box = (top, left, bottom, right)

    # A box is always one that grow() gave
    def merge(self, box):
        """One cell with all that was written; of boxes and symbols the first."""
        top, left, bottom, right = box
        old = [self.cells.pop(at) for at in self.inside(box)]
        self.put((top, left), Cell(" ".join(x.text for x in old if x.text), symbol=next((x.symbol for x in old if x.symbol), ""),
                                   rows=bottom - top + 1, columns=right - left + 1).signed(next((x.sign for x in old if x.sign), "")))
        self.tidy()

    def split(self, box):
        for at in self.inside(box):
            self.put(at, replace(self.cells[at], rows=1, columns=1))

    def _hidden(self):
        """The lines that would run through a merged cell: (above, left)."""
        across, down = set(), set()
        for (row, column), cell in self.cells.items():
            across |= {(r, c) for r in range(row + 1, row + cell.rows) for c in range(column, column + cell.columns)}
            down |= {(r, c) for r in range(row, row + cell.rows) for c in range(column + 1, column + cell.columns)}
        return across, down

    def tidy(self):
        """Take out the lines inside merged cells, and let arrows go from cell to cell."""
        for lines, hidden in zip((self.above, self.left), self._hidden(), strict=True):
            for at in hidden & set(lines):
                del lines[at]
        if self.arrows:
            cover = self.cover()
            ends = [(cover.get(a, a), cover.get(b, b), pen) for (a, b), pen in self.arrows.items()]
            self.arrows = {(a, b): pen for a, b, pen in ends if a != b}

    def is_free(self, box):
        """Whether nothing is in this box, and no line runs through it."""
        top, left, bottom, right = box
        if top < 0 or left < 0 or bottom >= ROWS or right >= COLUMNS:
            return False
        cover = self.cover()
        return not any((r, c) in cover or (r, c) in self.fills or r > top and (r, c) in self.above or c > left and (r, c) in self.left
                       for r in range(top, bottom + 1) for c in range(left, right + 1))

    def part(self, box):
        """A sheet with all that is in this box, from its first square on."""
        top, left, bottom, right = box

        def has(at, down=0, across=0):
            return top <= at[0] <= bottom + down and left <= at[1] <= right + across
        whole = Sheet(cells={at: self.cells[at] for at in self.inside(box)}, above={at: x for at, x in self.above.items() if has(at, 1)},
                      left={at: x for at, x in self.left.items() if has(at, 0, 1)}, fills={at: x for at, x in self.fills.items() if has(at)},
                      covers={at: True for at in self.covers if has(at)},
                      edges={at: x for at, x in self.edges.items() if has(at[:2]) and has(at[2:])},
                      arrows={at: x for at, x in self.arrows.items() if has(at[0]) and has(at[1])})
        made = Sheet()
        made.add(whole, -top, -left)
        return made

    def add(self, other, top, left):
        """Put another sheet on this one, from this square on. What would be outside is left out."""
        def move(at):
            return at[0] + top, at[1] + left

        def fits(at, down=0, across=0):
            return 0 <= at[0] < ROWS + down and 0 <= at[1] < COLUMNS + across
        for at, cell in other.cells.items():
            row, column = move(at)
            if fits((row, column)):
                self.put((row, column), replace(cell, rows=min(cell.rows, ROWS - row), columns=min(cell.columns, COLUMNS - column)))
        self.above.update({move(at): x for at, x in other.above.items() if fits(move(at), 1)})
        self.left.update({move(at): x for at, x in other.left.items() if fits(move(at), 0, 1)})
        self.fills.update({move(at): x for at, x in other.fills.items() if fits(move(at))})
        self.covers.update({move(at): True for at in other.covers if fits(move(at))})
        self.edges.update({(*move(at[:2]), *move(at[2:])): x for at, x in other.edges.items() if fits(move(at[:2])) and fits(move(at[2:]))})
        self.arrows.update({(move(a), move(b)): x for (a, b), x in other.arrows.items() if fits(move(a)) and fits(move(b))})
        self.tidy()

    def wipe(self, box):
        """Take away all that is in this box: cells, lines, highlights, and arrows from or to it."""
        top, left, bottom, right = box
        self.split(self.grow(box))
        for at in self.inside(box):
            del self.cells[at]
        self.draw(box, "none", None)
        self.unlight(box)
        self.uncover(box)
        self.arrows = {ends: pen for ends, pen in self.arrows.items() if not any(top <= r <= bottom and left <= c <= right for r, c in ends)}

    def lay(self, box):
        """Put the cellophane over all squares of this box."""
        top, left, bottom, right = self.grow(box)
        self.covers.update({(r, c): True for r in range(top, bottom + 1) for c in range(left, right + 1)})

    def uncover(self, box):
        top, left, bottom, right = self.grow(box)
        for at in [x for x in self.covers if top <= x[0] <= bottom and left <= x[1] <= right]:
            del self.covers[at]

    def unlight(self, box):
        """Without highlights in this box; an edge goes whole."""
        top, left, bottom, right = box
        for at in [x for x in self.fills if top <= x[0] <= bottom and left <= x[1] <= right]:
            del self.fills[at]
        for at in [x for x in self.edges if x[0] <= bottom and x[2] >= top and x[1] <= right and x[3] >= left]:
            del self.edges[at]

    def draw(self, box, which, pen):
        """which: box, all, above, below, left, right, or none, which takes all lines away."""
        top, left, bottom, right = box
        rows, columns = range(top, bottom + 1), range(left, right + 1)
        across = {"above": [top], "below": [bottom + 1], "box": [top, bottom + 1]}.get(which, [])
        down = {"left": [left], "right": [right + 1], "box": [left, right + 1]}.get(which, [])
        if which in ("all", "none"):
            across, down = range(top, bottom + 2), range(left, right + 2)
        for lines, places in ((self.above, [(r, c) for r in across for c in columns]), (self.left, [(r, c) for c in down for r in rows])):
            for at in places:
                if which == "none":
                    lines.pop(at, None)
                else:
                    lines[at] = pen
        self.tidy()

    def text(self):
        cells = "".join(
            f"- {f'[{x.sign}] ' if x.sign else ''}**{area(r, c, r + x.rows - 1, c + x.columns - 1)}**"
            f"{' ' + symbols.embed(x.symbol, 16) if x.symbol else ''}{' ' + x.text if x.text else ''}\n"
            for (r, c), x in sorted(self.cells.items()))
        lines = "".join(f"- **{area(*box)}** {side}, {style}, {color}\n" for side, box, (style, color) in self._runs())
        lines += "".join(f"- **{area(*box)}** fill, {color}\n" for box, color in self._filled(self.fills))
        lines += "".join(f"- **{area(*box)}** cellophane\n" for box, _ in self._filled(self.covers))
        lines += "".join(f"- **{area(*box)}** edge, {color}\n" for box, color in sorted(self.edges.items()))
        lines += "".join(f"- **{name(*a)}** arrow to **{name(*b)}**, {', '.join(pen)}\n" for (a, b), pen in sorted(self.arrows.items()))
        return f"{self.head}## Grid\n" + (f"\n{cells}" if cells else "") + (f"\n## Lines\n\n{lines}" if lines else "")

    def _runs(self):
        """The lines as few and long as they can be."""
        for side, lines, turn in (("above", self.above, False), ("left", self.left, True)):
            order = sorted((at[::-1] if turn else at, pen) for at, pen in lines.items())
            for (fixed, pen, _), run in groupby(enumerate(order), lambda x: (x[1][0][0], x[1][1], x[1][0][1] - x[0])):
                ends = [at[1] for _, (at, _) in run]
                box = (fixed, ends[0], fixed, ends[-1])
                yield side, (box[1], box[0], box[3], box[2]) if turn else box, pen


    @staticmethod
    def _filled(squares):
        """The highlighted or covered squares as few boxes."""
        left = dict(squares)
        for (top, start) in sorted(squares):
            if (top, start) not in left:
                continue
            color, end, bottom = left[top, start], start, top
            while left.get((top, end + 1)) == color:
                end += 1
            while all(left.get((bottom + 1, c)) == color for c in range(start, end + 1)):
                bottom += 1
            for at in [(r, c) for r in range(top, bottom + 1) for c in range(start, end + 1)]:
                del left[at]
            yield (top, start, bottom, end), color


# Stamps: small sheets to put on a page
def time_label(now):
    made = Sheet(cells={(0, 0): Cell(f"{now:%H:%M}", symbol="clock", columns=4)}, fills={(0, c): "teal" for c in range(4)})
    made.draw((0, 0, 0, 3), "box", ("thin", "ink"))
    return made


def claude():
    return Sheet(cells={(0, 0): Cell(symbol="claude", rows=4, columns=4)})


def month_box(day, first):
    """The month of this day, which is highlighted. first: the first day of the week, 0 for Monday."""
    made = Sheet(cells={(0, 0): Cell(f"{day:%B %Y}", columns=7)}, fills={(1, c): "ink" for c in range(7)})
    for c in range(7):
        made.put((1, c), Cell("MTWTFSS"[(first + c) % 7]))
    before = (day.replace(day=1).weekday() - first) % 7
    for number in range(1, calendar.monthrange(day.year, day.month)[1] + 1):
        at = 2 + (number - 1 + before) // 7, (number - 1 + before) % 7
        made.put(at, Cell(str(number)))
        if number == day.day:
            made.fills[at] = "gold"
    bottom = max(r for r, _ in made.cells)
    made.draw((0, 0, 0, 6), "box", ("thin", "ink"))
    made.draw((1, 0, bottom, 6), "box", ("thin", "ink"))
    return made


def week_box(day, first, wide=5, high=8):
    """The week of this day, with room to write under each of its days."""
    start = day - timedelta((day.weekday() - first) % 7)
    days = [start + timedelta(x) for x in range(7)]
    made = Sheet(cells={(0, 0): Cell(f"Week {day.isocalendar().week}  ·  {start.day} {start:%B} – {days[-1].day} {days[-1]:%B %Y}", columns=7 * wide)})
    made.draw((0, 0, 0, 7 * wide - 1), "box", ("thin", "ink"))
    for number, one in enumerate(days):
        left = number * wide
        made.put((1, left), Cell(f"{one:%a} {one.day}", columns=wide))
        made.fills.update({(1, c): "gold" if one == day else "ink" for c in range(left, left + wide)})
        made.draw((1, left, 1, left + wide - 1), "box", ("thin", "ink"))
        made.draw((2, left, high + 1, left + wide - 1), "box", ("thin", "ink"))
    return made


def month_log(day):
    """A line for each day of the month, and beside them the tasks of the month."""
    days, wide = calendar.monthrange(day.year, day.month)[1], 14
    made = Sheet(cells={(0, 0): Cell(f"{day:%B %Y}", columns=wide), (0, wide): Cell("Tasks of the month", columns=wide)})
    for number in range(1, days + 1):
        one = day.replace(day=number)
        made.put((number, 0), Cell(str(number)))
        made.put((number, 1), Cell(f"{one:%a}"[:1]))
        if one.weekday() == 6 and number < days:
            made.draw((number, 0, number, wide - 1), "below", ("thin", "ink"))
    made.fills.update({(day.day, 0): "gold", (day.day, 1): "gold"})
    for left in (0, wide):
        made.draw((0, left, 0, left + wide - 1), "box", ("thin", "ink"))
        made.draw((1, left, days, left + wide - 1), "box", ("thin", "ink"))
    return made


def future_log(day, wide=11, high=8):
    """The next six months, with room to write under each."""
    made = Sheet()
    for number, one in enumerate(journal.months(day)):
        top, left = number // 3 * high, number % 3 * wide
        made.put((top, left), Cell(f"{one:%B %Y}", columns=wide))
        made.fills.update({(top, c): "ink" for c in range(left, left + wide)})
        made.draw((top, left, top, left + wide - 1), "box", ("thin", "ink"))
        made.draw((top + 1, left, top + high - 1, left + wide - 1), "box", ("thin", "ink"))
    return made


def task(text):
    """The cell for a task of a note; a symbol before it becomes that of the cell."""
    found = symbols.EMBED.match(text)
    symbol = found[1] if found and found[1] in symbols.SYMBOLS else ""
    return Cell(one_line(text[found.end():] if symbol else text), False, symbol)


def file_of(day):
    return f"{FOLDER}/{day.year}/{day.isoformat()}.md"


def new(day):
    title = f"{day.isoformat()} {day:%A}"
    return Sheet(f'---\ntitle: "{title}"\ncreated: {day.isoformat()}\n---\n\n# {title}\n\n')


def _lines(text, form):
    for line in (text or "").splitlines():
        if line.strip():
            if not (parts := form.fullmatch(line.rstrip())):
                raise ValueError(f"the planner has no place for the line “{line.strip()[:60]}”")
            yield line.strip(), parts


def read(text):
    """The sheet of a file. ValueError if it has something that would be lost, as the planner cannot show it."""
    found = PARTS.match(text)
    if not found:
        return _read_old(text)
    made, taken = Sheet(found["head"]), set()
    for line, parts in _lines(found["cells"], CELL):
        done, first, last, symbol, words = parts.groups()
        (top, left), (bottom, right) = place(first), place(last or first)
        squares = {(r, c) for r in range(top, bottom + 1) for c in range(left, right + 1)}
        if not squares or bottom >= ROWS or right >= COLUMNS or squares & taken or symbol and symbol not in symbols.SYMBOLS:
            raise ValueError(f"the planner cannot place “{line[:60]}”")
        taken |= squares
        made.put((top, left), Cell((words or "").strip(), None, symbol or "",
                                   bottom - top + 1, right - left + 1).signed((done or "").lower()))
    for line, parts in _lines(found["lines"], LINE):
        first, last, side, style, color, light, shade, goal, goal_end, *pen, cloth = parts.groups()
        (top, left), (bottom, right) = place(first), place(last or first)
        fits = top <= bottom < ROWS + (side == "above") and left <= right < COLUMNS + (side == "left")
        squares = [(r, c) for r in range(top, bottom + 1) for c in range(left, right + 1)] if fits else []
        if side:
            getattr(made, side).update(dict.fromkeys(squares, (style, color)))
        elif light == "fill":
            made.fills.update(dict.fromkeys(squares, shade))
        elif cloth:
            made.covers.update(dict.fromkeys(squares, True))
        elif light:
            made.edges[top, left, bottom, right] = shade
        else:
            row, column = place(goal)
            fits = fits and not last and not goal_end and row < ROWS and column < COLUMNS and (row, column) != (top, left)
            made.arrows[(top, left), (row, column)] = tuple(pen)
        if not fits:
            raise ValueError(f"the planner cannot place “{line[:60]}”")
    made.tidy()
    return made


def _read_old(text):
    """A page of the first planner: its log on the left, what is to do and the notes on the right."""
    found = OLD.match(text)
    if not found:
        raise ValueError("it has no part “Grid”")
    made = Sheet(found["head"])
    stamps = [(x[3], int(x[4]), int(x[5]), x[1], x[2] == "32") for _, x in _lines(found["symbols"], STAMP)]
    top = max((line + large for where, line, _, _, large in stamps if where == "Top"), default=0)
    entries = sorted(((x[1], x[2].strip()) for _, x in _lines(found["log"], ENTRY)), key=lambda x: x[0])
    for hour in sorted({x[0] for x in stamps if x[0][0].isdigit()} - {f"{at[:2]}:00" for at, _ in entries}):
        entries.append((hour, ""))  # a symbol beside an hour without an entry
    entries.sort(key=lambda x: x[0])
    for row, (at, words) in enumerate(entries):
        made.put((top + row, 0), Cell(f"{at} {words}".strip()))
    tasks = [(x[1] != " ", x[2].strip()) for _, x in _lines(found["todo"], TASK)]
    for row, (done, words) in enumerate(tasks):
        made.put((top + row, RIGHT), Cell(words, done))
    below = top + max([len(tasks), *(line for where, line, *_ in stamps if where == "To do")])
    below += below > top
    for row, line in enumerate((found["notes"] or "").strip("\n").splitlines()):
        made.put((below + row, RIGHT), Cell(line.strip()))
    if any(row >= ROWS for row, _ in made.cells):
        raise ValueError("it is too long for a sheet")
    for where, line, square, symbol, large in stamps:
        if symbol not in symbols.SYMBOLS:
            raise ValueError(f"the planner has no symbol “{symbol}”")
        row, column = {"Top": (0, 0), "To do": (top, RIGHT), "Notes": (below, RIGHT), "After 23:00": (top + len(entries), 0)}.get(where, (0, 0))
        row += max(line - 1, 0)
        if where[0].isdigit():
            here = [x for x, (at, _) in enumerate(entries) if at[:2] == where[:2]]
            row = top + here[min(max(line - 1, 0), len(here) - 1)]
        _stamp(made, min(row, ROWS - 1), min(column + square - 1, COLUMNS - 1), symbol, large)
    return made


def _stamp(sheet, row, column, symbol, large):
    taken = sheet.cover()
    if large and not any((r, c) in taken or r >= ROWS or c >= COLUMNS for r in (row, row + 1) for c in (column, column + 1)):
        sheet.put((row, column), Cell(symbol=symbol, rows=2, columns=2))
        return
    for at in ((r, c) for r in range(row, ROWS) for c in [*range(column, COLUMNS), *range(column - 1, -1, -1)]):
        if at not in taken:
            sheet.put(at, Cell(symbol=symbol))
            return
        if taken[at] == at and not sheet.cells[at].symbol and not sheet.cells[at].merged:
            sheet.put(at, replace(sheet.cells[at], symbol=symbol))
            return
    raise ValueError("it has more symbols than a sheet can show")


def month(root, year, number):
    """{day of the month: its sheet} for the days that have one with something on it."""
    found = {}
    for day in range(1, calendar.monthrange(year, number)[1] + 1):
        try:
            page = read(vault.read(Path(root) / file_of(date(year, number, day))))
        except FileNotFoundError:
            continue
        except (OSError, ValueError):
            page = Sheet(cells={(0, 0): Cell("?")})  # there is something, though not for the planner
        if page:
            found[day] = page
    return found
