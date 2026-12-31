"""Reading scanned PDFs, and summarizing PDFs into the Library."""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

import ingest
import ocr
import pytest
import vault
from conftest import REPO, wait_until
from PySide6.QtCore import QProcess, QRect, QSizeF, Qt
from PySide6.QtGui import QFont, QImage, QPageSize, QPainter, QPdfWriter

ENGLISH = "Blood pressure targets\nBelow 140/90 mmHg for adults under 80.\nThis page is only a picture of a printed sheet."
KOREAN = "인공지능 강의 노트\n변수는 값을 저장하는 이름입니다.\n오늘은 파이썬을 배웁니다."

# Pages drawn once, so that each system reads the same picture. Made anew with KEEP_SCANS=1, after deleting them.
SCANS = Path(__file__).parent / "scans"
WHICH = shutil.which  # the window of the tests has another


@pytest.fixture
def pdf(qapp, tmp_path):
    """make(name, pages): each page is ("scan" or "text", words)."""
    def make(name, *pages):
        path = tmp_path / name
        writer = QPdfWriter(str(path))
        writer.setPageSize(QPageSize(QSizeF(210, 297), QPageSize.Millimeter))
        writer.setResolution(200)
        painter = QPainter(writer)
        for number, (kind, words) in enumerate(pages):
            if number:
                writer.newPage()
            place, font = QRect(100, 100, 1300, 1900), QFont("Noto Sans CJK KR")
            font.setPixelSize(40)
            font.setHintingPreference(QFont.PreferDefaultHinting)  # not that of the pixel letters
            kept = SCANS / f"{hashlib.sha256(words.encode()).hexdigest()[:12]}.png"
            if kind == "scan" and kept.exists():
                painter.drawImage(0, 0, QImage(str(kept)))
            elif kind == "scan":
                picture = QImage(1500, 2100, QImage.Format_Grayscale8)
                picture.fill(Qt.white)
                pen = QPainter(picture)
                pen.setFont(font)
                pen.drawText(place, Qt.TextWordWrap, words)
                pen.end()
                if os.environ.get("KEEP_SCANS"):
                    picture.save(str(kept))
                painter.drawImage(0, 0, picture)
            else:
                painter.setFont(font)
                painter.drawText(place, Qt.TextWordWrap, words)
        painter.end()
        return path
    return make


@pytest.fixture
def claude(monkeypatch, tmp_path, vault_root):
    """A stand-in for Claude that writes the page it is asked for."""
    commands = vault_root / ".claude/commands"
    commands.mkdir(parents=True)
    (commands / "summarize.md").write_text("Summarize $ARGUMENTS")
    (vault_root / "wiki/sources").mkdir(exist_ok=True)
    program = tmp_path / "claude.py"
    program.write_text('import pathlib, sys\nname = sys.argv[1].split("raw/")[1].split(".")[0]\n'
                       'pathlib.Path(f"wiki/summary-{name}.md").write_text(f"# Summary of {name}\\n")\nprint("ok")\n')
    monkeypatch.setattr(shutil, "which", lambda name: sys.executable if name.startswith("claude") else WHICH(name))
    monkeypatch.setattr("tabs.claude.claude_args", lambda prompt, write: [str(program), prompt])


def finished(window):
    return wait_until(lambda: not window.reads() and not window.claude_works()
                      and (window.process is None or window.process.state() == QProcess.NotRunning), 40000)


def test_only_scanned_pages_are_read_by_ocr(pdf):
    path, seen = pdf("a.pdf", ("text", "A page with letters. " * 9), ("scan", ENGLISH), ("scan", KOREAN)), []
    assert ocr.pages(path)[1] == [1, 2]
    pages = ocr.pdf_text(path, lambda *x: seen.append(x)).split("\f")
    assert len(pages) == 4 and pages[3] == "" and seen == [(0, 2), (1, 2), (2, 2)]
    assert ocr.MARK not in pages[0] and pages[1].startswith(ocr.MARK) and pages[2].startswith(ocr.MARK)
    assert "Below 140/90 mmHg for adults under 80" in pages[1]
    assert "변수는 값을 저장하는 이름입니다" in pages[2] and "파이썬을" in pages[2]


def test_a_full_korean_page(pdf):
    words = ("고혈압은 진료실 혈압이 140/90 이상일 때 의심한다. 가정 혈압과 활동 혈압을 함께 확인하고, 80세 미만에서는 목표를 "
             "더 낮게 둔다. 항해사는 안전한 속력을 유지하고 적절한 경계를 계속해야 한다. 역사는 자료를 비교하며 해석한다. ") * 5
    text = ocr.read_page(pdf("k.pdf", ("scan", words)), 1)
    wanted = words.split()
    assert sum(min(wanted.count(x), text.split().count(x)) for x in set(wanted)) / len(wanted) > 0.95
    assert text.count("140/90") == 5


def test_a_page_in_korean_and_english(pdf):
    words = "Python 3.12에서 변수를 사용한다. The learning rate is 0.001 here. 정확도는 76.1%이다. " * 4
    text = ocr.read_page(pdf("m.pdf", ("scan", words)), 1)
    assert "사용한다" in text and "learning rate is 0.001 here" in text and "76.1%" in text


def test_a_font_that_nobody_can_read_needs_ocr():
    assert ocr.broken("\ue001\ue002\ue003" * 20) and not ocr.broken("가나다 abc 123 " * 20) and not ocr.broken("")


@pytest.mark.skipif(not (REPO / "raw/vaswani-2017-attention.pdf").exists(), reason="the sources are not in the public copy")
def test_every_stored_pdf_reads_as_before():
    path = REPO / "raw/vaswani-2017-attention.pdf"
    plain = subprocess.run(["pdftotext", "-layout", path, "-"], capture_output=True, text=True, check=True).stdout
    assert ocr.pdf_text(path) == plain


def test_a_damaged_pdf_is_refused(tmp_path):
    (tmp_path / "x.pdf").write_bytes(b"%PDF-1.4 nothing")
    with pytest.raises(ValueError, match="damaged"):
        ocr.pdf_text(tmp_path / "x.pdf")


@pytest.mark.parametrize("text, found", [
    ("환자번호: 12345678", True), ("생년월일 1970년 1월 2일", True), ("900101-1234567", True), ("MRN: 1234567", True),
    ("환자 번호를 적지 않는다", False), ("전화 02-1234-5678", False), ("2026-12-30", False), ("등록번호 제 10-12345", False),
])
def test_patient_data_in_korean(text, found):
    assert bool(vault.PATIENT.search(text)) == found


def test_a_scan_becomes_a_page_in_the_library(window, vault_root, pdf, claude):
    path = pdf("My scan.pdf", ("scan", ENGLISH), ("scan", KOREAN))
    window.source.setText(str(path))
    window.title.setText("My scan")
    window.summarize_source()
    assert window.reads() and not window.stop_reading.isHidden() and not window.add_button.isEnabled()
    assert finished(window)
    assert window.page == vault_root / "wiki/summary-my-scan.md" and window.tabs.currentIndex() == 0
    assert (vault_root / "raw/my-scan.pdf").read_bytes() == path.read_bytes()
    text = (vault_root / "text/my-scan.md").read_text()
    assert "## PDF page 1" in text and "## PDF page 2" in text and "## PDF page 3" not in text
    assert "140/90" in text and ocr.MARK in text
    assert window.stop_reading.isHidden() and window.add_button.isEnabled()
    # Again: it is not stored twice
    window.source.setText(str(path))
    window.title.setText("Another name")
    window.summarize_source()
    assert finished(window) and len(list((vault_root / "raw").iterdir())) == 1


def test_a_korean_title_gets_a_short_name(window, vault_root, pdf, claude):
    path = pdf("강의 2.pdf", ("text", "A page with letters. " * 9))
    window.source.setText(str(path))
    window.summarize_source()
    assert finished(window)
    name = f"source-2-{hashlib.sha256(path.read_bytes()).hexdigest()[:8]}"
    assert (vault_root / f"raw/{name}.pdf").is_file()
    assert vault.frontmatter((vault_root / f"wiki/sources/{name}.md").read_text())[0]["title"] == "강의 2"


def test_a_scan_with_patient_data_is_neither_stored_nor_sent(window, vault_root, pdf, claude):
    window.source.setText(str(pdf("case.pdf", ("scan", "Ward list\nMRN: 1234567\nDOB: 01/02/1970"))))
    window.summarize_source()
    assert finished(window) and "patient data" in window.added.text()
    assert not list((vault_root / "raw").iterdir()) and not list((vault_root / "text").iterdir())
    assert window.process is None


def test_reading_can_be_stopped(window, vault_root, pdf, claude):
    window.source.setText(str(pdf("long.pdf", *[("scan", ENGLISH)] * 12)))
    window.summarize_source()
    assert wait_until(lambda: " of 12" in window.added.text(), 30000), (window.added.text(), window.said)
    window.stop_reader()
    assert finished(window) and window.added.text() == "Not added: stopped"
    assert not list((vault_root / "raw").iterdir()) and window.process is None and window.add_button.isEnabled()


def test_other_files_are_not_summarized_here(window):
    window.source.setText("/etc/hostname")
    window.summarize_source()
    assert "Choose a PDF" in window.added.text() and not window.reads()


def test_the_script_reads_a_scan(vault_root, pdf):
    done = subprocess.run([sys.executable, ingest.__file__, pdf("s.pdf", ("scan", ENGLISH)), "--slug", "scan", "--title",
                           "Scan", "--root", vault_root], capture_output=True, text=True, check=False)
    assert done.returncode == 0 and "page 1 of 1" in done.stderr
    assert "140/90" in (vault_root / "text/scan.md").read_text()
