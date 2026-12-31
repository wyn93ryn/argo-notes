"""FSRS spaced repetition for cards of pages marked memorize: true.

Usage: uv run scripts/review.py sync|due [--json]|rate ID again|hard|good|easy
Cards live in cards/<page>.md as: "## id", "Q: ...", "A: ...", "Source: ..."
A lesson that the user chose to review in Argo has one card, in review/lessons.json.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, date, datetime, time
from pathlib import Path

import vault
from fsrs import Card, Rating, Scheduler, State

TARGET = 0.9  # a card comes back when the chance to recall it has fallen to this


def lessons_file(root):
    return Path(root) / "review/lessons.json"


def lessons(root, everything=False):
    """Lesson id -> its card. everything: also those that are not reviewed at present."""
    path = lessons_file(root)
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    return {id: card for id, card in kept.items() if everything or not card.get("off")}


def choose_lessons(root, made, dropped=()):
    """Review these lessons, {id: card}, and no longer those dropped. What is known of one stays for when it comes back."""
    kept = lessons(root, everything=True)
    for id, card in made.items():
        kept[id] = {x: y for x, y in kept.get(id, card).items() if x != "off"}
    for id in dropped:
        if id in kept:
            kept[id]["off"] = True
    replace(lessons_file(root), json.dumps(kept, indent=1, ensure_ascii=False) + "\n")


def replace(path, text):
    """Write the whole file or nothing."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(f".{path.name}.part")
    part.write_text(text, encoding="utf-8", newline="\n")
    part.replace(path)


def cards(root):
    found = {f"lesson:{id}": {x: card[x] for x in ("Q", "A", "Source")} for id, card in lessons(root).items()}
    for path in sorted((Path(root) / "cards").glob("*.md")):
        page = Path(root) / "wiki" / path.name
        if not page.is_file() or vault.frontmatter(vault.read(page))[0].get("memorize") != "true":
            continue
        for block in re.split(r"^## ", vault.read(path), flags=re.MULTILINE)[1:]:
            name = block.split("\n", 1)[0].strip()
            fields = dict(re.findall(r"^(Q|A|Source):\s*(.+)$", block, re.MULTILINE))
            if len(fields) == 3:  # a card without a citation is ignored
                found[f"{path.stem}/{name}"] = fields
    return found


def state_file(root):
    return Path(root) / "review/state.json"


def load(root):
    path = state_file(root)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def save(root, state):
    replace(state_file(root), json.dumps(state, indent=1, sort_keys=True) + "\n")


def mark(fields):
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def relinked(root, before):
    """Links in cards were changed, and nothing else: they stay as well known as they were. before: cards() until then."""
    state, now = load(root), cards(root)
    for key, fields in before.items():
        if key in now and state.get(key, {}).get("hash") == mark(fields):
            state[key]["hash"] = mark(now[key])
    save(root, state)


def sync(root, now):
    """Schedule new and edited cards. Old state is kept for unmarked pages."""
    state = load(root)
    for key, fields in cards(root).items():
        digest = mark(fields)
        if state.get(key, {}).get("hash") != digest:
            state[key] = {"hash": digest, "card": Card(due=now).to_dict()}
    save(root, state)


def due(root, now):
    """The cards to review, the one most likely forgotten first and new ones last."""
    state, found, chosen = load(root), [], lessons(root)
    for key, fields in cards(root).items():
        if key not in state or (card := Card.from_dict(state[key]["card"])).due > now:
            continue
        lesson = chosen.get(key.partition(":")[2]) if key.startswith("lesson:") else None
        page = {} if lesson else vault.frontmatter(vault.read(Path(root) / "wiki" / f"{key.partition('/')[0]}.md"))[0]
        known = card.last_review is not None
        found.append({
            "id": key, "question": fields["Q"], "answer": fields["A"], "source": fields["Source"],
            "topic": lesson["topic"] if lesson else page.get("title", key.partition("/")[0]),
            "field": "lessons" if lesson else next((x for x in vault.FIELDS if f"field/{x}" in page.get("tags", "")), ""),
            "stability": card.stability, "stage": stage(card),
            "recall": recall(card.stability, (now - card.last_review).total_seconds() / 86400) if known else None})
    return sorted(found, key=lambda x: (x["recall"] is None, x["recall"] or 0))


def stage(card):
    if card.last_review is None:
        return "New"
    if card.state != State.Review:
        return "Learning"
    return "Known for long" if card.stability >= 21 else "Growing"


def recall(stability, days):
    """FSRS's estimate of the chance to recall a card this many days after a review."""
    decay = -Scheduler().parameters[20]
    return (1 + (TARGET ** (1 / decay) - 1) * max(days, 0) / stability) ** decay


def outcomes(root, key, now):
    """For each rating the stability and the due time it would give. The real one varies by some days."""
    card, scheduler = load(root)[key]["card"], Scheduler(desired_retention=TARGET, enable_fuzzing=False)
    rated = {x.name.lower(): scheduler.review_card(Card.from_dict(card), x, now)[0] for x in Rating}
    return {name: (x.stability, x.due) for name, x in rated.items()}


def history(root, key):
    """(time, stability after it) for each review since the card was made or changed."""
    entry = load(root)[key]
    if "log" not in entry:  # rated before there was a log
        card = Card.from_dict(entry["card"])
        return [(card.last_review, card.stability)] if card.last_review else []
    return [(datetime.fromisoformat(x["at"]), x["stability"]) for x in entry["log"]]


def next_due(root):
    """When the next card is due, or None without cards."""
    state = load(root)
    return min((Card.from_dict(state[x]["card"]).due for x in cards(root) if x in state), default=None)


def rate(root, key, rating, now):
    state = load(root)
    if key not in state:
        raise KeyError(f"unknown card {key}; run sync first")
    past = state[key].get("log") or [{"at": at.isoformat(), "stability": x} for at, x in history(root, key)]
    card, _ = Scheduler(desired_retention=TARGET).review_card(Card.from_dict(state[key]["card"]), Rating[rating.title()], now)
    state[key]["card"] = card.to_dict()
    state[key]["log"] = [*past, {"at": now.isoformat(), "rating": rating, "stability": card.stability}]
    save(root, state)
    return card.due


def clock(today=None):
    return datetime.combine(today, time(12), UTC) if today else datetime.now(UTC)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["sync", "due", "rate"])
    parser.add_argument("card", nargs="?")
    parser.add_argument("rating", nargs="?", choices=["again", "hard", "good", "easy"])
    parser.add_argument("--root", default=vault.ROOT)
    parser.add_argument("--today", type=date.fromisoformat)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    now = clock(args.today)
    if args.action == "sync":
        sync(args.root, now)
    elif args.action == "due":
        items = due(args.root, now)
        print(json.dumps(items) if args.json else "\n".join(f"{c['id']}: {c['question']}" for c in items))
    else:
        if not (args.card and args.rating):
            sys.exit("usage: review.py rate ID again|hard|good|easy")
        print(rate(args.root, args.card, args.rating, now).date())


if __name__ == "__main__":
    main()
