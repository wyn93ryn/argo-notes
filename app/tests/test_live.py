"""Editing a note that looks like the finished page."""
import pytest
from conftest import wait
from look import theme
from notebook import live
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QInputMethodEvent, QMouseEvent, QTextCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

NOTE = """---
title: x
---
![[assets/pixel/whale.svg|32]]

# Title 🐳 **big**

Some **bold**, *it*, `**code**`, [words](https://a.b), 1 mg ⚠️ verify 한국어 **굵게**.

> [!warning] Beware
> quoted

- one
- [ ] to do

```
**raw**
```
end"""


def kinds(text, cursor=None, before=live.PLAIN):
    """What each kind of look covers in a line."""
    found = {}
    for start, end, kind in live.read(text, before, cursor=cursor).spans:
        if end > start:
            found.setdefault(kind, []).append(text[start:end])
    return found


@pytest.mark.parametrize("text, kind, covered", [
    ("a **b** c", "bold", ["**b**"]), ("a __b__ c", "bold", ["__b__"]), ("a *b* c", "italic", ["*b*"]),
    ("a _b_ c", "italic", ["_b_"]), ("a ~~b~~ c", "struck", ["~~b~~"]), ("## T", "h2", ["## T"]),
    ("a `b` c", "code", ["`b`"]), ("[a](b)", "link", ["[a](b)"]), ("[[a|b]]", "link", ["[[a|b]]"]),
    ("x[^1]", "link", ["[^1]"]), ("| a | b |", "table", ["| a | b |"]),
])
def test_looks(text, kind, covered):
    assert kinds(text)[kind] == covered


@pytest.mark.parametrize("text", ["2 * 3 * 4", "snake_case_name", "a ** b ** c", "#tag", "`*a*`", "[[a_b_c]]",
                                  "https://a.b/x_y_z", "![[photo.png]]", "\\"])
def test_what_is_no_markdown_stays(text):
    assert not {"bold", "italic", "struck", "h1"} & set(kinds(text))


def test_signs_show_where_the_cursor_is():
    text = "a **b** and **c**"
    assert kinds(text)["hidden"] == ["**"] * 4 and "dim" not in kinds(text)
    assert kinds(text, 4)["dim"] == ["**"] * 2 and kinds(text, 4)["hidden"] == ["**"] * 2
    assert kinds("# T")["hidden"] == ["# "] and kinds("# T", 3)["dim"] == ["# "]
    embed = "![[assets/pixel/whale.svg|24]]"
    assert live.read(embed).pictures == [(0, "whale", 32)] and not live.read(embed, cursor=3).pictures


def test_an_empty_line_keeps_its_height():
    for text in ("> ", "# ", ">", "⚠️"):
        assert "hidden" not in kinds(text), text


def test_code_blocks_go_on_until_their_end():
    state = live.read("```python").state
    assert state >= live.CODE and live.read("~~~", state).state == state
    assert kinds("**a**", before=state) == {"code": ["**a**"]}
    assert live.read("```", state).state == live.PLAIN
    assert live.read("---", first=True).state == live.FRONT and live.read("---").state == live.PLAIN


def test_looking_at_a_note_is_no_edit(editor, tmp_path):
    note = tmp_path / "n.md"
    note.write_text(NOTE)
    editor.open(note, None)
    for _ in range(12):
        QTest.keyClick(editor.text, Qt.Key_Down)
    editor.retheme()
    wait(50)
    assert not editor.touched and not editor.timer.isActive() and not editor.text.document().isUndoAvailable()
    assert editor.text.toPlainText() == NOTE and note.read_text() == NOTE


def test_typing_saves_only_what_was_typed(editor, tmp_path):
    note = tmp_path / "n.md"
    note.write_text(NOTE)
    editor.open(note, None)
    editor.text.moveCursor(QTextCursor.End)
    QTest.keyClicks(editor.text, " **x**")
    assert editor.touched and editor.save() and note.read_text() == NOTE + " **x**"
    for _ in range(9):
        editor.text.undo()
    assert editor.text.toPlainText() == NOTE


def test_a_korean_syllable_can_be_written_before_a_picture(editor, tmp_path):
    note = tmp_path / "n.md"
    note.write_text("ab ![[whale.svg|24]] ![[fish.svg|24]]")
    editor.open(note, None)
    before = [place.left() for _, _, place, _ in editor.text._pictures()]
    QApplication.sendEvent(editor.text, QInputMethodEvent("한", []))
    wait(20)
    after = [place.left() for _, _, place, _ in editor.text._pictures()]
    assert len(after) == 2 and all(y > x for x, y in zip(before, after, strict=True))
    end = QInputMethodEvent()
    end.setCommitString("한")
    QApplication.sendEvent(editor.text, end)
    assert editor.text.toPlainText().startswith("한ab !")


def test_hidden_signs_take_no_room(editor, tmp_path):
    def width(text):
        (tmp_path / "n.md").write_text(text + "\nx")
        editor.open(tmp_path / "n.md", None)
        editor.text.moveCursor(QTextCursor.End)
        block = editor.text.document().firstBlock()
        editor.text.blockBoundingGeometry(block)  # lays it out
        layout = block.layout()
        return layout.lineAt(0).naturalTextWidth()
    assert abs(width("a [words](https://example.org/a/long/address) b") - width("a words b")) < 4
    assert abs(width("![[assets/pixel/whale.svg|24]]") - 35) < 5


def test_a_click_ticks_a_box(editor, tmp_path):
    note = tmp_path / "n.md"
    note.write_text("🐳 x\n\n- [ ] 🐳 to do")
    editor.open(note, None)
    for wanted in ("- [x] 🐳 to do", "- [ ] 🐳 to do"):
        place = next(place for _, name, place, _ in editor.text._pictures() if name.startswith("bullet"))
        QTest.mouseClick(editor.text.viewport(), Qt.LeftButton, pos=place.center().toPoint())
        assert editor.text.toPlainText().split("\n")[2] == wanted
    editor.text.setReadOnly(True)
    QTest.mouseClick(editor.text.viewport(), Qt.LeftButton, pos=place.center().toPoint())
    assert editor.text.toPlainText().endswith("- [ ] 🐳 to do")


def test_signs_wait_until_the_mouse_is_up(editor, tmp_path):
    (tmp_path / "n.md").write_text("one\n\n**two** three")
    editor.open(tmp_path / "n.md", None)
    spot = editor.text.cursorRect(QTextCursor(editor.text.document().lastBlock())).center() + QPoint(9, 0)
    QTest.mousePress(editor.text.viewport(), Qt.LeftButton, pos=spot)
    assert editor.text.place.blockNumber() == 0
    QTest.mouseRelease(editor.text.viewport(), Qt.LeftButton, pos=spot)
    assert editor.text.place.blockNumber() == 2


def double_click(viewer, words):
    where = QPointF(viewer.cursorRect(viewer.document().find(words)).center())
    QApplication.sendEvent(viewer.viewport(), QMouseEvent(QEvent.MouseButtonDblClick, where, viewer.mapToGlobal(where),
                                                          Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))


def test_a_double_click_writes_on_there(window, vault_root):
    note = vault_root / "notes/n.md"
    note.write_text(NOTE)
    window.show()
    window.open_page("notes/n.md")
    double_click(window.viewer, "quoted")
    assert window.editor.isVisibleTo(window)
    assert window.editor.text.textCursor().block().text() == "> quoted"
    assert not window.editor.touched and note.read_text() == NOTE


def test_a_double_click_on_a_wiki_page_only_selects(window, vault_root):
    (vault_root / "wiki/w.md").write_text("some words")
    window.show()
    window.open_page("wiki/w.md")
    double_click(window.viewer, "words")
    assert not window.editor.isVisibleTo(window) and window.viewer.textCursor().selectedText() == "words"


def test_the_look_follows_the_theme(editor, tmp_path, monkeypatch):
    (tmp_path / "n.md").write_text("# T\nx")
    editor.open(tmp_path / "n.md", None)
    seen = []
    for dark in (False, True):
        monkeypatch.setattr(theme, "is_dark", lambda dark=dark: dark)
        theme.apply()
        editor.retheme()
        layout = editor.text.document().firstBlock().layout()
        formats = layout.formats()
        look = formats[-1].format
        seen.append(look.foreground().color().name())
    assert seen == [theme.DAWN["love"], theme.MOON["love"]]
    monkeypatch.undo()
    theme.apply()


def test_a_long_note_stays_quick(editor, tmp_path):
    import time
    (tmp_path / "n.md").write_text(NOTE.partition("---\n![")[2] * 300)
    editor.open(tmp_path / "n.md", None)
    editor.text.moveCursor(QTextCursor.End)
    start = time.monotonic()
    QTest.keyClicks(editor.text, "twenty letters here.")
    assert (time.monotonic() - start) / 20 < 0.1
