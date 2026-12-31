"""Pixel symbols in notes, and Claude's creature."""
import shutil

import pytest
from conftest import POSIX, wait_until
from look import theme
from markup import symbols
from markup.markdown_view import render
from PySide6.QtCore import QProcess, QUrl
from PySide6.QtGui import QTextCursor, QTextDocument
from PySide6.QtWidgets import QMenu


def images(document):
    """(name, link) of each picture in a page."""
    found, cursor = [], document.find("\ufffc")
    while not cursor.isNull():
        look = cursor.charFormat()
        found.append((look.toImageFormat().name(), look.anchorHref()))
        cursor = document.find("\ufffc", cursor.selectionEnd())
    return found


@pytest.mark.parametrize("line, shown", [
    ("a ![[assets/pixel/whale.svg|24]] b", "a ![whale](pixel:whale-32) b"),
    ("![[whale.svg]]", "![whale](pixel:whale-128)"),
    ("![[whale.svg|9999]] ![[whale.svg|0]]", "![whale](pixel:whale-128) ![whale](pixel:whale-16)"),
    ("![[assets/pixel/nothing.svg|24]] x", "x"),
    ("![[photo.png]] x", "x"),
    ("`![[whale.svg]]` ![[fish.svg|24]]", "`![[whale.svg]]` ![fish](pixel:fish-32)"),
    ("10:30 [[whale]]", "10:30 [[whale]]"),
])
def test_a_symbol_is_an_embed(line, shown):
    assert symbols.show(line) == shown


def test_every_symbol_can_be_put_in_a_note():
    for name in symbols.SYMBOLS:
        assert symbols.show(symbols.embed(name)) == f"![{name}](pixel:{name}-32)"
        assert (theme.ROOT / f"assets/pixel/{name}.svg").is_file()


def test_a_symbol_above_the_title_stands_beside_it():
    page = "---\ntags: [x]\n---\n\n![[assets/pixel/ai.svg|32]]\n# Title\n\ntext ⚠️ verify"
    assert "# ![ai](pixel:ai-32) Title" in render(page)[0].splitlines()
    assert "(verify:7)" in render(page)[0]  # still the line of the file, counted from 0
    assert render("![[ai.svg|32]]\n\ntext")[0].split() == ["![ai](pixel:ai-32)", "text"]
    assert render("![[ai.svg|32]]")[0].strip() == "![ai](pixel:ai-32)"


def test_code_blocks_and_callouts():
    assert "![[ai.svg]]" in render("```\n![[ai.svg]]\n```\n")[0]
    assert "![[ai.svg]]" in render("~~~\n```\n![[ai.svg]]\n~~~\n")[0]
    assert "![warning](pixel:warning-32) **Sources disagree**" in render("> [!warning] Sources disagree\n> x")[0]
    assert "![quill](pixel:quill-32) **Note**" in render("> [!note]\n> x")[0]


def test_marks_are_pictures_that_keep_their_link(window, vault_root):
    text = "# T\n\n1 mg ⚠️ verify, 2 mg ✅ verified, `⚠️`\n\n| a |\n|---|\n| 3 ⚠️ verify |\n"
    (vault_root / "wiki/w.md").write_text(text)
    window.open_page("wiki/w.md")
    page = window.viewer.document()
    assert images(page) == [("pixel:warning-16", "verify:2"), ("pixel:check-16", ""), ("pixel:warning-16", "verify:6")]
    assert page.toPlainText().count("⚠️") == 1  # the one in code
    assert not page.resource(QTextDocument.ImageResource, QUrl("pixel:warning-16")).isNull()
    window.viewer.selectAll()
    copied = window.viewer.createMimeDataFromSelection().text()
    assert "1 mg ⚠️ verify, 2 mg ✅ verified, ⚠️" in copied and "\ufffc" not in copied
    assert (vault_root / "wiki/w.md").read_text() == text


def test_copying_a_part_takes_the_marks_of_that_part(window, vault_root):
    (vault_root / "wiki/w.md").write_text("⚠️ one\n\n✅ two")
    window.open_page("wiki/w.md")
    cursor = window.viewer.textCursor()
    cursor.movePosition(QTextCursor.End)
    cursor.movePosition(QTextCursor.StartOfBlock, QTextCursor.KeepAnchor)
    window.viewer.setTextCursor(cursor)
    assert window.viewer.createMimeDataFromSelection().text() == "✅ two"


def test_symbols_take_the_colors_of_the_theme(window, vault_root, monkeypatch):
    (vault_root / "wiki/w.md").write_text("![[heart.svg|24]] x")
    pictures = []
    for dark in (False, True):
        monkeypatch.setattr(theme, "is_dark", lambda dark=dark: dark)
        window.retheme()
        if not dark:
            window.open_page("wiki/w.md")
        pictures.append(window.viewer.document().resource(QTextDocument.ImageResource, QUrl("pixel:heart-32")).toImage())
    assert pictures[0] != pictures[1]
    monkeypatch.undo()
    theme.apply()


def test_the_editor_puts_a_symbol_at_the_cursor(editor, tmp_path):
    note = tmp_path / "n.md"
    note.write_text("ab")
    editor.open(note, None)
    editor.text.moveCursor(QTextCursor.Right)
    menu = QMenu()
    editor._fill_symbols(menu)
    sea = next(x.menu() for x in menu.actions() if x.text() == "Sea life")
    next(x for x in sea.actions() if x.text() == "Whale").trigger()
    assert editor.text.toPlainText() == "a![[assets/pixel/whale.svg|32]]b"
    assert editor.save() and note.read_text() == "a![[assets/pixel/whale.svg|32]]b"
    editor.text.undo()
    assert editor.text.toPlainText() == "ab"
    editor.text.redo()


def test_a_note_that_cannot_be_edited_takes_no_symbol(editor, tmp_path):
    (tmp_path / "n.md").write_bytes(b"\xff")
    editor.open(tmp_path / "n.md", None)
    before = editor.text.toPlainText()
    editor.insert_symbol("whale")
    assert not editor.symbol_button.isEnabled() and editor.text.toPlainText() == before


@POSIX
@pytest.mark.parametrize("code, words", [(0, "Done"), (3, "stopped")])
def test_claude_moves_while_it_works(window, vault_root, monkeypatch, tmp_path, code, words):
    program = tmp_path / "claude"
    program.write_text(f"#!/bin/sh\nsleep 0.8\necho hello\nexit {code}\n")
    program.chmod(0o755)
    monkeypatch.setattr(shutil, "which", lambda name: str(program))
    monkeypatch.setattr("tabs.claude.claude_args", lambda prompt, write: [])
    seen, show = [], window.show_claude
    monkeypatch.setattr(window, "show_claude", lambda *a, **k: (show(*a, **k), seen.append(window.claude.property("picture"))))
    window.run_claude("x", False)
    assert window.claude_state.text() == "Claude is working…" and window.steps.isActive()
    assert wait_until(lambda: window.process.state() == QProcess.NotRunning and not window.steps.isActive(), 8000)
    assert {"claude-rests", "claude-works"} == set(seen) and seen[-1] == "claude-rests"
    assert words in window.claude_state.text() and "hello" in window.output.toPlainText()
