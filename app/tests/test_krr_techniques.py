"""Vector embeddings, graph embeddings and ontologies in the KRR tab."""
import numpy as np
import pytest
from krr import analysis, techniques
from PySide6.QtWidgets import QMenu
from test_linked import entries

SHIPS = """A tanker is a ship. A ferry is a kind of ship. A ship requires a pilot. Vessels such as tugs, barges and yachts use the harbour.
High blood pressure damages arteries. Blood pressure rises with age. Smoking causes high blood pressure. Arteries carry blood.
A storm causes delays. Delays cause losses. The pilot steers the ship. The ship was sold to a bank."""
FIELDS = "---\ntitle: {0}\ntags: [field/{1}]\nlast_checked: 2099-01-01\n---\n# {0}\n\n{2}\n"


@pytest.fixture
def made():
    return analysis.analyse("Ships", SHIPS)


def names(onto):
    return {onto.labels[a].casefold(): onto.labels[b].casefold() for a, (b, _) in onto.kinds.items()}


def test_kinds(made):
    found = names(techniques.ontology(made))
    assert found["tanker"] == found["ferry"] == "ship" and found["tugs"] == found["barges"] == found["yachts"] == "vessels"
    assert found["high blood pressure"] == "blood pressure"
    facts = techniques.ontology(made).facts
    assert ("ship", "requires", "pilot") in [x[:3] for x in facts]
    korean = techniques.ontology(analysis.analyse("x", "고혈압은 질환이다. 당뇨병은 질환이다. 질환은 상태이다."))
    assert names(korean) == {"고혈압": "질환", "당뇨병": "질환", "질환": "상태"} and korean.above("고혈압") == ["질환", "상태"]


def test_kinds_never_go_in_a_circle():
    onto = techniques.ontology(analysis.analyse("x", "A cat is a pet. A pet is a friend. A friend is a cat. It is a pity. A dog is not a cat. Plans a trip as if it were a tour."))
    assert names(onto) == {"cat": "pet", "pet": "friend"}


def test_rules_guess_and_say_why(made):
    found = techniques.graph(made, techniques.ontology(made))
    guesses = {(found.labels[a].casefold(), r, found.labels[b].casefold()): (trust, why) for a, r, b, trust, why in found.guesses}
    assert ("tanker", "requires", "pilot") in guesses and "is a" in guesses["tanker", "requires", "pilot"][1]
    stated = {(a, b) for a, _, b, _ in found.facts}
    assert all(0 < x[3] <= 1 and (x[0], x[2]) not in stated for x in found.guesses)
    assert not any("sold" in r for _, r, _ in guesses)  # what happened to one ship once
    assert [x[3] for x in found.guesses] == sorted((x[3] for x in found.guesses), reverse=True)
    again = techniques.graph(made, techniques.ontology(made))
    assert again.guesses == found.guesses


def test_vectors_of_things_said_are_nearer(made):
    found = techniques.graph(made, techniques.ontology(made))
    facts = [(a, r, b) for a, r, b, _ in found.facts]
    points, ways = techniques._translate(found.facts, sorted(found.rows), sorted({x[1] for x in facts}))
    at, way = {x: i for i, x in enumerate(sorted(found.rows))}, {x: i for i, x in enumerate(sorted({x[1] for x in facts}))}
    good = np.mean([np.linalg.norm(points[at[a]] + ways[way[r]] - points[at[b]]) for a, r, b in facts])
    bad = np.mean([np.linalg.norm(points[at[a]] + ways[way[r]] - points[at[x]]) for a, r, b in facts for x in at if x not in (a, b)])
    assert good < bad * 0.7


def test_words_with_the_same_company_are_near():
    text = " ".join(f"The {x} drinks warm milk at night. The {x} sleeps near the fire. The {y} needs strong fuel for its engine. The {y} drives along the road."
                    for x, y in (("cat", "truck"), ("kitten", "lorry"), ("cat", "lorry"), ("kitten", "truck")))
    made = analysis.analyse("x", text)
    for sentence in made.sentences:  # each word alone, also where two often stand together
        sentence.words = [analysis.fold(x) for x in analysis.WORD.findall(sentence.text) if x.casefold() not in analysis.STOP]
    space = techniques.vectors(made)
    like = {(a, b): space.rows[space.at[a]] @ space.rows[space.at[b]] for a in ("cat", "truck") for b in ("kitten", "lorry")}
    assert like["cat", "kitten"] > like["cat", "lorry"] + 0.3 and like["truck", "lorry"] > like["truck", "kitten"] + 0.3


def test_summaries(made):
    onto = techniques.ontology(made)
    for chosen in (techniques.central(made, techniques.vectors(made)), techniques.telling(made, techniques.graph(made, onto)), techniques.defining(made, onto)):
        assert 3 <= len(chosen) <= techniques.SENTENCES and len(set(chosen)) == len(chosen)
    assert "A tanker is a ship." in [made.sentences[x].text for x in techniques.defining(made, onto)]
    twice = analysis.analyse("x", "The tide lifts the boat in the harbour today. " * 3 + "The pilot steers the boat past the rocks. The crew ties the boat to the pier.")
    assert len({twice.sentences[x].text for x in techniques.central(twice, techniques.vectors(twice))}) == len(techniques.central(twice, techniques.vectors(twice))) >= 2


@pytest.mark.parametrize("text", ["", "One.", "Only words", "가 나 다.", "A is a A. A is a B.", "x " * 3000, "The cat sat. " * 5])
def test_odd_texts_do_no_harm(window, text):
    view = window.krr
    view.open("odd", text)
    for number in range(view.view.count()):
        view.view.setCurrentIndex(number)
        view.pick("cat")
    if view.ready():
        view._keep()


def test_the_tab_and_its_pictures(window, made, vault_root):
    view, number = window.krr, window.tabs.indexOf(window.krr)
    assert window.tabs.tabText(number) == "KRR" and "Knowledge Representation & Reasoning" in window.tabs.tabToolTip(number)
    view.open("Ships", SHIPS)
    for name in ("vectors", "graph", "ontology"):
        view.view.setCurrentIndex(view.view.findData(name))
        assert view.net.boxes and view.stack.currentWidget() is view.net and "Summary: " in view.core.toPlainText()
        window.krr.grab()
    view.view.setCurrentIndex(view.view.findData("graph"))
    assert any(x[2].endswith("?") for x in view.net.edges) and "Guesses, not said in the text" in view.core.toPlainText()
    view.view.setCurrentIndex(view.view.findData("ontology"))
    view.pick("tanker")
    assert "Is a kind of\nship" in view.core.toPlainText()
    view.view.setCurrentIndex(view.view.findData("vectors"))
    view.pick("ship")
    assert "Nearest in meaning" in view.core.toPlainText()
    view.keep.click()
    [note] = (vault_root / "notes/KRR").glob("*.md")
    text = note.read_text()
    assert all(f"## {x}\n" in text for x in ("Vector embeddings", "Graph embeddings", "Ontology")) and "> [!note] Inference" in text


def test_whole_fields_and_folders(window, vault_root):
    (vault_root / "wiki/a.md").write_text(FIELDS.format("Tides", "navigation", "Moves the water twice a day. The moon causes tides."))
    (vault_root / "wiki/b.md").write_text(FIELDS.format("Ships", "navigation", "A tanker is a ship."))
    (vault_root / "wiki/c.md").write_text(FIELDS.format("Pills", "medicine", "A pill is a drug."))
    for file in ("sent.md", "KRR/e.md", "Planner/2026/2026-12-31.md", "sub/one.md", "sub/two.md"):
        (vault_root / "notes" / file).parent.mkdir(parents=True, exist_ok=True)
        (vault_root / "notes" / file).write_text(f"# {file}\n\nA ferry is a ship too.")
    (vault_root / "notes/sent.md").write_text("---\nlibrary: navigation\n---\nA ferry is a ship.")
    window.update_list()
    menu = QMenu(window)
    window.fill_texts(menu)
    entries(menu)["The whole field (3 pages)"].trigger()
    made = window.krr.made
    assert made.title == "Navigation: 3 pages" and {x.casefold() for x in made.titles} == {"tides", "ships", "sent"}
    assert window.krr.known("ontology").kinds.keys() >= {"tanker", "ferry"}
    window.library_menu(menu, "notes", "section:medicine")
    entries(menu)["Open this field in KRR (1 page)"].trigger()
    assert window.krr.made.title == "Medicine: 1 page"
    window.fill_menu(menu, "notes/sub", "folder:notes/sub")
    entries(menu)["Open this folder in KRR (2 notes)"].trigger()
    assert window.krr.made.title == "sub: 2 pages"
    window.fill_menu(menu, "notes", "folder:notes")
    assert "Open this folder in KRR (3 notes)" in entries(menu)  # none kept from KRR, no planner
    assert set(window.pages_in("")) == {"wiki/a.md", "wiki/b.md", "wiki/c.md", "notes/sent.md"}


def test_vectors_learn_from_the_library_and_only_what_changed(window, vault_root, monkeypatch):
    (vault_root / "wiki/a.md").write_text("The moon causes tides.")
    (vault_root / "notes/n.md").write_text("The tide lifts boats.")
    assert len(window.all_words()) == 2
    read, usual = [], analysis.analyse
    monkeypatch.setattr(analysis, "analyse", lambda title, *rest: read.append(title) or usual(title, *rest))
    (vault_root / "notes/m.md").write_text("Boats need water.")
    assert len(window.all_words()) == 3 and read == ["notes/m.md"]


def test_a_note_ends_with_the_techniques(window, vault_root):
    view = window.krr
    view.open("Ships", SHIPS)
    view.view.setCurrentIndex(view.view.findData("ontology"))
    view.keep.click()
    [note] = (vault_root / "notes/KRR").glob("*.md")
    end = note.read_text().partition("## Techniques\n")[2]
    assert end and "## " not in end  # the last part
    for name in ("Core words and sentences", "Knowledge graph", "Semantic network", "Rhetorical structure", "Vector embeddings", "Graph embeddings", "Ontology"):
        assert f"- **{name}:** " in end
    assert f"{len(view.made.triples)} facts found." in end and f"{len(view.known('graph').guesses)} guess" in end and "guesss" not in end
    assert "worked out on this computer" in end and "Claude" not in end and end.strip().endswith(f"Shown when kept: ontology, {view.size.currentData()} words.")


def test_the_techniques_say_what_claude_did(window):
    view = window.krr
    view.open("Ships", SHIPS)
    view.made.by = "Claude"
    text = "\n".join(view._more())
    assert "chosen by Claude" in text and "as Claude read them" in text and "the rest was worked out on this computer" in text


def test_the_picture_is_made_of_dots(window):
    """Each picture pixel is a square of U by U screen pixels of one color, but for the letters."""
    view = window.krr
    view.net.resize(700, 500)
    for pairs in ([("a", "b", "", 4), ("b", "c", "", 1)], [("a", "b", "lifts", 1), ("c", "a", "is a?", 1)]):
        view.net.show_graph([(x, "", 1) for x in "abc"], [(a, b, "", n) for a, b, _, n in pairs], bool(pairs[0][2]))
        shown = view.net.grab().toImage()
        assert all(shown.pixel(x, y) == shown.pixel(x + 1, y) == shown.pixel(x, y + 1) == shown.pixel(x + 1, y + 1)
                   for x in range(0, 698, 2) for y in range(0, 498, 2))


def test_words_on_lines_can_be_read(window):
    net = window.krr.net
    net.resize(800, 600)
    net.show_graph([(x, f"thing {x}", 1) for x in "abcd"], [("a", "b", "is part of", 1), ("b", "c", "causes", 1), ("c", "d", "is a", 1)], True)
    taken = [x.toRect() for x in net.boxes.values()]
    for a, b, word, _ in net.edges:
        start, end = net._border(net.boxes[a], net.boxes[b].center()), net._border(net.boxes[b], net.boxes[a].center())
        place = net._free(start, end, net.fontMetrics().size(0, word), taken)
        assert not any(place.intersects(x) for x in taken) and net.rect().contains(place)
        taken.append(place)
