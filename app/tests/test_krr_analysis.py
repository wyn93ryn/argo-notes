"""The KRR tab: core words and sentences, and the pictures that come from them."""
import json
import shutil
import sys
import time

import argo_notes
import pytest
from conftest import wait_until
from krr import analysis, panel
from PySide6.QtCore import QPoint, Qt, QUrl
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox
from tabs import claude

TEXT = """---
title: Blood pressure
---

# Blood pressure

High blood pressure causes heart disease. Blood pressure rises with age[^a], because arteries stiffen.
However, exercise lowers blood pressure. For example, walking helps. See [[target-trial]].

- The doctor measures blood pressure.
- If the reading is high, the doctor prescribes medication.

| a | table |
|---|---|

```
code causes trouble
```

> [!note] Inference
> Salt raises blood pressure.

[^a]: [[raw/x.pdf#page=1|X, p.1]]
"""
KOREAN = "고혈압은 혈압이 높은 상태이다. 고혈압은 뇌졸중의 위험을 높인다. 증상이 없지만 심장을 손상시킨다. 따라서 혈압 측정이 필요하다."


@pytest.fixture
def made():
    return analysis.analyse("Blood pressure", TEXT)


def test_only_sentences_are_read(made):
    whole = " ".join(x.text for x in made.sentences)
    assert "code" not in whole and "table" not in whole and "[" not in whole and "p.1" not in whole
    assert "See target trial." in whole and "Inference: Salt raises blood pressure." in whole
    assert analysis.split("Use e.g. salt. Dr. Kim said so. It is 3.5 now.") == ["Use e.g. salt.", "Dr. Kim said so.", "It is 3.5 now."]


def test_core_words_and_sentences(made):
    assert made.words[0][1] == "blood pressure" and made.words[0][3] == 5
    assert not {x[0] for x in made.words} & {"the", "however", "because"}
    assert made.sentences[made.core[0]].text.count("lood pressure") == 1
    assert [analysis.fold(x) for x in ("Trials", "studies", "biases", "analysis", "혈압은", "병원에서")] == [
        "trial", "study", "biase", "analysis", "혈압", "병원"]


def test_facts(made):
    facts = {x[:3] for x in made.triples}
    assert {("High blood pressure", "causes", "heart disease"), ("exercise", "lowers", "blood pressure"),
            ("doctor", "measures", "blood pressure"), ("doctor", "prescribes", "medication"),
            ("Salt", "raises", "blood pressure")} <= facts
    for text in ("Avoid small changes.", "It may.", "The plans of the ship.", "Five births a day.", "The follow-up load from trials."):
        assert not analysis.analyse("T", text).triples
    assert analysis.analyse("GRADE", "Rates the evidence.").triples[0][:3] == ("GRADE", "rates", "evidence")


def test_structure(made):
    found = {x.text.rstrip(",."): (x.relation, x.head) for x in made.units}
    texts = [x.text.rstrip(",.") for x in made.units]
    assert found["High blood pressure causes heart disease"] == ("", None)
    assert found["because arteries stiffen"] == ("Cause", texts.index("Blood pressure rises with age"))
    assert found["However, exercise lowers blood pressure"][0] == "Contrast" and found["For example, walking helps"][0] == "Example"
    assert found["If the reading is high"] == ("Condition", texts.index("the doctor prescribes medication"))


def test_korean():
    made = analysis.analyse("고혈압", KOREAN)
    assert {"고혈압", "혈압"} <= {x[1] for x in made.words[:3]}
    assert ("고혈압", "높인다", "위험") in {x[:3] for x in made.triples}
    assert [x.relation for x in made.units] == ["", "Elaboration", "Concession", "Elaboration", "Result"]


@pytest.mark.parametrize("text", ["", "word", "\n\n---\n", "```\nx y\n", "a b\r\nc d", "[!note] x", "= = =", "그 다", "\u2029\u00a0 a b", "(" * 3000,
                                  "a, but " * 400, "if " * 500 + "x, y z w"])
def test_odd_texts_do_no_harm(qapp, text):
    start = time.monotonic()
    made = analysis.analyse("T", text)
    for size in (12, 30):
        for nodes, edges in (analysis.network(made, size), analysis.knowledge(made, size)):
            analysis.groups([x[0] for x in nodes], edges)
            assert panel.arrange([x[0] for x in nodes], edges).keys() == {x[0] for x in nodes}
    assert analysis.as_note(made, 12, "2026-12-30", "") and len(analysis.depths(made.units)) == len(made.units)
    assert time.monotonic() - start < 5


def test_a_long_text(qapp):
    text = "\n\n".join(f"The ship{i} carries cargo{i % 50} because trade{i % 9} grows. However, it needs a crew{i % 20}." for i in range(700))
    start = time.monotonic()
    made = analysis.analyse("Long", text)
    assert time.monotonic() - start < 8 and len(made.units) <= analysis.LIMIT and made.left_out
    assert all(x.head is None or x.head < len(made.units) for x in made.units) and max(analysis.depths(made.units)) < 5


def answer(made, **other):
    count = len(made.units)
    return "Here it is:\n```json\n" + json.dumps({
        "words": ["heart disease", "not in the text"], "sentences": [2, 999, "x"], "triples": [["Salt", "raises", "blood pressure", count], ["a", "b", 3, 1]],
        "rst": [[1, 0, "Main"], *([i, 1, "Evidence"] for i in range(2, count + 1))]} | other) + "\n```"


def test_what_claude_says_is_checked(made):
    new, said = analysis.reply(made, answer(made))
    assert new.by == "Claude" and not said and new.words[0][1] == "heart disease" and "not in the text" not in {x[1] for x in new.words}
    assert new.core[0] == made.units[1].sentence and len(new.triples) == 1
    assert [x.relation for x in new.units[1:]] == ["Evidence"] * (len(made.units) - 1)
    loop = [[1, 0, ""], [2, 3, "Cause"], [3, 2, "Cause"], *([i, 1, "Cause"] for i in range(4, len(made.units) + 1))]
    for bad in (loop, loop[:2], [[1, 0, ""], [2, 1, "Gossip"]], "x", None, [[1, 0], []]):
        new, said = analysis.reply(made, answer(made, rst=bad))
        assert new.units == made.units and "rhetorical structure" in said
    for text in ("", "Sorry.", "{", "{}", "[]", '{"rst": 3, "triples": {"a": 1}}'):
        with pytest.raises(ValueError):
            analysis.reply(made, text)


def choose(view, name):
    view.view.setCurrentIndex(view.view.findData(name))


@pytest.fixture
def view(window, vault_root):
    (vault_root / "wiki/bp.md").write_text(TEXT.replace("title: Blood pressure", "title: Blood pressure\ntags: [field/medicine]"))
    window.show()
    window.krr_file("wiki/bp.md")
    return window.krr


def test_the_three_pictures(window, view):
    assert window.tabs.currentWidget() is view and view.name.text() == "Blood pressure"
    choose(view, "network")
    assert view.stack.currentWidget() is view.net and not view.net.arrows and view.net.edges
    choose(view, "knowledge")
    assert view.net.arrows and "doctor" in view.net.boxes
    choose(view, "rhetoric")
    assert view.stack.currentWidget() is view.scroll and len(view.structure.rows) == len(view.made.units)
    assert window.remembered("krr")["view"] == "rhetoric"
    again = argo_notes.Window()
    assert again.krr.view.currentData() == "rhetoric"
    again.close()
    again.deleteLater()


def test_boxes_do_not_cover_each_other(view):
    choose(view, "network")
    boxes = list(view.net.boxes.values())
    assert len(boxes) > 5 and not any(a.intersects(b) for i, a in enumerate(boxes) for b in boxes[i + 1:])
    assert all(view.net.rect().toRectF().contains(x) for x in boxes)


def test_a_click_shows_where_a_word_stands(view):
    choose(view, "knowledge")
    QTest.mouseClick(view.net, Qt.LeftButton, pos=view.net.boxes["doctor"].center().toPoint())
    text = view.core.toPlainText()
    assert view.net.picked == "doctor" and "“doctor”" in text and text.index("The doctor measures") < text.index("Core sentences")
    view.core.anchorClicked.emit(QUrl("word:" + "blood%20pressure"))
    assert view.net.picked == "blood pressure" and "“blood pressure”" in view.core.toPlainText()
    QTest.mouseClick(view.net, Qt.LeftButton, pos=QPoint(1, 1))
    assert not view.net.picked


def test_the_list_of_texts(window, view, vault_root):
    (vault_root / "notes/Sea").mkdir()
    (vault_root / "notes/Sea/n.md").write_text("The ship carries the cargo.")
    window.open_page("wiki/bp.md")
    QApplication.clipboard().setText("The crew loads the ship.")
    menu = QMenu()
    window.fill_texts(menu)
    actions = {x.text(): x for x in menu.actions()}
    assert "Open in the Library: bp" in actions
    actions["What I copied"].trigger()
    assert view.name.text() == "Copied text" and ("crew", "loads", "ship", 0) in view.made.triples
    folder = actions["My notes"].menu().actions()[0]
    assert folder.text() == "Sea"
    folder.menu().actions()[0].trigger()
    assert view.name.text() == "n" and view.source == "notes/Sea/n.md"


def test_it_is_kept_as_a_note_and_none_is_replaced(window, view, vault_root):
    view.keep.click()
    view.keep.click()
    first, second = sorted((vault_root / "notes/KRR").iterdir())
    assert first.read_text() == second.read_text()
    text = first.read_text()
    assert "[[wiki/bp|Blood pressure]]" in text and "- exercise → *lowers* → " in text and "**Cause:** because arteries stiffen." in text


def test_asking_claude(window, view, monkeypatch, tmp_path):
    fake = tmp_path / "claude.py"
    said = tmp_path / "said"
    said.write_text(answer(view.made))
    fake.write_text("import pathlib, sys\nhere = pathlib.Path(__file__).parent\n(here / 'args').write_text(' '.join(sys.argv[1:]), encoding='utf-8')\n"
                    "sys.stdout.buffer.write((here / 'said').read_bytes())\n")
    usual = claude.claude_args
    monkeypatch.setattr(shutil, "which", lambda name: sys.executable)
    monkeypatch.setattr(claude, "claude_args", lambda *given: [str(fake), *usual(*given)])
    view.closer.click()
    assert not view.closer.isEnabled() and window.tabs.currentWidget() is view
    assert wait_until(lambda: view.made.by == "Claude", 5000)
    assert view.closer.isEnabled() and "Read by Claude" in view.state.text()
    args = (tmp_path / "args").read_text()
    assert "1. High blood pressure causes heart disease." in args and "Edit" not in args and "Write" not in args
    window.krr_file("wiki/bp.md")
    said.write_text("I cannot.")
    view.closer.click()
    assert wait_until(lambda: "not in the form" in view.state.text(), 5000) and view.made.by == "rules"
    view.closer.click()
    window.krr_text("Other", "The crew loads the ship.")
    said.write_text(answer(view.made))
    assert wait_until(lambda: view.closer.isEnabled(), 5000) and view.made.title == "Other" and view.made.by == "rules"


def test_patient_data_is_not_sent(window, view, monkeypatch):
    monkeypatch.setattr(window, "run_claude", lambda *_, **__: pytest.fail("sent"))
    seen = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *x: seen.append(x[2]))
    window.krr_text("T", "The patient came in. MRN: 1234567 is on the chart.")
    view.closer.click()
    assert "patient" in seen[0]
