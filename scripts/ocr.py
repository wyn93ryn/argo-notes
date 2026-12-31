"""Read the text of a PDF, also from pages that are only pictures. Everything stays on this computer.

Usage: uv run scripts/ocr.py FILE.pdf
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import vault

LANGUAGES = vault.ROOT / "assets/ocr"
MARK = "Read by OCR: check numbers against the PDF page."
SIDE = 3500  # dots for the longer side of a page: about 300 an inch for A4
os.environ.setdefault("OMP_THREAD_LIMIT", "1")  # two pages at a time are quicker than one with more threads
FEW = 50  # a page with a picture and fewer letters than this may be a scan


# How to get poppler, which reads PDFs
GET = {"darwin": "brew install poppler", "win32": "winget install oschwartz10612.Poppler"}.get(sys.platform, "sudo apt install poppler-utils")


def run(*command):
    if not shutil.which(command[0]):
        raise RuntimeError(f"{command[0]} is missing: {GET}")
    done = subprocess.run(command, capture_output=True, check=False, **vault.QUIET)
    if done.returncode:
        problem = done.stderr.decode(errors="replace")
        if "password" in problem.lower():
            raise ValueError("the PDF is locked with a password")
        raise ValueError("the PDF is damaged or cannot be read")
    return done.stdout


def letters(text):
    return len(re.findall(r"[^\W_]", text))


def broken(text):
    """Whether the letters are only codes of a font that nobody can read."""
    bad = len(re.findall(r"[\ufffd\ue000-\uf8ff\x00-\x08\x0e-\x1f]", text))
    return bad > 20 and bad > 0.2 * letters(text)


def pages(path):
    """(the text of each page, the numbers from 0 of those that need OCR)"""
    texts = run("pdftotext", "-layout", str(path), "-").decode(errors="replace").split("\f")[:-1]
    listed = run("pdfimages", "-list", str(path)).decode(errors="replace").splitlines()[2:]
    pictures = {int(line.split()[0]) for line in listed if line.split()}
    return texts, [i for i, text in enumerate(texts)
                   if broken(text) or (letters(text) < FEW and i + 1 in pictures)]


def read_page(path, number):
    """The text in the picture of one page, counted from 1."""
    import tesserocr
    picture = run("pdftoppm", "-gray", "-scale-to", str(SIDE), "-f", str(number), "-l", str(number), str(path))
    head = re.match(rb"P5\s+(\d+)\s+(\d+)\s+255\s", picture)
    if not head:
        raise ValueError(f"page {number} of the PDF cannot be drawn")
    wide, high = int(head[1]), int(head[2])
    names = sorted((x.stem for x in LANGUAGES.glob("*.traineddata")), key=lambda x: (x != "eng", x))

    def recognized(languages, layout, spaces="0"):
        """(how sure it is, the text)"""
        with tesserocr.PyTessBaseAPI(path=str(LANGUAGES), lang="+".join(languages), psm=layout) as engine:
            engine.SetVariable("preserve_interword_spaces", spaces)
            engine.SetImageBytes(picture[head.end():], wide, high, 1, wide)
            engine.SetSourceResolution(300)
            text = engine.GetUTF8Text().strip()
            return engine.MeanTextConf(), text

    def surest(*found):
        most = max(letters(text) for _, text in found)
        return max(x for x in found if letters(x[1]) >= most / 2)
    columns, block = tesserocr.PSM.AUTO, tesserocr.PSM.SINGLE_BLOCK
    best = recognized(names, columns)
    # Columns are not found on a page with little text
    layouts = (columns,) if letters(best[1]) >= 200 else (columns, block)
    if len(layouts) > 1:
        best = surest(best, recognized(names, block))
    if "kor" in names and len(re.findall("[가-힣]", best[1])) > 0.2 * letters(best[1]):
        # Alone it reads Korean best, with English a mixed page; spaces = "1" keeps the syllables of a word together
        best = surest(*(recognized(x, layout, "1") for x in (["kor"], ["kor", "eng"]) for layout in layouts))
    return best[1]


def pdf_text(path, scans=print):
    """The text of a PDF with a form feed after each page, as from pdftotext.

    scans(done, all) is called before and after each page that is read by OCR.
    """
    texts, scanned = pages(path)
    if scanned:
        scans(0, len(scanned))
        workers = ThreadPoolExecutor(2)
        try:
            waiting = [(i, workers.submit(read_page, path, i + 1)) for i in scanned]
            for done, (i, page) in enumerate(waiting, 1):
                text = page.result()
                if letters(text) > letters(texts[i]) or broken(texts[i]):
                    texts[i] = f"{MARK}\n\n{text}\n"
                scans(done, len(scanned))
        finally:
            workers.shutdown(cancel_futures=True)  # when stopped, no page more
    return "".join(f"{text}\f" for text in texts)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    try:
        print(pdf_text(Path(sys.argv[1]), lambda done, of: print(f"page {done} of {of}", file=sys.stderr)))
    except (ValueError, OSError, RuntimeError) as error:
        sys.exit(f"cannot read it: {error}")


if __name__ == "__main__":
    main()
