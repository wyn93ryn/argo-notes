"""The letters of the pixel look: sharp everywhere, at every size."""
from dataclasses import replace

import pytest
from look import looks, theme
from look.looks import Look
from notebook.live import LiveText
from PySide6.QtCore import QPoint
from PySide6.QtGui import (
    QFont,
    QFontInfo,
    QFontMetrics,
    QImage,
    QPainter,
    QRawFont,
    QTextFormat,
)
from PySide6.QtWidgets import QWidget
from test_settings import choose

PAGE = "# Title 제목\n\n## Part\n\ntext **bold** *slanted* `code` [link](https://example.org)\n\n```\nx = 1\n```\n"


pytestmark = pytest.mark.usefixtures("first_look")


def pieces(document):
    """(text, its format, its font) for all parts of a page."""
    block = document.begin()
    while block.isValid():
        for piece in theme._pieces(block):
            if piece.text().strip():
                yield piece.text(), piece.charFormat(), piece.charFormat().font()
        block = block.next()


def sharp(font):
    sizes = looks.PIXEL | looks.PIXEL_CODE
    return font.styleStrategy() == QFont.NoAntialias and font.pixelSize() in sizes and font.families()[0] in {looks.PIXEL.get(font.pixelSize(), ("",))[0],
                                                              looks.PIXEL_CODE.get(font.pixelSize(), ("",))[0]}


def drawn(font, letter):
    picture = QImage(80, 80, QImage.Format_Mono)
    picture.fill(1)
    painter = QPainter(picture)
    painter.setFont(font)
    painter.drawText(QPoint(4, 60), letter)
    painter.end()
    return picture


def test_every_size_is_one_the_letters_are_drawn_for(qapp):
    assert {"Galmuri9", "Galmuri11", "Galmuri14", "GalmuriMono11"} <= looks.pixel_fonts()
    for size in looks.SIZES:
        theme.apply(Look(size=size))
        for font in (theme.text_font(), theme.text_font(22, True), theme.text_font(code=True), theme.label_font(), theme.label_font(True)):
            assert sharp(font) and QFontInfo(font).family() == font.families()[0]
            for letter in "Ag한글":  # whole pixels, so that a stroke is as wide wherever it stands
                assert QRawFont.fromFont(font).advancesForGlyphIndexes(QRawFont.fromFont(font).glyphIndexesForString(letter))[0].x() % 1 == 0


def test_a_larger_choice_is_never_smaller(qapp):
    for bold in (False, True):
        sizes = [looks.pixel_font(size, bold)[1] for size in range(8, 45)]
        assert sizes == sorted(sizes)
    assert looks.pixel_font(20, True)[1] != 20  # there the letters would run together


@pytest.mark.parametrize("bold", [False, True])
@pytest.mark.parametrize("name,size", [("Galmuri9", 10), ("Galmuri11", 12), ("Galmuri14", 15), ("GalmuriMono11", 12)])
def test_letters_are_drawn_dot_by_dot(qapp, name, size, bold):
    looks.pixel_fonts()
    font = QFont(name)
    font.setPixelSize(size)
    font.setBold(bold)
    font.setStyleStrategy(QFont.NoAntialias)
    font.setHintingPreference(QFont.PreferFullHinting)
    assert QRawFont.fromFont(font).weight() == (700 if bold else 400)  # a real bold, not one made up
    plain = QFont(font)
    plain.setHintingPreference(QFont.PreferNoHinting)
    for letter in "Agw08한글굵게학습핵심뷁":
        assert drawn(font, letter) == drawn(plain, letter), letter


def test_pages_have_pixel_letters_and_go_back(window, vault_root):
    (vault_root / "wiki/w.md").write_text(PAGE)
    window.open_page("wiki/w.md")
    found = {text: font for text, look, font in pieces(window.viewer.document())}
    assert all(sharp(font) for font in found.values())
    assert not any(look.hasProperty(QTextFormat.FontSizeAdjustment) for _, look, _ in pieces(window.viewer.document()))
    assert found["Title 제목"].pixelSize() == 24 and found["Title 제목"].bold() and found["code"].families()[0] == found["x = 1"].families()[0] == "GalmuriMono11"
    assert found["slanted"].italic() and found["bold"].bold()
    choose(window, "size", 20)
    again = {text: font for text, _, font in pieces(window.viewer.document())}
    assert all(sharp(font) for font in again.values()) and again["Title 제목"].pixelSize() > 24
    choose(window, "font", "DejaVu Serif")
    choose(window, "size", 14)
    choose(window, "letters", "smooth")
    smooth = {text: font for text, _, font in pieces(window.viewer.document())}
    assert not any("Galmuri" in name for font in smooth.values() for name in font.families())
    assert smooth["Title 제목"].pixelSize() == 22 and smooth["Title 제목"].family() == "DejaVu Serif" and smooth["code"].pixelSize() == 14


def test_the_font_is_chosen_for_smooth_letters(window):
    assert not window.choices["font"].isEnabled() and "Smooth" in window.choices["font"].toolTip()
    choose(window, "letters", "smooth")
    assert window.choices["font"].isEnabled() and not window.choices["font"].toolTip()
    assert not any("Galmuri" in x for x in looks.families())


def test_all_widgets_have_them(window):
    for size in (14, 28):
        window.set_look(replace(Look(), size=size))
        wrong = [x for x in window.findChildren(QWidget) if not sharp(x.font())]
        assert not wrong, [(x, x.font().families(), x.font().pixelSize()) for x in wrong[:5]]


def test_code_has_letters_of_one_width(qapp):
    editor = LiveText()
    editor.set_code(True)
    assert sharp(editor.font()) and len({QFontMetrics(editor.font()).horizontalAdvance(x) for x in "ilMW0"}) == 1
    editor.deleteLater()


def test_without_the_files_the_chosen_font_is_used(qapp, monkeypatch):
    monkeypatch.setattr(theme, "pixel_fonts", set)
    font = theme.text_font()
    assert font.family() == (looks.Look().font or looks.system_font()) and font.pixelSize() == 14 and font.styleStrategy() == QFont.NoAntialias


def test_signs_in_the_report_are_pictures_of_ours(window, vault_root):
    window.show_report({"errors": [], "warnings": [{"code": "unverified", "file": "wiki/a.md", "line": 3, "message": "5 mg ⚠️ verify"}]})
    text = window.report.toPlainText()
    assert "[warning] unverified  wiki/a.md:3" in text and "⚠" not in text and "\ufffc verify" in text
