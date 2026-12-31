"""Review: pixel cards, their order, and the forgetting curve."""
import itertools
import json
from datetime import UTC, datetime, timedelta

import argo_notes
import pytest
from fsrs import Card, Scheduler
from library import cards
from look import theme
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu

import review

NOW = datetime(2026, 12, 30, 12, tzinfo=UTC)
CARD = "## {}\nQ: What is {}?\nA: {} mmHg ⚠️ verify\nSource: [[raw/x.pdf#page=3|NG136, p.3]]\n\n"


def add(root, page, field, *names, memorize="true"):
    (root / f"wiki/{page}.md").write_text(f"---\ntitle: The {page}\ntags: [field/{field}]\nmemorize: {memorize}\n---\n")
    (root / f"cards/{page}.md").write_text("".join(CARD.format(x, x, x) for x in names))


@pytest.fixture
def lib(window, vault_root):
    add(vault_root, "bp", "medicine", "one", "two")
    add(vault_root, "ship", "navigation", "rule")
    window.next_card()
    window.tabs.setCurrentIndex(5)
    window.show()
    window.activateWindow()
    assert QTest.qWaitForWindowActive(window)
    return window


def test_recall_is_as_fsrs_has_it():
    for stability in (0.5, 3, 40):
        for days in (0, 1, 10, 300):
            card = Card(stability=stability, last_review=NOW)
            expected = Scheduler().get_card_retrievability(card, NOW + timedelta(days=days))
            assert review.recall(stability, days) == pytest.approx(expected)
        assert review.recall(stability, stability) == pytest.approx(0.9)


def test_the_most_forgotten_comes_first_and_new_ones_last(vault_root):
    add(vault_root, "bp", "medicine", "new", "firm", "weak")
    start = NOW - timedelta(days=400)
    review.sync(vault_root, start)
    for name, days in (("firm", (0, 1, 5, 30)), ("weak", (0, 1))):
        for day in days:
            review.rate(vault_root, f"bp/{name}", "good", start + timedelta(days=day))
    found = review.due(vault_root, NOW)
    assert [x["id"] for x in found] == ["bp/weak", "bp/firm", "bp/new"]
    assert found[0]["recall"] < found[1]["recall"] < 0.9 and found[2]["recall"] is None
    assert found[0]["field"] == "medicine" and found[0]["topic"] == "The bp"


def test_each_rating_is_logged_until_the_card_changes(vault_root):
    add(vault_root, "bp", "medicine", "one")
    review.sync(vault_root, NOW)
    review.rate(vault_root, "bp/one", "good", NOW)
    review.rate(vault_root, "bp/one", "hard", NOW + timedelta(days=1))
    log = json.loads((vault_root / "review/state.json").read_text())["bp/one"]["log"]
    assert [x["rating"] for x in log] == ["good", "hard"]
    past = review.history(vault_root, "bp/one")
    assert [at for at, _ in past] == [NOW, NOW + timedelta(days=1)] and all(x > 0 for _, x in past)
    (vault_root / "cards/bp.md").write_text(CARD.format("one", "one", "other"))
    review.sync(vault_root, NOW)
    assert review.history(vault_root, "bp/one") == []


def test_a_card_rated_before_there_was_a_log(vault_root):
    add(vault_root, "bp", "medicine", "one")
    review.sync(vault_root, NOW)
    review.rate(vault_root, "bp/one", "good", NOW)
    state = review.load(vault_root)
    del state["bp/one"]["log"]
    review.save(vault_root, state)
    assert [at for at, _ in review.history(vault_root, "bp/one")] == [NOW]


def test_better_ratings_bring_a_card_back_later(vault_root):
    add(vault_root, "bp", "medicine", "one")
    review.sync(vault_root, NOW)
    before = review.load(vault_root)
    due = [when for _, when in review.outcomes(vault_root, "bp/one", NOW).values()]
    assert due == sorted(due) and due[0] < due[-1] and review.load(vault_root) == before


def test_a_review_by_keys(lib, vault_root):
    assert lib.current_card["id"] == "bp/one" and "1 in other decks" in lib.left.text()
    assert "one mmHg" not in lib.card.accessibleName() and not lib.ratings["good"].isEnabled()
    QTest.keyClick(lib.deck, Qt.Key_3)  # before the answer is shown, nothing is rated
    assert "log" not in review.load(vault_root)["bp/one"]
    lib.show_button.setFocus()
    QTest.keyClick(lib.show_button, Qt.Key_Space)
    assert "one mmHg" in lib.card.accessibleName() and "NOT VERIFIED" in lib.card.accessibleName()
    assert lib.ratings["easy"].isEnabled() and "day" in lib.ratings["easy"].text()
    QTest.keyClick(QApplication.focusWidget(), Qt.Key_4)
    assert review.load(vault_root)["bp/one"]["log"][0]["rating"] == "easy"
    assert lib.current_card["id"] == "bp/two" and "NOT VERIFIED" not in lib.card.accessibleName()
    for key in (Qt.Key_Space, Qt.Key_2):  # on to the next one without the mouse
        QTest.keyClick(QApplication.focusWidget(), key)
    assert review.load(vault_root)["bp/two"]["log"][0]["rating"] == "hard" and lib.current_card is None


def test_a_card_comes_back_after_some_minutes(lib):
    for _ in range(2):
        lib.show_answer()
        lib.rate("again")
    assert lib.current_card is None and "next card" not in lib.left.text()
    lib.deck.setCurrentIndex(lib.deck.findData("navigation"))
    lib.show_answer()
    lib.rate("again")
    assert "Well done" in lib.card.message and 0 < lib.waiting.remainingTime() <= 61_000


def test_the_deck_is_remembered(lib):
    lib.deck.setCurrentIndex(lib.deck.findData("navigation"))
    assert lib.current_card["id"] == "ship/rule"
    other = argo_notes.Window()
    assert other.deck.currentData() == "navigation"
    other.close()
    lib.deck.setCurrentIndex(lib.deck.findData(""))
    assert "<b>3</b>" in lib.left.text() and "other" not in lib.left.text()


def test_without_cards_it_says_what_to_do(window):
    assert "Pages to learn" in window.card.message and not window.show_button.isEnabled()
    window.card.grab()


def test_pages_are_learned_only_when_ticked(window, vault_root):
    add(vault_root, "bp", "medicine", "one", memorize="false")
    window.next_card()
    assert window.current_card is None
    menu = QMenu(window)
    window.fill_pages(menu)
    page = next(x for x in menu.actions() if x.text() == "The bp")
    assert "memorize: false" in (vault_root / "wiki/bp.md").read_text() and not page.isChecked()
    page.trigger()
    assert "memorize: true" in (vault_root / "wiki/bp.md").read_text() and window.current_card["id"] == "bp/one"


def test_the_marks_and_links_of_an_answer():
    assert cards.plain("Below 140/90 ⚠️ verify") == ("Below 140/90", "not verified")
    assert cards.plain("**5 mg** ✅ verified 2026-12-01[^a]") == ("5 mg", "verified 2026-12-01")
    assert cards.plain("[[raw/a.pdf#page=2|NG, p.2]]") == ("NG, p.2", "")


@pytest.mark.parametrize("words", [5, 60, 400])
@pytest.mark.parametrize("size", [(500, 330), (1000, 450)])
def test_no_text_is_cut_off(qapp, words, size):
    card = cards.PixelCard(theme.symbol)
    card.resize(*size)
    card.show_card({"question": "Why " * words, "answer": "혈압 140/90 " * words, "source": "s", "topic": "t",
                    "field": "medicine", "stability": 5, "stage": "Growing"})
    card.show_answer()
    card.turn.stop()
    card.resize(size[0], max(size[1], card.minimumHeight()))
    _, top, width = card._inside()
    assert top + sum(x[-1] for x in card._lines(width)) <= card.height() - 21 * cards.U
    card.grab()


def test_the_curve(lib, vault_root):
    curve = lib.curve
    lib.show_answer()
    curve.show_curve([(NOW - timedelta(days=9), 3.0), (NOW - timedelta(days=6), 9.0)],
                     (30.0, NOW + timedelta(days=30)), NOW)
    found, start, _ = curve.points(200)
    values = [x for _, x in found]
    assert start == NOW - timedelta(days=9) and values[0] == 1 and all(0 < x <= 1 for x in values)
    assert sum(b > a for a, b in itertools.pairwise(values)) == 2  # up at the review and at now
    curve.grab()
    before = curve.next
    lib.show_curve("easy")
    assert curve.next != before and "Easy" in lib.curve_text.text()


def test_time_in_words():
    assert [cards.span(timedelta(**x)) for x in ({"seconds": 5}, {"minutes": 10}, {"hours": 5}, {"days": 1},
            {"days": 37}, {"days": 100}, {"days": 800})] == ["1 min", "10 min", "5 h", "1 day", "37 days", "3 months",
                                                            "2.2 years"]
