"""The About box."""
import subprocess

import about
import argo_notes
import pytest
import segno
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QApplication, QLabel

PROJECT = '[project]\nname = "x"\nversion = "1.2.3"\nauthors = [{ name = "someone" }]\n'


@pytest.mark.parametrize(("remote", "address"), [
    ("https://github.com/a/b.git", "https://github.com/a/b"), ("git@github.com:a/b.c.git\n", "https://github.com/a/b.c"),
    ("ssh://git@github.com/a/b", "https://github.com/a/b"), ("https://me:secret@github.com/a/b", "https://github.com/a/b"),
    ("/home/me/b", ""), ("https://github.com.evil.org/a/b", ""), ("", "")])
def test_addresses(remote, address):
    assert about.web_address(remote) == address


def test_where_the_facts_come_from(tmp_path):
    (tmp_path / "pyproject.toml").write_text(PROJECT)
    assert about.facts(tmp_path) == ("1.2.3", "someone", "https://github.com/someone", False)
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    assert not about.facts(tmp_path)[3]
    subprocess.run(["git", "-C", str(tmp_path), "remote", "add", "origin", "git@github.com:someone/argo.git"], check=True)
    assert about.facts(tmp_path)[2:] == ("https://github.com/someone/argo", True)
    (tmp_path / "pyproject.toml").write_text(PROJECT + '[project.urls]\nRepository = "https://github.com/someone/other"\n')
    assert about.facts(tmp_path)[2:] == ("https://github.com/someone/other", True)


def test_the_code_is_that_of_the_address(qapp):
    text = "https://github.com/someone/argo"
    image, rows = about.qr_code(text), [list(x) for x in segno.make(text, error="m", micro=False).matrix_iter(border=4)]
    assert image.width() == image.height() == len(rows) * about.DOT
    assert all((image.pixelColor(x * about.DOT + 3, y * about.DOT + 3).value() == 0) == bool(dark)
               for y, row in enumerate(rows) for x, dark in enumerate(row))


@pytest.mark.parametrize("has", [True, False])
def test_the_button_opens_it(window, opened, monkeypatch, has):
    address = "https://github.com/someone" + "/argo" * has
    monkeypatch.setattr(about, "facts", lambda: ("1.2.3", "someone", address, has))
    shown = []
    monkeypatch.setattr(argo_notes.About, "exec", lambda box: shown.append(box))
    monkeypatch.setattr(argo_notes.About, "deleteLater", lambda box: None)
    window.about_button.click()
    [box] = shown
    text = " ".join(x.text() for x in box.findChildren(QLabel))
    assert all(x in text for x in ("Argo Notes", "1.2.3", "@someone", address)) and ("No repository" in text) == (not has)
    box.text.linkActivated.emit(address)
    assert opened == [QUrl(address).toString()]
    box.copy.click()
    assert QApplication.clipboard().text() == address
