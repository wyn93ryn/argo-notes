"""Three more ways to represent what a text says, and to reason with it, on this computer.

Vectors: words that keep the same company are near each other (distributional semantics: PPMI and a singular value decomposition).
Graph: the facts of the text as vectors (TransE). Rules propose facts that nobody stated, and the vectors rank them.
Ontology: what is a kind of what, from "is a", "such as" and names like "blood pressure" in "high blood pressure".
Each also chooses sentences for a summary. All of it is counted from few words, so it is rough.
"""
import re
from collections import Counter, defaultdict
from dataclasses import dataclass, field

import numpy as np

from krr.analysis import BE, ONTO, POINTERS, STOP, VERBS, WORD, fold, key

SENTENCES = 5  # of a summary
MOST_WORDS = 1500  # that get a vector
IS = {*BE, "이다"}
ARTICLE = r"(?:an?|one of the|one kind of|the)\s+"
KIND = re.compile(rf"^(?:(?:an?|the)\s+)?(?P<a>[^,;:()]{{2,60}}?)\s+(?:is|are|was|were)\s+(?:also\s+)?(?:{ARTICLE}|(?=\w+s\b))"
                  r"(?:(?:kind|type|form|sort|class)s?\s+of\s+)?(?P<b>[^,;:()]{2,60})", re.IGNORECASE)
SUCH_AS = re.compile(r"(?P<b>[\w'’-]+(?:\s[\w'’-]+)?),?\s+(?:such as|including)\s+(?P<a>[^.;:()]{2,120})", re.IGNORECASE)
AND_OTHER = re.compile(r"(?P<a>[^.;:()]{2,120}?),?\s+(?:and|or)\s+other\s+(?P<b>[\w'’-]+(?:\s[\w'’-]+)?)", re.IGNORECASE)
KOREAN_KIND = re.compile(r"^(?P<a>[^,]{2,40}?)(?:은|는|이란)\s+(?P<b>.{2,50}?)(?:이다|입니다|이며|의 일종)")
END = re.compile(r"\s(?:that|which|who|whose|where|when|of|for|in|on|to|with|from|by|at|and|or|as|used|is|are|if|because|but|than|not)\b.*", re.IGNORECASE)


VAGUE = {"different", "same", "other", "new", "single", "main", "similar", "certain", "possible", "year", "wrong", "right", "good", "bad"}  # they make no kind of their own


# Vector embeddings
@dataclass
class Vectors:
    at: dict  # the key of a word -> its row
    rows: np.ndarray  # each of length 1

    def near(self, name, count=6, among=None):
        """[(key, likeness from -1 to 1)], the nearest first."""
        if name not in self.at:
            return []
        likeness = self.rows @ self.rows[self.at[name]]
        found = [(x, float(likeness[i])) for x, i in self.at.items() if x != name and (among is None or x in among)]
        return sorted(found, key=lambda x: (-x[1], x[0]))[:count]


def vectors(made, others=()):
    """A vector for each word of the text. others: the words of more sentences, from which to learn how words are used."""
    mine = [x.words for x in made.sentences]
    lines, counts = [*mine, *others], Counter()
    for line in lines:
        counts.update(line)
    own = {x for line in mine for x in line}
    names = sorted(counts, key=lambda x: (x not in own, -counts[x], x))[:MOST_WORDS]
    at, size = {x: i for i, x in enumerate(names)}, len(names)
    if size < 3:
        return Vectors({}, np.zeros((0, 1)))
    beside = np.zeros((size, size))
    for line in lines:
        places = [at.get(x) for x in line]
        for i, one in enumerate(places):
            for far, other in enumerate(places[i + 1:i + 6]):
                if one is not None and other is not None and one != other:
                    beside[one, other] += 1 / (1 + far)
                    beside[other, one] += 1 / (1 + far)
    total = beside.sum()
    if not total:
        return Vectors({}, np.zeros((0, 1)))
    usual = beside.sum(axis=0) ** 0.75  # rare neighbours would seem to say too much
    expected = np.outer(beside.sum(axis=1) / total, usual / usual.sum())
    with np.errstate(divide="ignore", invalid="ignore"):
        worth = np.nan_to_num(np.maximum(np.log(beside / total / expected), 0), posinf=0)
    # The strongest directions only, by repeated multiplication: all of them would take seconds
    some, _ = np.linalg.qr(worth @ np.random.default_rng(7).normal(size=(size, min(60, size))))
    for _ in range(6):
        some, _ = np.linalg.qr(worth @ some)
    values, columns = np.linalg.eigh(some.T @ worth @ some)
    best = np.argsort(-np.abs(values))[:50]
    rows = some @ columns[:, best] * np.sqrt(np.abs(values[best]))
    length = np.linalg.norm(rows, axis=1, keepdims=True)
    return Vectors(at, rows / np.where(length > 1e-9, length, 1))


def likeness(made, space, size):
    """The core words, each tied to those nearest in meaning: as for analysis.network."""
    nodes = [x for x in made.words if x[0] in space.at][:size]
    keys, ties = {x[0] for x in nodes}, {}
    for name in keys:
        for number, (other, like) in enumerate(space.near(name, 3, keys)):
            if like > 0.25 or not number and like > 0.05:
                ties[tuple(sorted((name, other)))] = like
    return ([(k, label, score) for k, label, score, _ in nodes],
            [(a, b, "", 1 + 4 * x) for (a, b), x in sorted(ties.items(), key=lambda x: (-x[1], x[0]))])


def central(made, space):
    """Numbers of the sentences nearest to what the text as a whole means, without those that say the same again."""
    counts, worth = Counter(y for x in made.sentences for y in set(x.words)), {x[0]: x[2] for x in made.words}
    points = np.zeros((len(made.sentences), space.rows.shape[1]))
    for number, sentence in enumerate(made.sentences):
        for word in set(sentence.words):
            if word in space.at:
                points[number] += space.rows[space.at[word]] * (worth.get(word, 0) ** 0.5) / (1 + counts[word] / 50)
    length = np.linalg.norm(points, axis=1, keepdims=True)
    points = points / np.where(length > 1e-9, length, 1)
    middle = points.sum(axis=0)
    middle = middle / max(np.linalg.norm(middle), 1e-9)
    left = [i for i, x in enumerate(made.sentences) if length[i, 0] > 0 and 6 <= len(WORD.findall(x.text)) <= 60 or len(made.sentences) <= SENTENCES]
    if left:  # a sentence nobody would choose otherwise is seldom what the text is about
        good = {x: 1 - place / len(made.sentences) for place, x in enumerate(made.core)}
        value = points @ middle + 0.35 * np.array([good.get(i, 0) for i in range(len(points))])
    chosen = []
    while left and len(chosen) < SENTENCES:
        best = max(left, key=lambda i: (value[i] - 0.6 * max((float(points[i] @ points[x]) for x in chosen), default=0), -i))
        chosen.append(best)
        left = [i for i in left if i != best and points[i] @ points[best] < 0.95]
    return chosen


# Ontology
@dataclass
class Ontology:
    labels: dict = field(default_factory=dict)  # key -> as written
    kinds: dict = field(default_factory=dict)  # key -> (that of its kind, the number of the sentence or None if only the name says so)
    facts: list = field(default_factory=list)  # (key, relation, key, sentence): what else is said of these things

    def above(self, name):
        """The kinds it belongs to, the nearest first."""
        found = []
        while name in self.kinds:
            name = self.kinds[name][0]
            found.append(name)
        return found


def _thing(text):
    """A short name for a thing, or nothing."""
    text = re.sub(r"^(?:an?|the|its|their|any|some|other|many|most|all|both|inference:?)\s+", "", text.strip(" ,.“”\"'*"), flags=re.IGNORECASE)
    text = END.sub("", text).strip(" ,.“”\"'*")
    words = WORD.findall(text)
    small = {x.casefold() for x in words} & (STOP | ONTO | {"no", "not", "a", "an", "the"})
    if not words or len(words) > 4 or small - {"of"} or words[0].casefold() in POINTERS or len(text) > 50:
        return ""
    return text


def ontology(made):
    found, written = Ontology(), {k: label for k, label, _, _ in made.words}

    def add(one, kind, number):
        one, kind = _thing(one), _thing(kind)
        a, b = key(one), key(kind)
        if not a or not b or a == b or a in found.kinds or a in [b, *found.above(b)]:
            return
        for name, label in ((a, one), (b, kind)):
            found.labels.setdefault(name, written.get(name) or label)
        found.kinds[a] = b, number
    for number, sentence in enumerate(made.sentences):
        text = re.sub(r"^Inference:\s*", "", sentence.text)
        if re.search(r"[가-힣]", text):
            if match := KOREAN_KIND.match(text):
                add(match["a"], match["b"].rpartition(" ")[2] if len(match["b"].split()) > 3 else match["b"], number)
            continue
        if match := KIND.match(text):
            add(match["a"], match["b"], number)
        for match in (*SUCH_AS.finditer(text), *AND_OTHER.finditer(text)):
            for one in re.split(r",\s*(?:and\s+|or\s+)?|\s+(?:and|or)\s+", match["a"])[:6]:
                words = one.split()  # "barges and yachts use the harbour" ends with the yachts
                end = next((i for i in range(1, len(words)) if words[i].casefold() in VERBS), len(words))
                add(" ".join(words[:end]), match["b"], number)
    # "high blood pressure" is a blood pressure, if the text also speaks of that alone
    names = {k: label for k, label, _, _ in made.words[:80]}
    for a, _, b, _ in made.triples:
        for one in (a, b):
            if (thing := _thing(one)) and len(thing.split()) <= 4:
                names.setdefault(key(thing), thing)
    for name in sorted(names):
        parts = name.split()
        for start in range(1, len(parts)):
            if (kind := " ".join(parts[start:])) in names and not re.search(r"\d", name) and parts[0] not in VAGUE | VERBS and not parts[0].endswith("ing"):
                add(names[name], names[kind], None)
                break
    known = found.labels.keys()
    for a, relation, b, number in made.triples:
        one, other = key(_thing(a)), key(_thing(b))
        if one in known and other and one != other and relation.casefold() not in IS:
            found.labels.setdefault(other, _thing(b))
            found.facts.append((one, relation, other, number))
    return found


def taxonomy(made, onto, size):
    """As for analysis.knowledge: arrows from things to their kinds, then from both to what they do."""
    worth = {k: score for k, _, score, _ in made.words}
    below = Counter(kind for kind, _ in onto.kinds.values())

    def value(name):
        return sum(worth.get(x, 0) for x in (name, *name.split())) + 0.01
    nodes, edges = {}, []
    order = sorted(onto.kinds, key=lambda x: (-(below[onto.kinds[x][0]] > 1), -value(onto.kinds[x][0]) - value(x), x))
    for name, relation, other in [*((x, "is a", onto.kinds[x][0]) for x in order), *((a, r, b) for a, r, b, _ in onto.facts)]:
        if len(nodes.keys() | {name, other}) > size or any({name, other} == {x[0], x[1]} for x in edges):
            continue
        for x in (name, other):
            nodes[x] = onto.labels[x]
        edges.append((name, other, relation, 1))
    return [(x, label, value(x) * (1 + below[x])) for x, label in nodes.items()], edges


def defining(made, onto):
    """Numbers of the sentences that say what the main things are, then of those that say what they do."""
    worth, best = {k: score for k, _, score, _ in made.words}, {}
    for name, (kind, number) in onto.kinds.items():
        if number is not None:
            best[number] = best.get(number, 0) + 2 * sum(worth.get(x, 0) for x in {*name.split(), name, *kind.split(), kind}) + 0.1
    for a, _, b, number in onto.facts:
        best[number] = best.get(number, 0) + 0.5 * sum(worth.get(x, 0) for x in {*a.split(), a, *b.split(), b})
    return sorted(best, key=lambda x: (-best[x], x))[:SENTENCES]


# Graph embeddings
@dataclass
class Graph:
    labels: dict
    facts: list  # (key, relation, key, sentence)
    guesses: list  # (key, relation, key, trust from 0 to 1, why)
    rows: dict  # key -> its vector


def graph(made, onto):
    """The facts of the text and its kinds as vectors, and facts that follow from them by rules, the likeliest first."""
    labels, facts, said = dict(onto.labels), [], set()

    def learn(a, relation, b, number):
        if a != b and (a, relation, b) not in said:
            said.add((a, relation, b))
            facts.append((a, relation, b, number))
    for a, relation, b, number in made.triples:
        labels.setdefault(key(a), a)
        labels.setdefault(key(b), b)
        learn(key(a), relation, key(b), number)
    for name, (kind, number) in onto.kinds.items():
        learn(name, "is a", kind, number)
    entities = sorted({x for a, _, b, _ in facts for x in (a, b)})
    relations = sorted({x[1] for x in facts})
    if len(facts) < 3:
        return Graph(labels, facts, [], {})
    points, ways = _translate(facts, entities, relations)
    at, way = {x: i for i, x in enumerate(entities)}, {x: i for i, x in enumerate(relations)}

    def miss(a, relation, b):
        return float(np.linalg.norm(points[at[a]] + ways[way[relation]] - points[at[b]]))
    usual = float(np.mean([miss(a, r, b) for a, r, b, _ in facts])) or 1
    tied, proposed = {frozenset((a, b)) for a, _, b, _ in facts}, {}

    def propose(a, relation, b, why):
        if a != b and frozenset((a, b)) not in tied and a in at and b in at:
            proposed.setdefault((a, relation, b), why)
    does = defaultdict(list)
    for a, relation, b, _ in facts:
        does[a].append((relation, b))
    for a in entities:
        for relation, b in does[a]:
            for further, c in does[b]:
                # Not what was done to a kind once, or what it does not do: that need not hold for each of its things
                if relation == "is a" and further != "is a" and not set(further.casefold().split()) & (BE | {"not", "cannot", "never"}):
                    propose(a, further, c, f"{labels[a]} is a {labels[b]}, and {labels[b]} {further} {labels[c]}")
                elif relation == further == "is a" or relation == further and _carries(relation):
                    propose(a, relation, c, f"{labels[a]} {relation} {labels[b]}, and {labels[b]} {further} {labels[c]}")
    guesses = [(a, r, b, round(1 / (1 + (miss(a, r, b) / usual) ** 2), 2), why) for (a, r, b), why in proposed.items()]
    return Graph(labels, facts, sorted(guesses, key=lambda x: (-x[3], x[:3])), {x: points[i] for x, i in at.items()})


def _carries(relation):
    """Whether it goes on from one thing to the next: what a cause of a cause causes."""
    return bool({fold(x) for x in relation.split()} & {"cause", "caused", "lead", "require", "contain", "include", "precede", "increase", "raise"})


def _translate(facts, entities, relations, size=24, rounds=250):
    """TransE: a vector for each thing and relation, so that one + relation lies near the other, and far from things not said. The same each time."""
    chance = np.random.default_rng(7)
    points, ways = chance.normal(size=(len(entities), size)), chance.normal(size=(len(relations), size)) * 0.5
    at, way = {x: i for i, x in enumerate(entities)}, {x: i for i, x in enumerate(relations)}
    heads, links, tails = (np.array(x) for x in zip(*((at[a], way[r], at[b]) for a, r, b, _ in facts), strict=True))
    points /= np.linalg.norm(points, axis=1, keepdims=True)
    for step in range(rounds):
        rate = 0.1 * (1 - step / rounds) + 0.005
        other = chance.integers(len(entities), size=len(facts))
        first = chance.random(len(facts)) < 0.5
        bad_heads, bad_tails = np.where(first, other, heads), np.where(first, tails, other)
        good, bad = points[heads] + ways[links] - points[tails], points[bad_heads] + ways[links] - points[bad_tails]
        wrong = ((good ** 2).sum(1) + 1 > (bad ** 2).sum(1))[:, None]
        good, bad = good * wrong * rate, bad * wrong * rate
        np.add.at(points, heads, -good)
        np.add.at(points, tails, good)
        np.add.at(ways, links, bad - good)
        np.add.at(points, bad_heads, bad)
        np.add.at(points, bad_tails, -bad)
        points /= np.maximum(np.linalg.norm(points, axis=1, keepdims=True), 1)
    return points, ways


def reasoned(made, found, size, most=6):
    """As for analysis.knowledge: the best tied facts, and guesses, whose relation ends with "?"."""
    worth = {k: score for k, _, score, _ in made.words}
    uses = Counter(x for a, _, b, _ in found.facts for x in (a, b))

    def value(name):
        return (sum(worth.get(x, 0) for x in name.split()) / max(len(name.split()), 1) ** 0.5 + 0.01) * (1 + 0.4 * uses[name])
    nodes, edges = {}, []

    def add(a, relation, b):
        if len(nodes.keys() | {a, b}) <= size and not any({a, b} == {x[0], x[1]} for x in edges):
            nodes.update({x: found.labels[x] for x in (a, b)})
            edges.append((a, b, relation, 1))
            return True
        return False
    stated = {(a, b): r for a, r, b, _ in found.facts}
    for a, relation, b, _, _ in found.guesses[:most]:  # with the facts that they follow from
        middle = next((x for x in uses if (a, x) in stated and (x, b) in stated), None)
        if middle and len(nodes.keys() | {a, middle, b}) <= size * 2 // 3:
            add(a, stated[a, middle], middle)
            add(middle, stated[middle, b], b)
            add(a, f"{relation}?", b)
    for a, relation, b, _ in sorted(found.facts, key=lambda x: (-value(x[0]) - value(x[2]), x[:3])):
        add(a, relation, b)
    return [(x, label, value(x)) for x, label in nodes.items()], edges


def telling(made, found):
    """Numbers of the sentences whose facts tie the most used things together, each about something new."""
    uses, worth = Counter(x for a, _, b, _ in found.facts for x in (a, b)), {k: score for k, _, score, _ in made.words}
    things = defaultdict(set)
    for a, _, b, number in found.facts:
        if number is not None:
            things[number] |= {a, b}
    chosen, covered = [], set()
    while things and len(chosen) < SENTENCES:
        best = max(things, key=lambda i: (sum((uses[x] + sum(worth.get(y, 0) for y in x.split())) * (0.2 if x in covered else 1) for x in things[i]), -i))
        covered |= things.pop(best)
        chosen.append(best)
    return chosen


# For the end of a note
def used(made, size, shown):
    """How each part of a note was found, as Markdown. shown: the picture that was open."""
    vectors, tied, onto, claude = made.known["vectors"], made.known["graph"], made.known["ontology"], made.by == "Claude"

    def count(number, what):
        return f"{number:,} {what}{'' if number == 1 else 's'}"
    parts = [
        ("Core words and sentences", "chosen by Claude." if claude else
         "TextRank. A word beside other important words counts more, and so does a sentence that shares words with many others.",
         f"{count(min(size, len(made.words)), 'word')} and {count(min(len(made.core), 5), 'sentence')} are listed."),
        ("Knowledge graph", "subject, relation and object, " + ("as Claude read them." if claude else "found by verbs and the order of words."),
         f"{count(len(made.triples), 'fact')} found."),
        ("Semantic network", "co-occurrence. Two words are tied if they stand in the same sentence; the number says in how many.", ""),
        ("Rhetorical structure", "Rhetorical Structure Theory. Each part serves another, " +
         ("as Claude read it." if claude else "as signal words such as “because” and “but” suggest."),
         f"{count(len(made.units), 'part')}{f', {made.left_out} left out' if made.left_out else ''}."),
        ("Vector embeddings", ("distributional semantics. Words are alike if they keep the same company: PPMI of words up to five apart, reduced to at most "
                               "50 dimensions by singular value decomposition, compared by cosine."),
         f"{count(len(vectors.at), 'word')} learned from {count(len(made.sentences), 'sentence')} here and {made.learned:,} in the Library and notes."),
        ("Graph embeddings", "neuro-symbolic. Rules propose facts that follow from the stated ones, and vectors learned from the facts (TransE) rank them.",
         f"{count(len(tied.facts), 'fact')}, with kinds, gave {count(len(tied.guesses), 'guess').replace('guesss', 'guesses')}."),
        ("Ontology", "what is a kind of what, from patterns such as “is a” and “such as”, and from names that hold a shorter name.",
         f"{count(len(onto.kinds), 'kind')} found.")]
    where = ("Claude read the text for the core, the facts and the structure; the rest was worked out on this computer." if claude else
             "All of it was worked out on this computer, by counting and by rules, so it is rough.")
    return ["", "## Techniques", "", *(f"- **{name}:** {how} {found}".rstrip() for name, how, found in parts), "",
            f"{where} Shown when kept: {shown[0].lower()}{shown[1:]}, {count(size, 'word')}."]
