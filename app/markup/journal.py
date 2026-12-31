"""Bullet journal: the signs before a line, the same in notes and in the cells of the planner.

They are written like the boxes of tasks, "- [>] call the lab", so that every other program still shows them as a list.
"""
import calendar
import re
from datetime import date

from markup import symbols

# The sign in the file -> its name, that of its picture, and the letter that stands for it on a page for reading
BULLETS = {" ": ("Task", "task", ""), "x": ("Done", "done", ""), ">": ("Moved on", "moved", "→"), "<": ("Scheduled", "scheduled", "←"),
           "-": ("Dropped", "dropped", "×"), "o": ("Event", "event", "○"), "n": ("Note", "note", "–")}
PAST = "x><-"  # nothing is left to do
SIGN = r"\[([ xX<>on-])\]"
KEYS = {sign: f"Ctrl+{number}" for number, sign in enumerate(BULLETS, 1)} | {"": "Ctrl+0"}
MARKS = {"star": "Important", "idea": "Idea"}  # symbols that may stand after a bullet
ITEM = re.compile(rf"(?P<lead>\s*(?:>\s?)*)(?:(?:[-*+]|\d{{1,9}}[.)])(?:\s+(?:{SIGN}(?:\s+|$))?|$))?(?P<text>.*)")
OTHER = re.compile(r"\s*(?:>\s?)*(?:#{1,6}\s|\||\[!|\[\^[^\]]+\]:|([-*_])(\s*\1){2,}\s*$)")  # headings, tables and the like


def sign_of(line):
    """The bullet of a line of Markdown; None if it has none."""
    sign = ITEM.match(line)[2]
    return sign and sign.lower()


def text_of(line):
    return ITEM.match(line)["text"]


def with_sign(line, sign):
    """The line with this bullet; "": as plain text. Headings and tables stay as they are."""
    if OTHER.match(line):
        return line
    parts = ITEM.match(line)
    return f"{parts['lead']}{f'- [{sign}] ' if sign else ''}{parts['text']}"


def with_mark(line, name):
    """The line with this symbol at the beginning of its text, or without it if it is there."""
    if OTHER.match(line):
        return line
    start = ITEM.match(line).start("text")
    if (found := symbols.EMBED.match(line, start)) and found[1] == name:
        return line[:start] + line[found.end():].lstrip()
    return f"{line[:start]}{symbols.embed(name, 16)} {line[start:]}"


def after(line):
    """What Enter begins the next line with; None if the line has no bullet, "" if it is empty and so ends the list."""
    if (sign := sign_of(line)) is None or OTHER.match(line):
        return None
    parts = ITEM.match(line)
    return f"{parts['lead']}- [{sign if sign in 'on' else ' '}] " if parts["text"].strip() else ""


def for_reading(line):
    """A line of Markdown whose bullets, but for tasks, are letters that Qt can show."""
    return re.sub(r"^(\s*(?:>\s?)*[-*+]\s+)\[([<>on-])\](?=\s)", lambda m: m[1] + BULLETS[m[2]][2], line)


def fill(menu, bullet, choose, picture=None, mark=None):
    """The bullets in a menu, and the marks if picture is given. bullet(name) and picture(symbol) are icons; choose(sign) and mark(symbol) act."""
    for sign, (label, name, _) in BULLETS.items():
        menu.addAction(bullet(name), f"{label}\t{KEYS[sign]}", lambda sign=sign: choose(sign)).setIconVisibleInMenu(True)
    menu.addAction(f"No bullet\t{KEYS['']}", lambda: choose(""))
    if picture:
        menu.addSeparator()
        for symbol, label in MARKS.items():
            menu.addAction(picture(symbol), label, lambda symbol=symbol: mark(symbol)).setIconVisibleInMenu(True)


# Logs to write in a note
def months(day, count=6):
    """The first days of the months after this one."""
    number = day.year * 12 + day.month
    return [date((number + x) // 12, (number + x) % 12 + 1, 1) for x in range(count) if (number + x) // 12 <= date.max.year]


def daily(day):
    return f"## {day:%A} {day.day} {day:%B %Y}\n\n- [ ] "


def monthly(day):
    days = "".join(f"- **{n}** {day.replace(day=n):%a}\n" for n in range(1, calendar.monthrange(day.year, day.month)[1] + 1))
    return f"## {day:%B %Y}\n\n{days}\n### Tasks of the month\n\n- [ ] "


def future(day):
    return "## Future log\n\n" + "\n\n".join(f"### {x:%B %Y}\n\n- [o] " for x in months(day))
