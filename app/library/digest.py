"""What each lesson is about. Speech is full of words that say little, so a word counts when this lesson has it more than the others.

Transcripts are only read, on this computer.
"""
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

import vault
from krr import analysis

SPOKEN = re.compile(r"\*\*(\d+:\d\d:\d\d)\*\* (.*)")
OPENING = re.compile(r"^(?:(?:자|어|아|음|네|예|그|이제|뭐|저|and|so|um|uh|well|okay)[,.\s]+)+", re.IGNORECASE)
WORDS = 40  # of each lesson that may count in KRR
MOST = 150  # sentences of each
_counted = {}  # path -> (time and size of the file, its words)
_found = {}  # path -> (that of all files compared, its Digest)


@dataclass(frozen=True)
class Digest:
    lesson: object
    words: list  # (key, as written), best first
    points: list  # (time, sentence), best first


@lru_cache(200_000)
def _key(word):
    """The key of a word, or nothing if it does not count."""
    key = analysis.fold(word)
    return key if word.casefold() not in analysis.STOP and analysis._counts(key) else ""


def _keys(text):
    return [key for word in analysis.WORD.findall(text) if (key := _key(word))]


def spoken(text):
    """(time, what was said) for each paragraph of a transcript."""
    return [(m[1], re.sub(r"\\?>>\s*|\[[^\]]{1,12}\]\s*", "", m[2])) for line in vault.frontmatter(text)[1].splitlines() if (m := SPOKEN.match(line))]


def _count(lesson):
    state = lesson.path.stat()
    state = state.st_mtime_ns, state.st_size
    if _counted.get(lesson.path, (None,))[0] != state:
        _counted[lesson.path] = state, Counter(key for _, said in spoken(vault.read(lesson.path)) for key in _keys(said))
    return _counted[lesson.path][1]


def digests(chosen, every, most=40, go_on=lambda: True):
    """A Digest for each of the chosen lessons, compared with every lesson. most: sentences of each, up to MOST. None if go_on() says no."""
    counts = {}
    for lesson in every:
        if not go_on():
            return None
        try:
            counts[lesson.path] = _count(lesson)
        except OSError:
            continue
    everywhere, holders = Counter(), Counter()
    for count in counts.values():
        everywhere.update(count)
        holders.update(count.keys())
    whole, found = sum(everywhere.values()), []
    state = hash(tuple(sorted((str(path), *_counted[path][0]) for path in counts)))
    for lesson in chosen:
        if not go_on():
            return None
        if count := counts.get(lesson.path):
            if _found.get(lesson.path, (None,))[0] != state:
                _found[lesson.path] = state, _digest(lesson, count, everywhere, holders, whole, len(counts))
            one = _found[lesson.path][1]
            found.append(Digest(lesson, one.words, one.points[:most]))
    return found


def _digest(lesson, count, everywhere, holders, whole, number):
    size, title = sum(count.values()), set(_keys(lesson.title))
    least = 4 if size > 3000 else 2 if size > 200 else 1

    def worth(key, times):
        more = times / size / (everywhere[key] / whole)
        if number < 3:  # too few to compare with
            return times
        # What most lessons say must stand out in this one
        return times * math.log(more) * math.log(1 + number / holders[key]) if more > (2.5 if holders[key] > number / 2 else 1.3) else 0
    worths = {key: worth(key, times) * (1.4 if key in title else 1) for key, times in count.items() if times >= least}
    best = sorted((x for x in worths if worths[x] > 0), key=lambda x: (-worths[x], x))[:WORDS]
    weight, written, sentences = {x: worths[x] ** 0.5 for x in best}, {x: Counter() for x in best}, []
    for time, said in spoken(vault.read(lesson.path)):
        for word in analysis.WORD.findall(said):
            if (key := _key(word)) in written:
                written[key][analysis.PARTICLE.sub("", word)] += 1
        for text in analysis.split(said):
            text = OPENING.sub("", text)
            if len(text) < 300 and not vault.PATIENT.search(text):
                score = sum(weight.get(x, 0) for x in set(_keys(text))) / max(len(text), 60) ** 0.8
                sentences.append((score, time, text))
    points, seen = [], set()
    for score, time, text in sorted(sentences, key=lambda x: -x[0]):
        if score > 0 and text not in seen and len(points) < MOST:
            seen.add(text)
            points.append((time, text))
    return Digest(lesson, [(x, written[x].most_common(1)[0][0] if written[x] else x) for x in best], points)


def as_text(found):
    """The best sentences of these lessons in the order they were said, a heading for each lesson; and the words that count."""
    def seconds(time):
        hours, minutes, rest = map(int, time.split(":"))
        return hours * 3600 + minutes * 60 + rest
    parts = []
    for one in found:
        said = "\n\n".join(text for _, text in sorted(one.points, key=lambda x: seconds(x[0])))
        parts.append(f"## {one.lesson.title}\n\n{said}\n")
    return "\n".join(parts), {key for one in found for key, _ in one.words}


def card(one):
    """A card that asks for the main points of a lesson."""
    said = " ".join(f"“{text}” ({time})" for time, text in one.points[:2])
    title = " ".join(one.lesson.title.split())
    label = title.replace("[", "(").replace("]", ")").replace("|", " ")
    return {"Q": f"What do you still know of “{title}”? Say its main points, then look.",
            "A": f"{', '.join(label for _, label in one.words[:10])}. {said} ⚠️ verify",
            "Source": f"[[lesson:{one.lesson.id}|{label}]]", "topic": one.lesson.playlist or "Lessons"}
