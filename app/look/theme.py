"""Argo's colors and letters, as chosen in Settings; at first Rosé Pine (https://rosepinetheme.com), Dawn in a light
system and Moon in a dark one.

The mascot and the symbols are drawn once, by scripts/pixel_art.py; here their colors are exchanged for the theme's.
"""
import functools
import re
import tempfile
from pathlib import Path

import hd_art
from markup import styles
from pixel_art import PALETTE
from PySide6.QtCore import QMimeData, QRegularExpression, Qt, QUrl, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontDatabase,
    QIcon,
    QImage,
    QPainter,
    QPalette,
    QPixmap,
    QTextCharFormat,
    QTextCursor,
    QTextDocument,
    QTextFormat,
    QTextFrameFormat,
    QTextImageFormat,
    QTextTable,
)
from PySide6.QtWidgets import QApplication, QTextBrowser

from look.desktop import Desktop
from look.looks import DAWN, MOON, THEMES, Look, pixel_font, pixel_fonts, system_font  # noqa: F401 - DAWN and MOON for the tests

U = 2  # screen pixels for one pixel of a picture
ROOT = Path(__file__).resolve().parents[2]
EDGE = 5 * U  # how much of a frame its corners take
# The letters that pictures are drawn with. In Moon a dark outline would vanish and a light one look inverted.
DRAWN = {"r": "love", "y": "gold", "g": "foam", "b": "pine", "a": "rose"}
DRAWN_MOON = DRAWN | {"g": "pine", "b": "iris"}  # Moon's foam is too pale for the mascot's skin
look = Look()  # the one in use
_system = None  # the system's own color, as last read
_accent = None  # the same, if the theme takes it
_shown = None  # what apply() has set


@functools.cache
def desktop():
    return Desktop()


def is_dark():
    """Whether the system is dark."""
    return desktop().dark()


def night():
    """Whether Argo is dark."""
    return is_dark() if look.shade == "system" else look.shade == "dark"


def colors(dark, theme="rose-pine", accent=None):
    """Letter or name -> QColor. accent: the system's color, for the theme that takes it when dark."""
    _, day, moon = THEMES[theme]
    names = {name: QColor(color) for name, color in (moon if dark else day).items()}
    if accent and dark:
        names["rose"] = accent
        names["foam"] = readable(accent, names["surface"])
    found = {letter: names[name] for letter, name in (DRAWN_MOON if dark else DRAWN).items()}
    return names | found | {
        "k": names["muted" if dark else "text"], "w": names["surface"], "s": QColor(day["love"]),
        "answer": names["foam" if dark else "pine"], "dark": QColor(moon["base"]), "light": QColor(day["surface"])}


RIGHT = ("k...", "kk..", "kkk.", "kkkk", "kkk.", "kk..", "k...")
DOWN = ("kkkkkkk", ".kkkkk.", "..kkk..", "...k...")
INK = colors(False)  # letter or name -> QColor, of the theme in use


@functools.cache
def _folder():
    """Holds pictures for the style sheet and the symbols in the theme's colors, until Argo closes."""
    return tempfile.TemporaryDirectory(prefix="argo-notes-")


def contrast(one, other):
    """As WCAG has it, from 1 to 21."""
    def light(color):
        parts = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4
                 for x in (color.redF(), color.greenF(), color.blueF())]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]
    high, low = sorted((light(one), light(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def mix(one, other, part):
    """The first color with this part of the other."""
    return QColor(*(round(a + (b - a) * part) for a, b in zip(one.getRgb()[:3], other.getRgb()[:3], strict=True)))


def readable(color, paper):
    """The color, made lighter until text in it can be read on this paper."""
    return next(x for x in (mix(color, QColor("white"), step / 20) for step in range(21)) if contrast(x, paper) >= 4.5)


def label_on(fill):
    """The color of letters on this one."""
    return max(INK["dark"], INK["light"], key=lambda x: contrast(x, fill))


def exact(size, bold=False):
    """Letters of the chosen font, exactly this many pixels high."""
    made = QFont(look.font or system_font())
    made.setPixelSize(size)
    made.setBold(bold)
    made.setStyleStrategy(QFont.NoAntialias if look.letters == "pixel" else QFont.PreferAntialias)
    return made


def font(size, bold=False, code=False):
    """Letters of about this many pixels: pixel letters, or the chosen font. code: all of one width."""
    made = exact(size, bold)
    if look.letters == "pixel" and pixel_fonts():
        name, size = pixel_font(size, bold, code)
        made.setFamilies([name, made.family()])  # the second has what the first lacks
        made.setPixelSize(size)
        made.setHintingPreference(QFont.PreferFullHinting)  # letters stand on whole pixels, or strokes would vary
    elif code:
        made.setFamilies(["DejaVu Sans Mono", "Menlo", "Consolas"])
    return made


def scaled(size):
    """A size that is meant for text of 14 pixels, for the chosen one."""
    return round(size * look.size / 14)


def text_font(size=14, bold=False, code=False):
    """For pages and notes: also in the chosen size and style."""
    made = font(scaled(size), bold or "bold" in look.style, code)
    made.setItalic("italic" in look.style)
    return made


def label_font(bold=False):
    """For buttons, lists and labels. They grow only half as much, so that the window still fits the screen."""
    return font(min(max(13 + (look.size - 14) // 2, 11), 17), bold)


def box(painter, x, y, w, h, color):
    """A filled box with stepped corners, in picture pixels. color: a name in INK or a QColor."""
    color = INK[color] if isinstance(color, str) else color
    for y_in, x_in in enumerate((4, 2, 1, 1, 0)):
        if w > 2 * x_in and h > 2 * y_in:
            painter.fillRect((x + x_in) * U, (y + y_in) * U, (w - 2 * x_in) * U, (h - 2 * y_in) * U, color)


def line(painter, start, end, color, thick=1, dashed=False):
    """A line of picture pixels. thick: how many of them. dashed: four and four."""
    x, y = round(start.x() / U), round(start.y() / U)
    far, down = round(end.x() / U) - x, round(end.y() / U) - y
    steps, steep = max(abs(far), abs(down), 1), abs(down) > abs(far)
    runs = []  # (place across, first and last place along) of dots that lie in a row
    for i in range(steps + 1):
        if dashed and i // 4 % 2:
            continue
        along, across = (y + round(down * i / steps), x + round(far * i / steps)) if steep else (x + round(far * i / steps), y + round(down * i / steps))
        if runs and runs[-1][0] == across and abs(runs[-1][2] - along) == 1:
            runs[-1][2] = along
        else:
            runs.append([across, along, along])
    for across, first, last in runs:
        place, long = min(first, last), abs(last - first) + 1
        across -= (thick - 1) // 2
        painter.fillRect(*((across * U, place * U, thick * U, long * U) if steep else (place * U, across * U, long * U, thick * U)), color)


def arrow_head(painter, start, end, color, size=5):
    """The point of an arrow at the end of a line, in picture pixels."""
    x, y = end.x() - start.x(), end.y() - start.y()
    far = max((x * x + y * y) ** 0.5, 1e-9)
    x, y, tip_x, tip_y = x / far, y / far, round(end.x() / U), round(end.y() / U)
    for row in range(-size, size + 1):
        for column in range(-size, size + 1):
            back, side = -(column * x + row * y), abs(column * y - row * x)
            if -0.3 <= back <= size - 0.5 and side <= back * 0.6 + 0.5:
                painter.fillRect((tip_x + column) * U, (tip_y + row) * U, U, U, color)


def _picture(name, w, h, draw):
    """Save a picture of w by h picture pixels; its path for the style sheet."""
    image = QImage(w * U, h * U, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    draw(painter)
    painter.end()
    path = Path(_folder().name) / f"{name}-{shade()}.png"
    image.save(str(path))
    return path.as_posix()


def shade():
    """A name for the colors in use, for pictures that are kept."""
    return f"{look.theme}-{'dark' if night() else 'light'}{_accent.name()[1:] if _accent else ''}"


def _frame(name, edge, inside, below=True):
    def draw(painter):
        more = 0 if below else 8
        box(painter, 0, 0, 13, 13 + more, edge)
        box(painter, 1, 1, 11, 11 + more, INK[inside].lighter(112) if night() else mix(INK[inside], INK["k"], 0.16))
        box(painter, 2, 2, 9, 9 + more, inside)
    return _picture(name, 13, 13, draw)


def _dots(name, rows, color):
    def draw(painter):
        for y, row in enumerate(rows):
            for x, dot in enumerate(row):
                if dot != ".":
                    painter.fillRect(x * U, y * U, U, U, INK[color])
    return _picture(name, len(rows[0]), len(rows), draw)


def _tick(name, on):
    def draw(painter):
        painter.fillRect(0, U, 9 * U, 7 * U, INK["k"])
        painter.fillRect(U, 0, 7 * U, 9 * U, INK["k"])
        painter.fillRect(U, U, 7 * U, 7 * U, INK["r" if on else "w"])
        if on:
            for x, y in ((2, 4), (3, 5), (4, 4), (5, 3), (6, 2), (3, 4), (4, 5), (5, 4), (6, 3)):
                painter.fillRect(x * U, y * U, U, U, label_on(INK["r"]))
    return _picture(name, 9, 9, draw)


def tick(on):
    """The picture of a tick box."""
    return QPixmap(_tick("on" if on else "off", on))


BULLETS = {  # of a journal, in picture pixels; the boxes of tasks are ticks
    "moved": ("iris", (".........", "..xx.....", "...xx....", "....xx...", ".....xx..", "....xx...", "...xx....", "..xx.....", ".........")),
    "scheduled": ("gold", (".........", ".....xx..", "....xx...", "...xx....", "..xx.....", "...xx....", "....xx...", ".....xx..", ".........")),
    "dropped": ("love", (".........", ".xx...xx.", "..xx.xx..", "...xxx...", "....x....", "...xxx...", "..xx.xx..", ".xx...xx.", ".........")),
    "event": ("foam", (".........", "...xxx...", "..x...x..", ".x.....x.", ".x.....x.", ".x.....x.", "..x...x..", "...xxx...", ".........")),
    "note": ("text", (".........", ".........", ".........", ".........", ".xxxxxxx.", ".........", ".........", ".........", "........."))}


def bullet(name):
    """The picture of a bullet of the journal, by its name there."""
    if name in ("task", "done"):
        return tick(name == "done")
    color, rows = BULLETS[name]
    return QPixmap(_dots(f"bullet-{name}", rows, color))


CROSS = ("k.....k", ".k...k.", "..k.k..", "...k...", "..k.k..", ".k...k.", "k.....k")
GRIP = ("kk", "kk", "..", "kk", "kk", "..", "kk", "kk")


def _large(name):
    """A symbol as a file, for the style sheet."""
    path = Path(_folder().name) / f"large-{name}-{shade()}.png"
    symbol(name).pixmap(48, 48).save(str(path))
    return path.as_posix()


def style_sheet():
    c = {name: color.name() for name, color in INK.items()}

    def frame(path):
        return f'border: {EDGE}px; border-image: url("{path}") {EDGE} {EDGE} {EDGE} {EDGE} stretch stretch;'
    panel, field = _frame("panel", "k", "surface"), _frame("field", "k", "surface")
    focus = _frame("focus", "gold", "surface")
    return f"""
    QToolTip {{ background: {c['overlay']}; color: {c['text']}; border: 2px solid {c['k']}; padding: 3px; }}
    QTextBrowser, QPlainTextEdit, QTreeView {{ {frame(panel)} background: transparent; color: {c['text']};
        selection-background-color: {c['high']}; selection-color: {c['text']}; }}
    QLineEdit {{ {frame(field)} color: {c['text']}; placeholder-text-color: {c['subtle']}; min-height: 18px;
        selection-background-color: {c['high']}; selection-color: {c['text']}; }}
    QLineEdit:focus, QPlainTextEdit:focus, QTreeView:focus {{ {frame(focus)} }}
    QLineEdit {{ lineedit-clear-button-icon: url("{_dots("clear", CROSS, "subtle")}"); }}
    QMessageBox {{ messagebox-warning-icon: url("{_large("warning")}"); messagebox-critical-icon: url("{_large("warning")}");
        messagebox-question-icon: url("{_large("question")}"); messagebox-information-icon: url("{_large("idea")}"); }}
    QSplitter::handle {{ image: url("{_dots("grip", GRIP, "high")}"); }}
    QTreeView {{ outline: 0; icon-size: 32px; show-decoration-selected: 1; }}
    QTreeView::item {{ padding: 0; border: 0; }}
    QTreeView::item:hover, QTreeView::branch:hover {{ background: {c['low']}; }}
    QTreeView::item:selected, QTreeView::branch:selected {{ background: {c['high']}; color: {c['text']}; }}
    QTreeView::branch:closed:has-children {{ image: url("{_dots("closed", RIGHT, "subtle")}"); }}
    QTreeView::branch:open:has-children {{ image: url("{_dots("open", DOWN, "subtle")}"); }}
    QTabWidget::pane {{ border: 0; border-top: 2px solid {c['k']}; }}
    QTabBar {{ qproperty-drawBase: 0; }}
    QTabBar::tab {{ {frame(_frame("tab", "k", "overlay", below=False))} color: {c['text']}; padding: 0 -4px; margin-right: 3px;
        margin-top: 3px; }}
    QTabBar::tab:selected {{ {frame(_frame("tab-on", "k", "rose", below=False))} color: {label_on(INK['rose']).name()};
        margin-top: 0; }}
    QMenu, QComboBox QAbstractItemView {{ background: {c['surface']}; color: {c['text']}; border: 2px solid {c['k']}; }}
    QMenu::item {{ padding: 5px 24px 5px 8px; }}
    QMenu::icon {{ padding-left: 8px; }}
    QMenu::item:selected, QComboBox QAbstractItemView::item:selected {{ background: {c['high']}; color: {c['text']}; }}
    QMenu::item:disabled {{ color: {c['muted']}; }}
    QMenu::separator {{ height: 3px; background: {c['med']}; margin: 3px 6px; }}
    QMenu::right-arrow {{ image: url("{_dots("more", RIGHT, "subtle")}"); margin-right: 6px; }}
    QCheckBox {{ color: {c['text']}; spacing: 6px; }}
    QCheckBox:disabled {{ color: {c['muted']}; }}
    QCheckBox::indicator, QTreeWidget::indicator, QMenu::indicator {{ width: 18px; height: 18px; image: url("{_tick("off", False)}"); }}
    QMenu::indicator {{ margin-left: 6px; }}
    QCheckBox::indicator:checked, QTreeWidget::indicator:checked, QMenu::indicator:checked {{ image: url("{_tick("on", True)}"); }}
    QScrollBar {{ background: transparent; border: 0; }}
    QScrollBar:vertical {{ width: 12px; }}
    QScrollBar:horizontal {{ height: 12px; }}
    QScrollBar::handle {{ background: {c['high']}; border: 2px solid {c['k']}; }}
    QScrollBar::handle:vertical {{ min-height: 30px; }}
    QScrollBar::handle:horizontal {{ min-width: 30px; }}
    QScrollBar::handle:hover {{ background: {c['rose']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
    QDialogButtonBox QPushButton {{ {frame(_frame("button", "k", "overlay"))} color: {c['text']}; font-weight: bold;
        min-width: 60px; min-height: 18px; }}
    QDialogButtonBox QPushButton:default {{ {frame(_frame("main", "k", "rose"))} color: {label_on(INK['rose']).name()}; }}
    """


def _palette():
    made, role = QPalette(), QPalette.ColorRole
    for name, color in {role.Window: "base", role.WindowText: "text", role.Base: "surface", role.AlternateBase: "low",
                        role.Text: "text", role.Button: "overlay", role.ButtonText: "text", role.BrightText: "love",
                        role.ToolTipBase: "overlay", role.ToolTipText: "text", role.Highlight: "high",
                        role.HighlightedText: "text", role.Link: "answer", role.LinkVisited: "iris",
                        role.PlaceholderText: "subtle", role.Light: "surface", role.Midlight: "low", role.Mid: "med",
                        role.Dark: "high", role.Shadow: "k", role.Accent: "rose"}.items():
        made.setColor(name, INK[color])
    for name in (role.WindowText, role.Text, role.ButtonText):
        made.setColor(QPalette.ColorGroup.Disabled, name, INK["muted"])
    return made


def apply(chosen=None):
    """Give the application this look, or the one it has again as the system may have changed. True if that is new."""
    global look, _system, _accent, _shown
    look, app = chosen or look, QApplication.instance()
    takes = look.theme == "system"
    if takes or not _system:
        app.setPalette(QPalette())  # ours would hide that of the system
        _system = QColor(app.palette().highlight().color())
    _accent = _system if takes else None
    if not takes and _shown == state():
        return False
    INK.update(colors(night(), look.theme, _accent))
    app.setStyle("Fusion")
    app.setPalette(_palette())
    app.setFont(label_font())
    app.setStyleSheet(style_sheet())
    new, _shown = _shown != state(), state()
    return new


def state():
    """All that decides how things look now."""
    return look, shade()


def swatch(name):
    """A small picture of a theme, as it would be now."""
    ink = colors(night(), name, _system if name == "system" else None)
    picture = QPixmap(16, 16)
    painter = QPainter(picture)
    for number, color in enumerate(("base", "rose", "foam", "iris")):
        painter.fillRect(number % 2 * 8, number // 2 * 8, 8, 8, ink[color])
    painter.end()
    return QIcon(picture)


def _fine(path):
    """A picture of scripts/hd_art.py: its numbers stay, the colors behind them are exchanged."""
    image = QImage(str(path))
    table = [0]
    for letter in hd_art.LETTERS:
        color = INK["text"] if letter == "w" and night() else INK[letter]
        table += [QColor(*hd_art.tone(color.getRgb()[:3], number)).rgba() for number in range(hd_art.TONES)]
    image.setColorTable(table)
    image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    made = QIcon(QPixmap.fromImage(image))
    for size in (32, 48, 64, 128):
        if size % image.width() == 0:  # whole dots
            made.addPixmap(QPixmap.fromImage(image.scaled(size, size)))
    return made


@functools.lru_cache(maxsize=256)
def _icon(path, shade):
    fine = path.parent.parent / "hd" / f"{path.stem}.png"
    if fine.is_file():
        return _fine(fine)
    text = path.read_text(encoding="utf-8")
    # Paper stays light in a dark theme: the mascot's belly and the pages of a book.
    drawn = {PALETTE[x].lower(): (INK["text"] if x == "w" and night() else INK[x]).name() for x in PALETTE}
    made = Path(_folder().name) / f"{path.stem}-{shade}.svg"
    made.write_text(re.sub(r"#[0-9a-f]{6}", lambda m: drawn.get(m[0], m[0]), text), encoding="utf-8")
    return QIcon(str(made))


def icon(path):
    """A picture of assets/pixel in the colors of the theme."""
    return _icon(Path(path), shade())


def symbol(name):
    """The picture of one of the pixel symbols."""
    return icon(ROOT / f"assets/pixel/{name}.svg")


MARKS = {"\u26a0\ufe0f": "warning", "\u26a0": "warning", "\u2705": "check"}  # emoji drawn as pictures of ours


def pictures(document):
    """Draw the symbols in a page, in the colors of the theme."""
    cursor = document.find(QRegularExpression("\u26a0\ufe0f?|\u2705"))
    while not cursor.isNull():
        old = cursor.charFormat()
        if old.fontFixedPitch() or cursor.blockFormat().hasProperty(QTextFormat.BlockCodeFence):
            place = cursor.selectionEnd()  # code is shown as it is
        else:
            look = QTextImageFormat()
            look.merge(old)
            look.setObjectType(QTextFormat.ImageObject)
            look.setName(f"pixel:{MARKS[cursor.selectedText()]}-16")
            cursor.insertText("\ufffc", look)
            place = cursor.position()
        cursor = document.find(QRegularExpression("\u26a0\ufe0f?|\u2705"), place)
    cursor = document.find("\ufffc")
    while not cursor.isNull():
        look = cursor.charFormat().toImageFormat()
        if found := re.fullmatch(r"pixel:([a-z-]+)-(\d+)", look.name()):
            size = int(found[2])
            picture = symbol(found[1]).pixmap(size, size)
            document.addResource(QTextDocument.ImageResource, QUrl(look.name()), picture)
            look.setWidth(size)
            look.setHeight(size)
            look.setVerticalAlignment(QTextCharFormat.AlignMiddle)
            cursor.setCharFormat(look)
        cursor = document.find("\ufffc", cursor.selectionEnd())


def mark():
    """What is behind a marked text."""
    return mix(INK["surface"], INK["gold"], 0.35)


def _property(kind):
    return QTextFormat.UserProperty + 1 + list(styles.KINDS).index(kind)


def styles_of(look):
    """The styles that a piece of a page has, but for bold, which headings have too."""
    found = {x for x in ("marked", *styles.COLORS) if look.hasProperty(_property(x))}
    return found | ({"italic"} if look.fontItalic() else set()) | ({"struck"} if look.fontStrikeOut() else set())


def _styles(document):
    """Take out the letters that styles.for_qt() put in, and color what is between them."""
    signs = QRegularExpression(f"[{chr(styles.START)}-{chr(styles.START + len(styles.KINDS))}{styles.END}]")
    whole = QTextCursor(document)
    whole.beginEditBlock()  # else the page would be laid out again at every step
    opened, cursor = [], document.find(signs)
    while not cursor.isNull():
        letter, place = cursor.selectedText(), cursor.selectionStart()
        cursor.removeSelectedText()
        if letter != styles.END:
            opened.append((place, list(styles.KINDS)[ord(letter) - styles.START]))
        elif opened:
            start, kind = opened.pop()
            look = QTextCharFormat()
            look.setProperty(_property(kind), True)
            cursor.setPosition(start)
            cursor.setPosition(place, QTextCursor.KeepAnchor)
            cursor.mergeCharFormat(look)
        cursor = document.find(signs, place)
    found, block = [], document.begin()
    while block.isValid():
        pieces = block.begin()
        while not pieces.atEnd():
            piece = pieces.fragment()
            if kinds := styles_of(piece.charFormat()) - {"italic", "struck"}:
                found.append((piece.position(), piece.length(), kinds))
            pieces += 1
        block = block.next()
    cursor = QTextCursor(document)
    for start, length, kinds in found:
        look = QTextCharFormat()
        if color := next((x for x in styles.COLORS if x in kinds), None):
            look.setForeground(INK[styles.COLORS[color]])
        if "marked" in kinds:
            look.setBackground(mark())
        cursor.setPosition(start)
        cursor.setPosition(start + length, QTextCursor.KeepAnchor)
        cursor.mergeCharFormat(look)
    whole.endEditBlock()


class Page(QTextBrowser):
    """Shows a page. What is copied from it has the marks as text again."""

    entered = Signal(str, float)  # a double click: the words there, and how far down the page they are

    def __init__(self):
        super().__init__()
        self.editable = False

    def mouseDoubleClickEvent(self, event):
        if self.editable and event.button() == Qt.LeftButton:
            block = self.cursorForPosition(event.position().toPoint()).block()
            self.entered.emit(block.text(), block.blockNumber() / self.document().blockCount())
        else:
            super().mouseDoubleClickEvent(event)

    def createMimeDataFromSelection(self):
        chosen, text = self.textCursor(), self.textCursor().selection().toPlainText()
        cursor = self.document().find("\ufffc", chosen.selectionStart())
        while not cursor.isNull() and cursor.selectionEnd() <= chosen.selectionEnd():
            name = cursor.charFormat().toImageFormat().name()
            text = text.replace("\ufffc", next((x for x, y in MARKS.items() if name == f"pixel:{y}-16"), ""), 1)
            cursor = self.document().find("\ufffc", cursor.selectionEnd())
        copied = QMimeData()
        copied.setText(text)
        return copied


def code_font(bold=False):
    """For code in a page. Smooth: the font of the system for it, as Qt has it."""
    made = text_font(14, bold, code=True)
    if look.letters != "pixel" or not pixel_fonts():
        made.setFamilies([QFontDatabase.systemFont(QFontDatabase.FixedFont).family()])
    return made


def _pieces(block):
    """The parts of a block that look alike."""
    found, pieces = [], block.begin()
    while not pieces.atEnd():
        found.append(pieces.fragment())
        pieces += 1
    return found


def _chosen(document, piece):
    cursor = QTextCursor(document)
    cursor.setPosition(piece.position())
    cursor.setPosition(piece.position() + piece.length(), QTextCursor.KeepAnchor)
    return cursor


def _letters(document, piece, letters):
    """Give a piece of a page this font and size; whether it is italic, struck or a link stays."""
    look = piece.charFormat()
    look.clearProperty(QTextFormat.FontSizeAdjustment)  # Qt's own, for headings, would win over the size
    look.setFontFamilies(letters.families())
    look.setProperty(QTextFormat.FontPixelSize, letters.pixelSize())
    look.setFontWeight(letters.weight())
    look.setFontStyleStrategy(letters.styleStrategy())
    look.setFontHintingPreference(letters.hintingPreference())
    _chosen(document, piece).setCharFormat(look)


def dress(document, links=False):
    """Give a page the theme: pixel headings in its colors, and frames for tables, code and quotes.

    links: also give links the color of the theme, needed when it changed after the page was read.
    """
    tones = {1: "love", 2: "answer", 3: "iris", 4: "gold"}
    cursor, block = QTextCursor(document), document.begin()
    cursor.beginEditBlock()
    while block.isValid():
        style, level = block.blockFormat(), block.blockFormat().headingLevel()
        cursor.setPosition(block.position())
        cursor.movePosition(QTextCursor.EndOfBlock, QTextCursor.KeepAnchor)
        if level:
            look = QTextCharFormat()
            look.setForeground(INK[tones.get(level, "iris")])
            cursor.mergeCharFormat(look)
            for piece in _pieces(block):
                _letters(document, piece, text_font({1: 22, 2: 17, 3: 17}.get(level, 14), True))
            style.setTopMargin(6 if level == 1 else 16)
            style.setBottomMargin(6)
        elif not cursor.currentTable():
            style.setTopMargin(3)
            style.setBottomMargin(3 if block.textList() else 6)
        if style.hasProperty(QTextFormat.BlockQuoteLevel) or style.hasProperty(QTextFormat.BlockCodeFence):
            style.setBackground(INK["overlay"])
            style.setTopMargin(8 if block.text().startswith("\ufffc") else 0)  # a gap above a callout
            style.setBottomMargin(0)
        if style != block.blockFormat():
            cursor.setBlockFormat(style)
        for piece in _pieces(block) if not level else ():
            if piece.charFormat().fontFixedPitch() or style.hasProperty(QTextFormat.BlockCodeLanguage):
                _letters(document, piece, code_font(piece.charFormat().fontWeight() >= QFont.Bold))
            if links and piece.charFormat().isAnchor():
                look = QTextCharFormat()
                look.setForeground(INK["answer"])
                _chosen(document, piece).mergeCharFormat(look)
        block = block.next()
    for table in document.rootFrame().childFrames():
        if isinstance(table, QTextTable):
            look = table.format()
            look.setBorder(U)
            look.setBorderStyle(QTextFrameFormat.BorderStyle_Solid)
            look.setBorderBrush(INK["high"])
            look.setBorderCollapse(True)
            look.setCellPadding(5)
            table.setFormat(look)
            for column in range(table.columns()):
                cell = table.cellAt(0, column)
                shade = cell.format()
                shade.setBackground(INK["overlay"])
                cell.setFormat(shade)
    cursor.endEditBlock()
    _styles(document)
    pictures(document)
