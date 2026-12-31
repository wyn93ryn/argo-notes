import json

from conftest import CITE, page, run

CARD = "## c1\nQ: How long is a widget?\nA: {answer}\nSource: [[text/widgets#Size]]\n"


def setup(vault, memorize="true", answer="3 cm"):
    body = f"Long.[^a]\n\nSee [[b]].[^a]\n\n{CITE}"
    (vault / "wiki/a.md").write_text(page(body, memorize=memorize))
    (vault / "cards/a.md").write_text(CARD.format(answer=answer))


def review(vault, *args, today="2026-12-23"):
    result = run("review.py", *args, "--root", vault, "--today", today)
    assert result.returncode == 0, result.stderr
    return result.stdout


def due(vault, today="2026-12-23"):
    review(vault, "sync", today=today)
    return [card["id"] for card in json.loads(review(vault, "due", "--json", today=today))]


def test_only_marked_pages(vault):
    setup(vault, memorize="false")
    assert due(vault) == []


def test_rating_schedules_later(vault):
    setup(vault)
    assert due(vault) == ["a/c1"]
    review(vault, "rate", "a/c1", "easy")
    assert due(vault) == []
    assert due(vault, "2027-12-23") == ["a/c1"]


def test_edited_card_resets(vault):
    setup(vault)
    due(vault)
    review(vault, "rate", "a/c1", "easy")
    setup(vault, answer="4 cm")
    assert due(vault) == ["a/c1"]
