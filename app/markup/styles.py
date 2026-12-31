"""Styles inside a line of Markdown: bold, italic, struck out, marked and colored. No look here, only where they are.

Colors and marks are written as Obsidian shows them: <span style="color:red">text</span> and ==text==.
"""
import re

from markup import symbols

COLORS = {"red": "love", "gold": "gold", "teal": "foam", "blue": "pine"}  # a color -> its name in the theme
KINDS = {"bold": "Bold", "italic": "Italic", "struck": "Struck out", "marked": "Marked", "red": "Red", "gold": "Gold", "teal": "Teal",
         "blue": "Blue"}
KEYS = {"bold": "Ctrl+B", "italic": "Ctrl+I", "marked": "Ctrl+M"}
PATTERNS = (  # a sign, the text, and the sign that ends it
    (re.compile(rf'(<span style="color: ?({"|".join(COLORS)});?">)(?P<text>.+?)(?P<end></span>)'), "color"),
    (re.compile(r"(?<![A-Za-z0-9=])(==)(?=[^\s=])(?P<text>.+?)(?<=[^\s=])(?P<end>==)(?![A-Za-z0-9=])"), "marked"),
    (re.compile(r"(\*\*|__)(?=\S)(?P<text>.+?)(?<=\S)(?P<end>\1)"), "bold"),
    (re.compile(r"(?<![*\w])(\*)(?=[^\s*])(?P<text>.+?)(?<=[^\s*])(?P<end>\*)(?!\*)"), "italic"),
    (re.compile(r"(?<![_\w])(_)(?=[^\s_])(?P<text>.+?)(?<=[^\s_])(?P<end>_)(?![_\w])"), "italic"),
    (re.compile(r"(~~)(?=\S)(?P<text>.+?)(?<=\S)(?P<end>~~)"), "struck"))
SIGNS = {"struck": ("~~", "~~"), "italic": ("*", "*"), "bold": ("**", "**"), "marked": ("==", "==")} | {
    color: (f'<span style="color:{color}">', "</span>") for color in COLORS}  # from the inside out
BEFORE = re.compile(r"\s*(?:>\s?)*(?:\[!\w+\][-+]?\s*|(?:[-*+]|\d{1,9}[.)])\s+(?:\[[ xX<>on-]\]\s+)?|#{1,6}\s+)?")  # what begins a line
START, END = 0xE010, "\ue00f"  # letters without a meaning, which stand for these signs while Qt reads the Markdown


def marks(text, taken=None, start=0):
    """[(start, end, length of the first sign, of the last, kind)]. taken: where signs mean nothing, as in code."""
    if taken is None:
        taken = [False] * len(text)
        for code in symbols.CODE.finditer(text):
            taken[code.start():code.end()] = [True] * len(code[0])
    found = []
    for pattern, kind in PATTERNS:
        for one in pattern.finditer(text, start):
            signs = [*range(one.start(), one.start("text")), *range(one.start("end"), one.end())]
            if any(taken[i] for i in signs):
                continue
            if kind != "italic":  # so that ** is not read as *
                for i in signs:
                    taken[i] = True
            found.append((one.start(), one.end(), len(one[1]), len(one["end"]), one[2] if kind == "color" else kind))
    return found


def parse(text):
    """(the text without its signs, [(start, end, kinds)] of the pieces that have a style)."""
    kinds, gone = [frozenset()] * len(text), set()
    for a, b, first, last, kind in marks(text):
        gone |= {*range(a, a + first), *range(b - last, b)}
        for i in range(a + first, b - last):
            kinds[i] |= {kind}
    left = [i for i in range(len(text)) if i not in gone]
    pieces, start = [], 0
    for i in range(1, len(left) + 1):
        if i == len(left) or kinds[left[i]] != kinds[left[start]]:
            if kinds[left[start]]:
                pieces.append((start, i, kinds[left[start]]))
            start = i
    return "".join(text[i] for i in left), pieces


def drop(text, kinds):
    """The text without the signs of these kinds."""
    gone = set()
    for a, b, first, last, kind in marks(text):
        if kind in kinds:
            gone |= {*range(a, a + first), *range(b - last, b)}
    return "".join(x for i, x in enumerate(text) if i not in gone)


def _peel(text):
    """(the text inside all signs that are around the whole of it, their kinds)."""
    kinds = set()
    while around := next((x for x in marks(text) if x[0] == 0 and x[1] == len(text)), None):
        kinds.add(around[4])
        text = text[around[2]:len(text) - around[3]]
    return text, kinds


def _group(kind):
    """The kinds of which a text has only one. "": all."""
    return set(KINDS) if not kind else set(COLORS) if kind in COLORS else {kind}


def _reach(line, start, end, kind):
    """The place that changes with this one: a style is changed as a whole, and never cut."""
    end = min(end, len(line))
    while start < end and line[start].isspace():
        start += 1
    while start < end and line[end - 1].isspace():
        end -= 1
    if start >= end:
        return start, start
    while True:
        old = start, end
        for a, b, first, last, its in marks(line):
            inner = a + first, b - last
            inside, around = start <= a and b <= end, inner[0] <= start and end <= inner[1]
            if a < end and b > start and (its in _group(kind) or (start, end) == inner or not inside and not around):
                start, end = min(start, a), max(end, b)
        if old == (start, end):
            return old


def has(line, start, end, kind):
    """Whether all from start to end has this style."""
    start, end = _reach(line, start, end, kind)
    return kind in _peel(line[start:end])[1]


def change(line, start, end, kind, on):
    """(the line with this style there or without it, the new start and end). kind "": without any style."""
    start, end = _reach(line, start, end, kind)
    if start == end:
        return line, start, end
    text, kinds = _peel(line[start:end])
    kinds = kinds - _group(kind) | ({kind} if on and kind else set())
    text = drop(text, _group(kind))
    before = after = ""
    for one, (first, last) in SIGNS.items():
        if one in kinds:
            if one == "italic" and "bold" in kinds:
                first = last = "_"  # *** would be read in another way
            before, after = first + before, after + last
    return line[:start] + before + text + after + line[end:], start + len(before), start + len(before) + len(text)


def for_qt(line):
    """A line of Markdown with its colors and marks as single letters, which theme.dress() turns into looks."""
    found = [x for x in marks(line) if x[4] == "marked" or x[4] in COLORS]
    signs = {}
    for a, b, first, last, kind in found:
        signs[a] = (first, chr(START + list(KINDS).index(kind)))
        signs[b - last] = (last, END)
    out, i = [], 0
    while i < len(line):
        length, letter = signs.get(i, (1, line[i]))
        out.append(letter)
        i += length
    # Qt takes _ for a sign only beside a space or a sign
    return re.sub(rf"([{chr(START)}-{chr(START + len(KINDS))}])_([^_]+)_(?={END})", r"\1*\2*", "".join(out))
