"""Lessons and their folders: shown in KRR and reviewed on this computer, never sent."""
from library import digest, lessons
from library.tree import in_order

import review
from tabs import common
from tabs.common import Work, count_of


class Lessons:
    def lessons_in(self, row):
        """The ids of the lessons in a folder, "playlist:<name>" or "section:lessons", or of one, "lesson:<id>"."""
        kind, _, value = row.partition(":")
        if kind == "lesson":
            return [value]
        rows = in_order([(0, "Lessons", "section", "lessons"), *lessons.arranged(lessons.lessons(lessons.folder()), self.places())])
        start = next((i for i, x in enumerate(rows) if x[2:] == (kind, value)), len(rows))
        end = next((i for i in range(start + 1, len(rows)) if rows[i][0] <= rows[start][0]), len(rows))
        return list(dict.fromkeys(x[3] for x in rows[start:end] if x[2] == "lesson"))

    def fill_lessons(self, menu, add):
        """Each folder with "All" and its lessons. add(menu, label, ids) makes the entry."""
        rows = in_order(lessons.arranged(lessons.lessons(lessons.folder()), self.places()))
        above = {0: menu}
        for depth, label, kind, value in rows:
            part = above[depth - 1]
            if kind == "playlist":
                above[depth] = part.addMenu(label.replace("&", "&&"))
                ids = self.lessons_in(f"playlist:{value}")
                add(above[depth], f"The whole folder ({count_of(len(ids), 'lesson')})", ids)
                above[depth].addSeparator()
            else:
                add(part, label.replace("&", "&&"), [value])
        menu.setEnabled(bool(rows))

    def lesson_menu(self, menu, row):
        """What can be done with a lesson or a folder of lessons."""
        ids, one = self.lessons_in(row), row.startswith("lesson:")
        reviewed = review.lessons(common.ROOT)
        new = [x for x in ids if x not in reviewed]
        size = "" if one else f" ({count_of(len(ids), 'lesson')})"
        menu.addAction("Open in KRR" if one else f"Open this folder in KRR{size}", lambda: self.krr_lessons(ids)).setEnabled(bool(ids))
        label = "Review this lesson" if one else f"Review this folder{size}"
        if new and len(new) < len(ids):
            label = f"Review {count_of(len(new), 'more lesson')} of this folder"
        menu.addAction(label, lambda: self.review_lessons(new)).setEnabled(bool(new))
        menu.addAction("Take out of Review", lambda: self.leave_lessons(ids)).setEnabled(len(new) < len(ids))
        menu.addSeparator()

    def listen(self, ids, most, say, then):
        """Find what these lessons are about, then call then(their digests). say(text) tells how it goes."""
        if self.listening:
            say("Lessons are still being read. Try again in a moment.")
            return
        every = lessons.lessons(lessons.folder())
        known = {x.id: x for x in every}
        chosen = [known[x] for x in ids if x in known]
        say(f"Reading {count_of(len(chosen), 'lesson')} on this computer, and comparing with the others… The first time takes some seconds.")

        def done(found):
            self.listening = None
            if isinstance(found, Exception):
                say(f"The lessons cannot be read: {found}.")
            elif not any(x.points for x in found or ()):
                say("Nothing can be found in the words of these lessons.")
            else:
                then([x for x in found if x.points])
        self.listening = Work(self, lambda go_on: digest.digests(chosen, every, most, go_on))
        self.listening.done.connect(done)
        self.listening.start()

    def krr_lessons(self, ids):
        """The core of one lesson, or of a folder as one text."""
        self.tell("")
        self.tabs.setCurrentWidget(self.krr)

        def then(found):
            text, keep = digest.as_text(found)
            first = found[0].lesson
            title = first.title if len(ids) == 1 else f"{first.playlist or 'Lessons'}: {count_of(len(found), 'lesson')}"
            self.krr.open(title, text, first.url if len(ids) == 1 and first.url.startswith("https://") else "", keep, private=True)
            self.krr.closer.setEnabled(False)
            self.krr.state.setText("From the sentences that say most in each lesson, found by counting. The transcript is automatic, so check it. "
                                       "It is never sent to Claude.")
        self.listen(ids, 150 if len(ids) == 1 else max(6, min(40, 250 // len(ids))), self.krr.state.setText, then)

    def review_lessons(self, ids):
        """A card for each of these lessons, which asks for its main points."""
        def then(found):
            review.choose_lessons(common.ROOT, {x.lesson.id: digest.card(x) for x in found})
            self.lessons_changed(f"{count_of(len(found), 'lesson')} added to Review. They come back when you are about to forget them.")
        self.listen(ids, 3, self.say_of_review, then)

    def say_of_review(self, text):
        """In the Review tab if that is open, else as tell() does."""
        if self.tabs.currentWidget() is self.review_page:
            self.left.setText(text)
        else:
            self.tell(text)

    def leave_lessons(self, ids):
        review.choose_lessons(common.ROOT, {}, ids)
        self.lessons_changed("Taken out of Review. How well you knew them is kept, for when you add them again.")

    def lessons_changed(self, text):
        review.sync(common.ROOT, review.clock())
        self.deck.setCurrentIndex(self.deck.findData("lessons"))
        self.next_card()
        self.show_counts()
        if self.tabs.currentWidget() is not self.review_page:  # there the cards say it
            self.tell(text)
