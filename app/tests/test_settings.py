"""The Settings tab: theme, light or dark, font, size and style."""
import json
from dataclasses import replace

import argo_notes
import pytest
from look import looks, theme
from look.looks import Look
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication

pytestmark = pytest.mark.usefixtures("first_look")


def choose(window, name, value):
    """As a click in the list does."""
    widget = window.choices[name]
    widget.setCurrentIndex(widget.findData(value))
    widget.activated.emit(widget.currentIndex())


def base():
    return QApplication.palette().window().color()


def test_a_choice_shows_at_once_and_is_kept(window, vault_root):
    (vault_root / "wiki/w.md").write_text("# Title\n\ntext\n")
    window.open_page("wiki/w.md")
    for name, value in (("theme", "gruvbox"), ("shade", "dark"), ("font", "DejaVu Serif"), ("size", 20),
                        ("style", "bold-italic"), ("letters", "smooth")):
        choose(window, name, value)
    assert base() == QColor(looks.GRUVBOX_DARK["base"])
    for viewer in (window.viewer, window.note_view, window.sample):
        font = viewer.document().defaultFont()
        assert (font.family(), font.pixelSize(), font.bold(), font.italic()) == ("DejaVu Serif", 20, True, True)
        assert font.styleStrategy() == font.StyleStrategy.PreferAntialias
    assert window.viewer.document().find("Title").charFormat().foreground().color() == QColor(looks.GRUVBOX_DARK["love"])
    assert window.editor.text.font().pixelSize() == round(15 * 20 / 14)
    assert window.send_button.font().family() == "DejaVu Serif" and window.send_button.font().pixelSize() == 16
    assert window.summary.font().family() == "DejaVu Serif"
    other = argo_notes.Window()
    assert theme.look == Look("gruvbox", "dark", "DejaVu Serif", 20, "bold-italic", "smooth")
    assert other.choices["size"].currentText() == "20"
    other.close()
    other.deleteLater()


@pytest.mark.parametrize("name", looks.THEMES)
def test_every_theme_follows_the_system(window, system, name):
    system(False)
    choose(window, "theme", name)
    for dark in (True, False):
        system(dark)
        assert base() == QColor(looks.THEMES[name][1 + dark]["base"])


def test_light_and_dark_can_be_fixed(window, system):
    system(False)
    choose(window, "shade", "dark")
    assert base() == QColor(looks.MOON["base"])
    system(True)
    choose(window, "shade", "light")
    assert base() == QColor(looks.DAWN["base"])
    choose(window, "shade", "system")
    assert base() == QColor(looks.MOON["base"])


@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("name,accent", [(x, None) for x in looks.THEMES] + [
    ("system", x) for x in ("#e95420", "#308cc6", "#f5c211", "#ffffff", "#000000", "#77216f")])
def test_text_can_be_read(name, accent, dark):
    ink = theme.colors(dark, name, accent and QColor(accent))
    for paper in ("base", "surface", "overlay"):
        assert theme.contrast(ink["text"], ink[paper]) >= 4.5, paper
    assert theme.contrast(ink["answer"], ink["surface"]) >= 4.5
    for letter in "rygba":  # letters on a button
        assert max(theme.contrast(ink[x], ink[letter]) for x in ("dark", "light")) >= 3.9, letter
    assert theme.contrast(ink["r"], ink["surface"]) >= 3.9


def test_what_cannot_be_is_as_at_first(qapp):
    odd = {"theme": "gone", "shade": 3, "font": "No Such Font", "size": 9000, "style": None, "letters": [], "more": 1}
    assert Look.read(odd) == Look.read({}) == Look()
    assert Look.read({"size": True}) == Look() and Look.read({"font": ""}).font == ""


def test_broken_settings_do_not_stop_argo(window):
    for kept in ("{", "[]", json.dumps({"size": "big"})):
        window.settings.setValue("look", kept)
        assert Look.read(window.remembered("look")) == Look()


def test_the_first_look_comes_back(window):
    choose(window, "size", 28)
    window.set_look(Look())
    assert window.choices["size"].currentData() == 14 and window.viewer.font().pixelSize() == 12  # as large as 14 of others


def test_no_note_is_changed(window, vault_root):
    note = vault_root / "notes/n.md"
    note.write_text("# N\n\n*text* and **more**")
    window.edit(note)
    for look in (Look("catppuccin", "dark", "", 22, "italic", "smooth"), Look()):
        window.set_look(look)
        assert not window.editor.touched and note.read_text() == "# N\n\n*text* and **more**"


def test_the_window_fits_a_small_screen_with_the_largest_letters(window):
    window.set_look(replace(Look(), size=28))
    size = window.minimumSizeHint()
    assert size.width() <= 1000 and size.height() <= 700


def test_the_list_of_fonts(qapp):
    found = looks.families()
    assert "DejaVu Sans" in found and "Noto Color Emoji" not in found and len(found) == len(set(found))
