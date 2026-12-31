"""The finer pictures and the sea behind the head of the Library."""
import hd_art
import pytest
from look import scene, theme


def test_the_finer_pictures_are_those_that_the_script_makes():
    pictures = hd_art.pictures()
    folder = theme.ROOT / "assets/hd"
    assert {x.stem for x in folder.iterdir()} == set(pictures)
    for name, numbers in pictures.items():
        assert (folder / f"{name}.png").read_bytes() == hd_art.png(numbers), name


def test_every_figure_keeps_to_the_same_rules():
    tones = {hd_art.index(x, n) for x in hd_art.LETTERS for n in (hd_art.SHADE, hd_art.FLAT, hd_art.LIGHT_DOT)}
    face = {hd_art.index("k", 0), hd_art.index("r", 4)}  # eyes and blush
    for name, rows in hd_art.pictures().items():
        large = name in ("mascot", "claude-rests", "claude-works")
        used = {x for row in rows for x in row} - {0}
        assert len(rows) == len(rows[0]) == (32 if large else 16), name
        assert used <= tones | (face if large else set()) and hd_art.index("k", hd_art.FLAT) in used, name


@pytest.mark.parametrize("name, size", [("mascot", 128), ("claude-rests", 128), ("heart", 32), ("whale", 48)])
def test_dots_are_whole(qapp, name, size):
    shown = theme.icon(theme.ROOT / f"assets/pixel/{name}.svg").pixmap(size, size).toImage()
    dot = size // (32 if size == 128 else 16)
    assert shown.width() == size
    assert all(shown.pixel(x, y) == shown.pixel(x // dot * dot, y // dot * dot) for x in range(size) for y in range(size))


@pytest.mark.parametrize("dark", [False, True])
def test_a_symbol_takes_the_colors_of_the_theme(qapp, monkeypatch, dark):
    monkeypatch.setattr(theme, "is_dark", lambda: dark)
    theme.apply()
    image = theme.icon(theme.ROOT / "assets/pixel/heart.svg").pixmap(48, 48).toImage()
    seen = {image.pixelColor(x, y).name() for x in range(48) for y in range(48)}
    assert (theme.MOON if dark else theme.DAWN)["love"] in seen
    monkeypatch.undo()
    theme.apply()


@pytest.mark.parametrize("dark", [False, True])
@pytest.mark.parametrize("width", [982, 1900])
def test_the_text_on_the_sea_can_be_read(qapp, monkeypatch, dark, width):
    monkeypatch.setattr(theme, "is_dark", lambda: dark)
    theme.apply()
    view = scene.paint(width, 140, dark)
    behind = [view.pixelColor(x, y) for x in range(160, 460, 2) for y in range(30, 66, 2)]
    good = sum(theme.contrast(theme.INK["text"], color) >= 4.5 for color in behind)
    assert good / len(behind) > 0.97  # a star may be as light as a letter
    monkeypatch.undo()
    theme.apply()


@pytest.mark.parametrize("size", [(1, 1), (30, 20), (400, 60), (3840, 200)])
def test_the_sea_fits_any_size(qapp, size):
    view = scene.paint(*size, dark=True)
    assert (view.width(), view.height()) == size
