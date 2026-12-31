"""The Review tab: cards that come back before they are forgotten."""
import re

import vault
from library.cards import Curve, PixelCard, span
from look import theme
from look.pixels import PixelButton, PixelChoice
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QLabel, QMenu, QScrollArea

import review
from tabs import common
from tabs.common import button, column


class ReviewTab:
    def review_tab(self):
        self.deck = PixelChoice()
        for name, label in [("medicine", "Medicine"), *((x, y) for x, y in vault.FIELDS.items() if x != "medicine"),
                            ("lessons", "Lessons"), ("", "All cards")]:
            self.deck.addItem(theme.symbol(name or "star"), label, name)
        self.deck.setCurrentIndex(max(self.deck.findData(self.settings.value("deck", "medicine", str)), 0))
        self.deck.currentIndexChanged.connect(
            lambda: (self.settings.setValue("deck", self.deck.currentData()), self.next_card()))
        self.left = QLabel()
        choose = PixelButton("Pages to learn")
        pages = QMenu(choose)
        pages.aboutToShow.connect(lambda: self.fill_pages(pages))
        choose.setMenu(pages)
        draft = button("Draft cards with Claude", lambda: self.run_claude(
            "Read CLAUDE.md. For each wiki page with `memorize: true`, create or update cards/<page>.md "
            "in the format '## id', 'Q: ...', 'A: ...', 'Source: [[...]]', using only cited claims. "
            "Each card asks for one fact, in a question with a single short answer; split lists and tables. "
            "Say in the question which guideline, population or setting it is about. "
            "If the claim ends with '⚠️ verify' or '✅ verified ...', the answer ends with the same mark. "
            "Keep existing cards whose claims did not change. Change nothing else.", write=True))
        self.claude_buttons.append(draft)
        self.card = PixelCard(theme.symbol)
        scroll = QScrollArea(widgetResizable=True, frameShape=QScrollArea.NoFrame)
        scroll.setWidget(self.card)
        self.card.setAutoFillBackground(False)
        scroll.viewport().setAutoFillBackground(False)
        self.show_button = button("Show answer\n(Space)", self.show_answer, "a")
        self.source_button = button("Open the source", self.open_card_source)
        self.ratings = {}
        for number, (name, color, tip) in enumerate((
                ("again", "r", "I did not know it."), ("hard", "y", "I knew it, but with much effort."),
                ("good", "g", "I knew it."), ("easy", "b", "I knew it at once.")), 1):
            widget = self.ratings[name] = button(f"{name.title()}\n", lambda n=name: self.rate(n), color)
            widget.setToolTip(f"{tip} (key {number})")
            widget.installEventFilter(self)  # the curve follows the mouse
        self.curve = Curve()
        self.curve_text = QLabel(wordWrap=True)
        self.curve_text.setToolTip("An estimate by the FSRS model of forgetting, not a measurement of your memory.")
        box = column([self.deck, self.left, choose, draft], scroll, [self.show_button, *self.ratings.values()],
                     self.curve, [self.curve_text, self.source_button])
        box.layout().setStretch(1, 1)
        box.layout().itemAt(0).layout().setStretch(1, 1)
        box.layout().itemAt(4).layout().setStretch(0, 1)
        self.space = QShortcut(QKeySequence(Qt.Key_Space), box, context=Qt.WidgetWithChildrenShortcut)
        self.space.activated.connect(self.show_answer)
        self.rating_keys = []
        for number, name in enumerate(self.ratings, 1):
            shortcut = QShortcut(QKeySequence(str(number)), box, context=Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(lambda name=name: self.rate(name))
            self.rating_keys.append(shortcut)
        self.waiting = QTimer(self, singleShot=True)  # for a card that comes back in some minutes
        self.waiting.timeout.connect(self.next_card)
        return box

    def fill_pages(self, menu):
        """The wiki pages by field; those ticked are learned. Then the lessons."""
        self.start_menu(menu, None)
        pages = [(path, vault.frontmatter(vault.read(path))[0]) for path in vault.pages(common.ROOT)]
        for field, label in vault.FIELDS.items():
            menu.addSection(theme.symbol(field), label)
            for path, fields in pages:
                if f"field/{field}" in fields.get("tags", "") and "memorize" in fields:
                    action = menu.addAction(fields.get("title", path.stem).replace("&", "&&"))
                    action.setCheckable(True)
                    action.setChecked(fields["memorize"] == "true")
                    action.toggled.connect(lambda on, path=path: self.memorize_page(path, on))
        menu.addSeparator()
        reviewed = review.lessons(common.ROOT)

        def add(part, label, ids):
            action = part.addAction(label)
            action.setCheckable(True)
            action.setChecked(all(x in reviewed for x in ids))
            action.toggled.connect(lambda on: self.review_lessons([x for x in ids if x not in reviewed]) if on else self.leave_lessons(ids))
        self.fill_lessons(menu.addMenu(theme.symbol("lessons"), "Lessons"), add)

    def next_card(self):
        now = review.clock()
        self.waiting.stop()
        review.sync(common.ROOT, now)
        every, deck = review.due(common.ROOT, now), self.deck.currentData()
        due = [x for x in every if deck in ("", x["field"])]
        self.current_card = due[0] if due else None
        others = len(every) - len(due)
        self.left.setText(f"<b>{len(due)}</b> to review" + (f" · {others} in other decks" if others else ""))
        self.card.show_card(self.current_card, "" if due else self.no_cards(now))
        self.show_button.setEnabled(bool(due))
        if any(x.hasFocus() for x in self.ratings.values()):
            self.show_button.setFocus()
        for widget in (*self.ratings.values(), self.source_button):
            widget.setEnabled(False)
        for name, widget in self.ratings.items():
            widget.setText(f"{name.title()}\n")
        for shortcut in self.rating_keys:
            shortcut.setEnabled(False)
        self.space.setEnabled(bool(due))
        self.outcomes = review.outcomes(common.ROOT, self.current_card["id"], now) if due else {}
        self.show_curve("good")

    def no_cards(self, now):
        """What the card says when there is none to review. Looks again when the next one is due soon."""
        if not review.cards(common.ROOT):
            return "No cards yet. Choose “Pages to learn”, then “Draft cards with Claude”."
        wait = review.next_due(common.ROOT) - now
        if wait.total_seconds() <= 0:
            return "Nothing to review in this deck. Other decks have cards."
        if wait.total_seconds() < 3600:
            self.waiting.start(int(wait.total_seconds() * 1000) + 500)
        return f"Well done! The next card comes in {span(wait)}."

    def show_curve(self, rating):
        """The forgetting curve of this card, and how it would go on after this rating."""
        self.curve.setVisible(bool(self.current_card))
        self.curve_text.setVisible(bool(self.current_card))
        self.source_button.setVisible(bool(self.current_card))
        if not self.current_card:
            return
        now, (stability, due) = review.clock(), self.outcomes[rating]
        self.curve.show_curve(review.history(common.ROOT, self.current_card["id"]), (stability, due), now)
        known = self.current_card["recall"]
        self.curve_text.setText(
            ("A new card. " if known is None else f"Chance that you still know it: about <b>{known:.0%}</b>. ")
            + f"After <b>{rating.title()}</b> it comes back in about <b>{span(due - now)}</b>.")

    def eventFilter(self, watched, event):
        if event.type() in (QEvent.Enter, QEvent.FocusIn) and self.outcomes:
            for name, widget in self.ratings.items():
                if widget is watched and widget.isEnabled():
                    self.show_curve(name)
        return super().eventFilter(watched, event)

    def show_answer(self):
        now = review.clock()
        self.card.show_answer()
        for name, widget in self.ratings.items():
            widget.setText(f"{name.title()}\n{span(self.outcomes[name][1] - now)}")
            widget.setEnabled(True)
        for shortcut in self.rating_keys:
            shortcut.setEnabled(True)
        self.source_button.setEnabled(True)
        self.ratings["good"].setFocus()  # before the button that has it is off: the keys need it in this tab
        self.show_button.setEnabled(False)
        self.space.setEnabled(False)

    def open_card_source(self):
        if found := re.search(r"\[\[([^\]|#]+)#?([^\]|]*)", self.current_card["source"]):
            if found[1].startswith("lesson:"):
                self.tabs.setCurrentWidget(self.library)
                self.open_lesson(found[1].removeprefix("lesson:"))
                return
            self.open_source(found[1], found[2])
            if not found[1].startswith("raw/"):  # a text is shown in the Library
                self.tabs.setCurrentWidget(self.library)

    def rate(self, rating):
        review.rate(common.ROOT, self.current_card["id"], rating, review.clock())
        self.next_card()
        self.show_counts()
