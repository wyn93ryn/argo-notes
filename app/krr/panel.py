"""The KRR tab (knowledge representation and reasoning): the core of a text, and one of six pictures of how it hangs together."""
import html
import math

from look import theme
from look.pixels import PixelButton, PixelChoice
from look.theme import INK, U, box, mix
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QFontMetrics, QImage, QPainter, QTextOption
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QScrollArea,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from krr import analysis, techniques

VIEWS = {"knowledge": ("Knowledge graph", "Who does what to whom: things, and the relation that a sentence states between them."),
         "rhetoric": ("Rhetorical structure", ("Which part of the text serves which: a cause, a contrast, an example. "
                                               "The further left, the closer to the main point.")),
         "network": ("Semantic network", "Words that stand together in the same sentences. The thicker the line, the more often."),
         "vectors": ("Vector embeddings", ("Distributional semantics: words are near each other if they keep the same company, here and in your Library and notes. "
                                           "The thicker the line, the nearer.")),
         "graph": ("Graph embeddings", ("Neuro-symbolic: rules suggest facts that nobody stated, and vectors learned from the facts rank them. "
                                        "Dashed lines with “?” are such guesses.")),
         "ontology": ("Ontology", "What is a kind of what, and what each kind does. Arrows go from a thing to its kind.")}
NEW = ("vectors", "graph", "ontology")  # each with a summary of its own
SIZES = {12: "12 words", 20: "20 words", 30: "30 words"}
TONES = ("foam", "gold", "iris", "rose", "pine", "love")
WRAP = QTextOption()
WRAP.setWrapMode(QTextOption.WrapAtWordBoundaryOrAnywhere)


def arrange(names, edges):
    """{name: (x, y)}, each from 0 to 1: ties pull, all others push (Fruchterman and Reingold). Always the same for one graph."""
    count = len(names)
    at = {x: [0.5 + 0.4 * math.cos(2 * math.pi * i / count), 0.5 + 0.4 * math.sin(2 * math.pi * i / count)]
          for i, x in enumerate(names)}
    best = 0.8 / math.sqrt(max(count, 1))
    for step in range(160):
        move = {x: [0.0, 0.0] for x in names}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                x, y = at[a][0] - at[b][0], at[a][1] - at[b][1]
                push = best * best / max(x * x + y * y, 1e-4)
                for one, sign in ((a, 1), (b, -1)):
                    move[one][0] += sign * x * push
                    move[one][1] += sign * y * push
        for a, b, _, _ in edges:
            x, y = at[a][0] - at[b][0], at[a][1] - at[b][1]
            pull = math.hypot(x, y) / best
            for one, sign in ((a, -1), (b, 1)):
                move[one][0] += sign * x * pull
                move[one][1] += sign * y * pull
        heat = 0.1 * (1 - step / 160)
        for name in names:
            x, y = move[name]
            x, y = x + (0.5 - at[name][0]) * 0.6, y + (0.5 - at[name][1]) * 0.6  # parts without a tie stay near
            far = max(math.hypot(x, y), 1e-9)
            at[name][0] += x / far * min(far, heat)
            at[name][1] += y / far * min(far, heat)
    for side in (0, 1):  # fill the room
        low, high = min((x[side] for x in at.values()), default=0), max((x[side] for x in at.values()), default=1)
        for place in at.values():
            place[side] = (place[side] - low) / (high - low) if high - low > 1e-6 else 0.5
    return {x: tuple(y) for x, y in at.items()}


class Net(QWidget):
    """Words or things as boxes, with the ties between them. Boxes can be dragged."""

    chosen = Signal(str)  # the key of a box, or "" for none

    def __init__(self):
        super().__init__(focusPolicy=Qt.StrongFocus)
        self.setMinimumSize(360, 300)
        self.nodes, self.edges, self.places, self.boxes = [], [], {}, {}
        self.groups, self.picked, self.held, self.arrows = {}, "", None, False

    def show_graph(self, nodes, edges, arrows):
        self.nodes, self.edges, self.arrows, self.picked = nodes, edges, arrows, ""
        names = [x[0] for x in nodes]
        self.places, self.groups = arrange(names, edges), analysis.groups(names, edges)
        self.setAccessibleName(f"{len(nodes)} words, {len(edges)} ties")
        self.setAccessibleDescription("; ".join(f"{a} {relation or '-'} {b}" for a, b, relation, _ in edges))
        self.fit()

    def _font(self, number):
        size = theme.label_font().pixelSize()
        return theme.font(size + (4 if number < len(self.nodes) / 6 else 2 if number < len(self.nodes) / 2 else 0), number < len(self.nodes) / 3)

    def _label(self, number):
        return QFontMetrics(self._font(number)).elidedText(self.nodes[number][1], Qt.ElideRight, max(min(self.width() // 3, 240), 80))

    def fit(self):
        """Put the boxes in the widget so that none covers another, as far as there is room."""
        for room in (46, 38, 30, 22, 16) if self.arrows else (8,):  # wide enough for an arrow and its word, if they fit
            if self._spread(room):
                break
        self.update()

    def _spread(self, room):
        """Whether all boxes have this much room between them."""
        self.boxes = {}
        for number, (name, _, _) in enumerate(self.nodes):
            metrics = QFontMetrics(self._font(number))
            w, h = metrics.horizontalAdvance(self._label(number)) + 20, metrics.height() + 12
            x, y = self.places[name]
            self.boxes[name] = QRectF(8 + x * (self.width() - w - 16), 8 + y * (self.height() - h - 16), w, h)
        names = list(self.boxes)
        for _ in range(80):
            moved = False
            for i, a in enumerate(names):
                for b in names[i + 1:]:
                    one, other = self.boxes[a], self.boxes[b]
                    x = min(one.right(), other.right()) - max(one.left(), other.left()) + room
                    y = min(one.bottom(), other.bottom()) - max(one.top(), other.top()) + room
                    if x <= 0 or y <= 0:
                        continue
                    moved = True
                    if y <= x:
                        way = 1 if one.center().y() >= other.center().y() else -1
                        one.translate(0, way * y / 2)
                        other.translate(0, -way * y / 2)
                    else:
                        way = 1 if one.center().x() >= other.center().x() else -1
                        one.translate(way * x / 2, 0)
                        other.translate(-way * x / 2, 0)
                    self._keep(one)
                    self._keep(other)
            if not moved:
                return True
        return False

    def _keep(self, rect):
        rect.moveLeft(min(max(rect.left(), 4), max(self.width() - rect.width() - 4, 4)))
        rect.moveTop(min(max(rect.top(), 4), max(self.height() - rect.height() - 4, 4)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit()

    def pick(self, name):
        self.picked = name
        self.update()

    def at(self, place):
        return next((x for x in reversed(self.boxes) if self.boxes[x].contains(place)), "")

    def mousePressEvent(self, event):
        name = self.at(event.position())
        self.held = (name, event.position() - self.boxes[name].topLeft()) if name else None
        self.pick(name)
        self.chosen.emit(name)

    def mouseMoveEvent(self, event):
        if self.held:
            rect = self.boxes[self.held[0]]
            rect.moveTopLeft(event.position() - self.held[1])
            self._keep(rect)
            self.update()

    def mouseReleaseEvent(self, _event):
        self.held = None

    def keyPressEvent(self, event):
        step = {Qt.Key_Right: 1, Qt.Key_Down: 1, Qt.Key_Left: -1, Qt.Key_Up: -1}.get(event.key())
        if step and self.nodes:
            names = [x[0] for x in self.nodes]
            at = names.index(self.picked) + step if self.picked else 0
            self.pick(names[at % len(names)])
            self.chosen.emit(self.picked)
        else:
            super().keyPressEvent(event)

    @staticmethod
    def _border(rect, goal):
        """Where the line from the middle of this box to the goal leaves it."""
        x, y = goal.x() - rect.center().x(), goal.y() - rect.center().y()
        part = min(rect.width() / 2 / abs(x) if x else math.inf, rect.height() / 2 / abs(y) if y else math.inf, 1)
        return rect.center() + QPointF(x * part, y * part)

    def paintEvent(self, _event):
        painter = QPainter(self)
        labels = []
        top = max((x[3] for x in self.edges), default=1)
        for a, b, relation, weight in sorted(self.edges, key=lambda x: self.picked in x[:2]):
            mine = self.picked and self.picked in (a, b)
            color = INK["gold"] if mine else mix(INK["surface"], INK["subtle"], 0.25 if self.picked else 0.6)
            start = self._border(self.boxes[a], self.boxes[b].center())
            end = self._border(self.boxes[b], self.boxes[a].center())
            guess = relation.endswith("?")
            if guess and not mine:
                color = mix(INK["surface"], INK["love"], 0.7 if not self.picked else 0.3)
            theme.line(painter, start, end, color, 1 if self.arrows else 1 + round(2 * (weight - 1) / max(top - 1, 1)), guess)
            if self.arrows:
                theme.arrow_head(painter, start, end, color)
            if relation and (mine or not self.picked):
                labels.append((relation, start, end, mine))
        painter.setFont(theme.font(max(theme.label_font().pixelSize() - 2, 11)))
        taken = [x.toRect() for x in self.boxes.values()]
        for text, start, end, mine in labels:
            text = painter.fontMetrics().elidedText(text, Qt.ElideRight, 150)
            place = self._free(start, end, painter.fontMetrics().size(0, text), taken)
            taken.append(place)
            painter.save()
            painter.translate(place.topLeft())
            box(painter, 0, 0, place.width() // U, place.height() // U, "gold" if mine else "high")
            box(painter, 1, 1, place.width() // U - 2, place.height() // U - 2, "surface")
            painter.restore()
            painter.setPen(INK["text" if mine else "subtle"])
            painter.drawText(place, Qt.AlignCenter, text)
        near = {x for a, b, _, _ in self.edges for x in (a, b) if self.picked in (a, b)} | {self.picked}
        for number, (name, _, _) in enumerate(self.nodes):
            rect, fill = self.boxes[name], INK[TONES[self.groups[name] % len(TONES)]]
            faint = self.picked and name not in near
            if faint:
                fill = mix(INK["surface"], fill, 0.35)
            painter.save()
            painter.translate(round(rect.x() / U) * U, round(rect.y() / U) * U)
            w, h = round(rect.width()) // U, round(rect.height()) // U
            box(painter, 0, 0, w, h, "gold" if name == self.picked else "high" if faint else "k")
            box(painter, 1, 1, w - 2, h - 2, fill.darker(122))
            box(painter, 1, 1, w - 2, h - 3, fill)
            painter.fillRect(5 * U, U, (w - 10) * U, U, fill.lighter(118))  # light from above, as on a button
            painter.setPen(INK["subtle"] if faint else theme.label_on(fill))
            painter.setFont(self._font(number))
            painter.drawText(QRectF(0, 0, rect.width(), rect.height() - 2), Qt.AlignCenter, self._label(number))
            painter.restore()
        painter.end()

    def _free(self, start, end, size, taken):
        """Where the word of a line can be read: at its middle, or beside it where nothing else is."""
        w, h = -(-(size.width() + 12) // U) * U, -(-(size.height() + 4) // U) * U
        middle = (start + end) / 2
        room = [(x * w / 4, y * h / 2) for y in range(-2, 3) for x in range(-3, 4)]  # not so far that it seems to belong elsewhere
        first = None
        for x, y in sorted(room, key=lambda x: abs(x[0]) + abs(x[1])):
            place = QRect(round((middle.x() + x - w / 2) / U) * U, round((middle.y() + y - h / 2) / U) * U, w, h)
            first = first or place
            if self.rect().contains(place) and not any(place.intersects(other) for other in taken):
                return place
        return first


class Structure(QWidget):
    """The parts of the text in their order. Each is tied to the one it serves, which is further left."""

    STEP = 26

    def __init__(self):
        super().__init__()
        self.units, self.rows = [], []
        self.core = set()

    def show_units(self, units, core):
        self.units, self.core = units, core
        self.depths = analysis.depths(units)
        self.setAccessibleName("Rhetorical structure")
        self.setAccessibleDescription("; ".join(f"{x.relation or 'Main point'}: {x.text}" for x in units))
        self.fit()

    def fit(self):
        """The rows for this width: (place, text, tag)."""
        self.rows, y = [], 10
        sheet, tag = QImage(1, 1, QImage.Format_ARGB32_Premultiplied), QFontMetrics(self._tag_font())
        painter = QPainter(sheet)
        painter.setFont(theme.text_font(13))
        for unit, depth in zip(self.units, self.depths if self.units else [], strict=True):
            left = 14 + min(depth, 9) * self.STEP
            width = max(self.width() - left - 14, 120)
            high = math.ceil(painter.boundingRect(QRectF(0, 0, width - 20, 10_000), unit.text, WRAP).height())
            self.rows.append(QRect(left, y, width, high + tag.height() + 18))
            y += high + tag.height() + 26
        painter.end()
        self.setMinimumHeight(y)
        self.update()

    @staticmethod
    def _tag_font():
        return theme.font(max(theme.label_font().pixelSize() - 2, 11), True)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self.fit()

    def paintEvent(self, event):
        painter = QPainter(self)
        for unit, rect in zip(self.units, self.rows, strict=True):
            if unit.head is None:
                continue
            head = self.rows[unit.head]
            x, y = head.left() + 6, rect.top() + 12
            first, last = (head.bottom(), y) if head.top() < rect.top() else (y, head.top())
            if last < event.rect().top() or first > event.rect().bottom():
                continue
            color = INK[analysis.RELATIONS[unit.relation]]
            painter.fillRect(x, first, U, last - first + U, color)
            painter.fillRect(x, y, rect.left() - x, U, color)
        for unit, rect in zip(self.units, self.rows, strict=True):
            if not rect.intersects(event.rect()):
                continue
            main, strong = unit.head is None, unit.sentence in self.core
            color = INK["rose" if main else analysis.RELATIONS[unit.relation]]
            painter.save()
            painter.translate(rect.topLeft())
            w, h = rect.width() // U, rect.height() // U
            box(painter, 0, 0, w, h, color if strong or main else "high")
            box(painter, 1, 1, w - 2, h - 2, mix(INK["surface"], color, 0.14) if strong or main else INK["surface"])
            name = "Main point" if main else unit.relation
            painter.setFont(self._tag_font())
            size = painter.fontMetrics().size(0, name)
            tag = QRect(8, 6, size.width() + 14, size.height() + 2)
            tag.setSize(QSize(tag.width() + tag.width() % U, tag.height() + tag.height() % U))
            painter.translate(tag.topLeft())
            box(painter, 0, 0, tag.width() // U, tag.height() // U, color)
            painter.translate(-tag.topLeft())
            painter.setPen(theme.label_on(color))
            painter.drawText(tag, Qt.AlignCenter, name)
            painter.setFont(theme.text_font(13))
            painter.setPen(INK["text"])
            painter.drawText(QRectF(10, tag.bottom() + 5, rect.width() - 20, rect.height()), unit.text, WRAP)
            painter.restore()
        painter.end()


class Krr(QWidget):
    asked = Signal(str)  # a prompt for Claude
    kept = Signal(str, str)  # a title and the text of a new note
    configured = Signal(str, int)  # the picture and the number of words chosen

    def __init__(self, fill, today, view=None, size=None, others=list):
        """fill(menu) lists the texts to choose from. today() is the date for a note. others() gives the words of each sentence of
        the Library and the notes, from which vectors are learned too."""
        super().__init__()
        self.others = others
        self.today, self.made, self.source, self.said = today, None, "", ""
        self.text, self.private = "", False
        choose, menu = PixelButton("Choose a text", "a"), QMenu(self)
        menu.aboutToShow.connect(lambda: fill(menu))
        choose.setMenu(menu)
        self.name = QLabel(textFormat=Qt.PlainText)
        self.name.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.view, self.size = PixelChoice(), PixelChoice()
        for name, (label, tip) in VIEWS.items():
            self.view.addItem(label, name)
            self.view.setItemData(self.view.count() - 1, tip, Qt.ToolTipRole)
        for number, label in SIZES.items():
            self.size.addItem(label, number)
        for widget, value, label in ((self.view, view or "knowledge", "Picture"), (self.size, size or 20, "How many words")):
            widget.setCurrentIndex(max(widget.findData(value), 0))
            widget.setAccessibleName(label)
            widget.setToolTip(label)
            widget.currentIndexChanged.connect(self._configured)
        self.about = QLabel(wordWrap=True)
        self.core = theme.Page()
        self.core.setOpenLinks(False)
        self.core.setFont(theme.text_font())
        self.core.anchorClicked.connect(lambda url: self.pick(QUrl.fromPercentEncoding(url.path().encode())))
        self.net, self.structure = Net(), Structure()
        self.net.chosen.connect(self._show_core)
        self.scroll = QScrollArea(widgetResizable=True, frameShape=QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.structure)
        self.scroll.viewport().setAutoFillBackground(False)
        self.structure.setAutoFillBackground(False)
        self.empty = QLabel("Choose a text: a page, a note, or what you have copied.", alignment=Qt.AlignCenter, wordWrap=True)
        self.stack = QStackedWidget()
        for widget in (self.empty, self.net, self.scroll):
            self.stack.addWidget(widget)
        paper = Paper()
        inner = QVBoxLayout(paper)
        inner.setContentsMargins(10, 10, 10, 10)
        inner.addWidget(self.stack)
        split = QSplitter(childrenCollapsible=False)
        split.addWidget(self.core)
        split.addWidget(paper)
        split.setSizes([330, 770])
        split.setStretchFactor(1, 1)
        self.closer = PixelButton("Read closer with Claude")
        self.closer.setToolTip("Sends this text to Anthropic. Claude finds the words, sentences, facts and structure anew.")
        self.closer.clicked.connect(lambda: self.asked.emit(analysis.prompt(self.made)))
        self.keep = PixelButton("Keep as a note")
        self.keep.clicked.connect(self._keep)
        self.state = QLabel(textFormat=Qt.PlainText, wordWrap=True)
        self.state.setMinimumWidth(1)
        layout = QVBoxLayout(self)
        for row in ((choose, (self.name, 1), self.view, self.size), ((self.about, 1),), split,
                    ((self.state, 1), self.closer, self.keep)):
            if row is split:
                layout.addWidget(split, 1)
                continue
            line = QHBoxLayout()
            for item in row:
                widget, stretch = item if isinstance(item, tuple) else (item, 0)
                line.addWidget(widget, stretch)
            layout.addLayout(line)
        self.show_all()

    def ready(self):
        return bool(self.made and self.made.sentences)

    def may_ask(self):
        """Whether Claude may read this text."""
        return self.ready() and not self.private

    def open(self, title, text, source="", keep=None, private=False, pages=()):
        """source: the file in the vault that the text is from, or its web address. keep: as for analysis.analyse. private: never sent."""
        self.made, self.source, self.said = analysis.analyse(title, text, keep, pages), source, ""
        self.text, self.private = text, private
        self.show_all()

    def answer(self, made, text):
        """What Claude wrote about this text."""
        if made is not self.made:
            return  # another text was chosen meanwhile
        try:
            self.made, self.said = analysis.reply(made, text)
        except ValueError as error:
            self.said = f"{error}. What is shown is still from the rules."
        self.show_all()

    def _configured(self):
        self.configured.emit(self.view.currentData(), self.size.currentData())
        self.show_all()

    def show_all(self):
        view, size = self.view.currentData(), self.size.currentData()
        self.about.setText(VIEWS[view][1])
        self.keep.setEnabled(self.ready())
        self.closer.setEnabled(self.closer.isEnabled() and self.may_ask())
        if not self.ready():
            self.name.setText("")
            self.stack.setCurrentWidget(self.empty)
            self.empty.setText("There are no sentences in this text." if self.made else
                               "Choose a text: a page, a note, or what you have copied.")
            self.core.clear()
            self.state.setText("")
            return
        self.name.setText(self.made.title)
        self.name.setToolTip(self.made.title)
        if view == "rhetoric":
            self.structure.show_units(self.made.units, set(self.made.core[:5]))
            self.stack.setCurrentWidget(self.scroll)
        else:
            nodes, edges = self._graph(view, size)
            self.net.show_graph(nodes, edges, view not in ("network", "vectors"))
            self.stack.setCurrentWidget(self.net if nodes else self.empty)
            self.empty.setText("The rules found no kinds of things in this text. Choose a longer one, such as a whole field, or another picture."
                               if view == "ontology" else "There are too few words here to compare. Choose a longer text, or another picture." if view == "vectors" else
                               "The rules found no clear facts in this text. Claude can read it more closely, or choose another picture.")
        self._show_core("")
        self._say()

    def known(self, name):
        """What this technique finds in the text; each is worked out once."""
        made = self.made
        if name not in made.known:
            QApplication.setOverrideCursor(Qt.WaitCursor)  # it can take some seconds
            try:
                if name == "vectors":
                    others = self.others()
                    made.learned = len(others)
                made.known[name] = (techniques.vectors(made, others) if name == "vectors" else techniques.ontology(made) if name == "ontology" else
                                    techniques.graph(made, self.known("ontology")))
            finally:
                QApplication.restoreOverrideCursor()
        return made.known[name]

    def _graph(self, view, size):
        if view in NEW:
            draw = {"vectors": techniques.likeness, "graph": techniques.reasoned, "ontology": techniques.taxonomy}[view]
            return draw(self.made, self.known(view), size)
        return (analysis.knowledge if view == "knowledge" else analysis.network)(self.made, size)

    def summary(self, view):
        """The sentences that a technique chooses, in the order of the text."""
        if view not in NEW:
            return sorted(self.made.core[:5])
        choose = {"vectors": techniques.central, "graph": techniques.telling, "ontology": techniques.defining}[view]
        return sorted(choose(self.made, self.known(view)))

    def _say(self):
        by = ("Read by Claude; the semantic network is counted on this computer." if self.made.by == "Claude" else
              "Found on this computer by counting and by signal words, so it is rough.")
        left = f" The structure shows the first {len(self.made.units)} parts; {self.made.left_out} are left out." if self.made.left_out else ""
        self.state.setText(f"{by} Check it against the text.{left} {self.said}".strip())

    def pick(self, key):
        """A word was clicked in the list."""
        if self.stack.currentWidget() is self.net:
            self.net.pick(key if key in self.net.boxes else "")
        self._show_core(key)

    def _show_core(self, key):
        """The list: what was picked and where it is said, then the core words and sentences."""
        made, size = self.made, self.size.currentData()
        lines = []
        if key:
            label = next((x[1] for x in [*self.net.nodes, *made.words] if x[0] == key), key)
            places = {number for a, _, b, number in made.triples if key in (self._key(a), self._key(b))}
            words = set(key.split())
            places |= {i for i, x in enumerate(made.sentences) if key in x.words or words <= {z for y in x.words for z in y.split()}}
            lines += [f"## “{self._plain(label)}”", "", *(f"- {self._plain(made.sentences[x].text)}" for x in sorted(places)[:12]), ""]
        view = self.view.currentData()
        if view in NEW:
            lines += self._reasons(view, key)
        found = self.summary(view)
        lines += [f"## {f'Summary: {VIEWS[view][0].lower()}' if view in NEW else 'Core sentences'}", ""]
        lines += [f"{n}. {self._plain(made.sentences[x].text)}" for n, x in enumerate(found, 1)] or ["It found no sentences to choose."]
        lines += ["", "## Core words", ""]
        links = [f"[{self._plain(label)}](word:{bytes(QUrl.toPercentEncoding(name)).decode()})" for name, label, _, _ in made.words[:size]]
        self.core.setMarkdown("\n".join([*lines, " · ".join(links)]))
        self.core.document().setDocumentMargin(12)
        theme.dress(self.core.document(), links=True)

    def _reasons(self, view, name):
        """What a technique says of the word that was picked; of the graph also what it guesses."""
        known, plain = self.known(view), self._plain
        if view == "vectors":
            labels = {x[0]: x[1] for x in self.made.words}
            near = known.near(name, 8, labels) if name else []
            return ["## Nearest in meaning", "", *(f"- {plain(labels[x])} ({like:.2f})" for x, like in near), ""] if near else []
        labels = known.labels
        if view == "ontology":
            kinds = " → ".join(plain(labels[x]) for x in known.above(name)) if name else ""
            below = ", ".join(plain(labels[x]) for x, (kind, _) in known.kinds.items() if kind == name)
            return [x for title, text in (("Is a kind of", kinds), ("Its kinds", below)) if text for x in (f"## {title}", "", text, "")]
        guesses = [x for x in known.guesses if not name or name in (x[0], x[2])][:6]
        return ["## Guesses, not said in the text", "", *(f"- {plain(labels[a])} *{plain(relation)}* {plain(labels[b])} ({trust:.2f}): as {plain(why)}"
                                                         for a, relation, b, trust, why in guesses), ""] if guesses else []

    def _more(self):
        """What the three techniques of krr found, for a note."""
        made, size, lines = self.made, self.size.currentData(), []
        for view in NEW:
            known, title = self.known(view), VIEWS[view][0]
            lines += ["", f"## {title}", "", *(f"- {made.sentences[x].text}" for x in self.summary(view)), ""]
            if view == "vectors":
                labels = {x[0]: x[1] for x in made.words}
                near = [(label, known.near(x, 3, labels)) for x, label, _, _ in made.words[:size]]
                lines += ["Nearest in meaning:", "", *(f"- {label}: {', '.join(labels[x] for x, _ in found)}" for label, found in near if found)]
            elif view == "graph" and known.guesses:
                lines += ["> [!note] Inference", "> Not said in the text; found by rules and ranked by vectors.",
                          *(f"> - {known.labels[a]} → *{relation}* → {known.labels[b]} ({trust:.2f}): as {why}"
                            for a, relation, b, trust, why in known.guesses[:size // 2])]
            elif view == "ontology":
                lines += [f"- {known.labels[x]} → *is a* → {known.labels[kind]}" for x, (kind, _) in known.kinds.items()]
        return lines + techniques.used(made, size, VIEWS[self.view.currentData()][0])

    @staticmethod
    def _key(phrase):
        return " ".join(analysis.fold(x) for x in phrase.split())

    @staticmethod
    def _plain(text):
        """Letters that would be signs of Markdown or HTML are shown as they are."""
        return "".join(f"\\{x}" if x in r"\`*_[]{}#|~!+-.()" else html.escape(x, quote=False) for x in text)

    def _keep(self):
        made = self.made
        self.kept.emit(f"KRR {made.title}", analysis.as_note(made, self.size.currentData(), self.today().isoformat(), self.source, self._more()))

    def dress(self):
        """Take the look that theme.apply() has set."""
        self.core.setFont(theme.text_font())
        theme.dress(self.core.document(), links=True)
        self.net.fit()
        if self.structure.units:
            self.structure.fit()


class Paper(QWidget):
    """The frame of the picture."""

    def paintEvent(self, _event):
        painter = QPainter(self)
        w, h = self.width() // U, self.height() // U
        box(painter, 0, 0, w, h, "k")
        box(painter, 1, 1, w - 2, h - 2, "surface")
        painter.end()
