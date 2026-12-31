"""Buttons in the pixel style."""
from look.looks import Look
from look.pixels import PixelButton, PixelChoice
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QMenu,
    QMessageBox,
    QPushButton,
    QToolButton,
)


def test_every_button_of_the_window_has_the_style(window):
    window.show()
    plain = [x.text() for x in window.findChildren(QPushButton) if not isinstance(x, PixelButton)]
    plain += [x.text() for x in window.findChildren(QToolButton) if x.isVisibleTo(window) and x.text()]
    assert not plain and all(isinstance(x, PixelChoice) for x in window.findChildren(QComboBox))


def test_the_question_box_has_it_too(window, monkeypatch):
    seen = []
    monkeypatch.setattr(QMessageBox, "exec", lambda box: seen.extend(box.buttons()) or 0)
    assert window.choose("Sure?", ["Save", "Cancel"]) == "Cancel"
    assert len(seen) == 2 and all(isinstance(x, PixelButton) for x in seen)


def test_the_label_fits(qapp):
    picture = QPixmap(16, 16)
    for text in ("OK", "Good\n37 days", "한국어 단추"):
        button = PixelButton(text)
        size = button.fontMetrics().size(0, text)
        assert button.sizeHint().width() >= size.width() + 12 and button.sizeHint().height() >= size.height() + 12
        before = button.sizeHint().width()
        button.setIcon(QIcon(picture))
        assert button.sizeHint().width() >= before + 16
        button.setMenu(QMenu(button))
        assert button.sizeHint().width() > before + 16


def test_each_state_looks_different(qapp):
    button = PixelButton("Go", "g")
    button.setCheckable(True)
    button.resize(button.sizeHint())
    looks = [button.grab().toImage()]
    button.setChecked(True)
    looks.append(button.grab().toImage())
    button.setEnabled(False)
    looks.append(button.grab().toImage())
    assert all(a != b for i, a in enumerate(looks) for b in looks[i + 1:])


def test_the_window_still_fits_a_small_screen(window):
    assert window.minimumSizeHint().width() <= 1000 and window.minimumSizeHint().height() <= 700


def test_tabs_have_one_width_and_large_bold_letters(window):
    row = window.tabs.tabBar()
    for wide, letters, free in ((1500, 15, 2), (1280, 15, 2), (1100, 15, 1), (1000, 12, 2), (1280, 15, 2)):
        window.resize(wide, 750)
        window.show()
        QApplication.processEvents()
        widths = {row.tabRect(x).width() for x in range(row.count())}
        assert len(widths) == 1 and row.font().bold() and row.font().pixelSize() == letters, wide
        assert row.tabRect(row.count() - 1).right() + free * max(widths) < window.about_button.x()  # room for more tabs
        assert max(widths) == min(row.room // (row.count() + free), row.WIDEST)  # not the width of the window before
        assert all(row.fontMetrics().horizontalAdvance(row.tabText(x)) + 15 <= row.tabRect(x).width() for x in range(row.count()))


def test_no_letter_on_a_tab_is_cut(window):
    window.resize(1100, 750)  # where there is least room beside the words
    window.show()
    window.tabs.setCurrentIndex(0)
    row = window.tabs.tabBar()

    def inked(number):
        """How many columns of the tab hold letters."""
        QApplication.processEvents()
        with_word, word = row.grab(row.tabRect(number)).toImage(), row.tabText(number)
        blank = " " * len(word)
        row.setTabText(number, blank)
        QApplication.processEvents()
        without = row.grab(row.tabRect(number)).toImage()
        row.setTabText(number, word)
        return [x for x in range(with_word.width()) if any(with_word.pixel(x, y) != without.pixel(x, y) for y in range(with_word.height()))]
    for number in range(1, row.count()):
        columns = inked(number)
        whole = row.fontMetrics().tightBoundingRect(row.tabText(number)).width()
        assert columns[-1] - columns[0] + 1 >= whole - 1, row.tabText(number)


def test_tabs_fit_with_other_letters(window):
    for look in (Look(size=28), Look(letters="smooth"), Look(letters="smooth", size=28)):
        window.set_look(look)
        window.resize(1100, 750)
        window.show()
        QApplication.processEvents()
        row = window.tabs.tabBar()
        assert len({row.tabRect(x).width() for x in range(row.count())}) == 1
        assert row.tabRect(row.count() - 1).right() < window.about_button.x()
