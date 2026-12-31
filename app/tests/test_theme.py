"""The colors after Rosé Pine, by the system's setting."""
import pytest
from look import theme
from PySide6.QtGui import QColor, QTextDocument, QTextTable


def color_of(document, words):
    return document.find(words).charFormat().foreground().color()


def test_the_window_follows_the_system(window, vault_root, system):
    system(False)
    (vault_root / "wiki/w.md").write_text("# Title\n\ntext [link](https://example.org)\n")
    window.open_page("wiki/w.md")
    page, mascot = window.viewer.document(), window.mascot.pixmap().toImage()
    for dark, names in ((True, theme.MOON), (False, theme.DAWN)):
        system(dark)  # nothing else is called: the signal does it
        assert window.palette().window().color() == QColor(names["base"])
        assert color_of(page, "Title") == QColor(names["love"])
        assert color_of(page, "link") == QColor(names["foam" if dark else "pine"])
        assert (window.mascot.pixmap().toImage() != mascot) == dark
    assert window.page == vault_root / "wiki/w.md"


def test_changing_the_theme_changes_no_note(window, vault_root, system):
    system(False)
    note = vault_root / "notes/n.md"
    note.write_text("# N\n\ntext")
    window.edit(note)
    system(True)
    assert not window.editor.touched and window.editor.text.toPlainText() == "# N\n\ntext"
    assert note.read_text() == "# N\n\ntext" and window.editor.isVisibleTo(window)


@pytest.mark.parametrize("dark", [False, True])
def test_text_can_be_read(dark):
    ink = theme.colors(dark)
    for paper in ("base", "surface", "overlay"):
        assert theme.contrast(ink["text"], ink[paper]) >= 4.5
    assert theme.contrast(ink["answer"], ink["surface"]) >= 4.5
    for name in ("r", "y", "g", "b", "a"):  # large or bold letters on a button, and "not verified"
        assert max(theme.contrast(ink[x], ink[name]) for x in ("dark", "light")) >= 3.9
    assert theme.contrast(ink["r"], ink["surface"]) >= 3.9


def test_contrast_is_that_of_wcag():
    assert theme.contrast(QColor("black"), QColor("white")) == pytest.approx(21)
    assert theme.contrast(QColor("#777"), QColor("white")) == pytest.approx(4.48, abs=0.01)


def test_a_page_keeps_its_text_and_links(qapp):
    page = QTextDocument()
    page.setMarkdown("# [0:01](https://a.b)\n\n> quote\n\n- one\n- two\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n```\ncode\n```\n")
    before = page.toPlainText()
    for links in (False, True, True):
        theme.dress(page, links)
    assert page.toPlainText() == before and page.find("0:01").charFormat().anchorHref() == "https://a.b"
    assert any(isinstance(x, QTextTable) for x in page.rootFrame().childFrames())


def test_every_picture_of_the_style_sheet_is_there(qapp):
    for path in {x.split('"')[0] for x in theme.style_sheet().split('url("')[1:]}:
        assert theme.Path(path).is_file()
