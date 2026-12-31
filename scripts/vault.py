"""Shared helpers for reading the vault (stdlib only)."""
import functools
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIELDS = {"ai": "AI", "humanities": "Humanities", "medicine": "Medicine", "navigation": "Navigation"}
# Tags whose pages go stale after six months; everything else after two years.
FAST = ("field/ai", "field/medicine", "field/navigation", "topic/law")
PATIENT = re.compile(
    r"\b(?:MRN|NHS\s+(?:number|no\.?)|medical\s+record\s+(?:number|no\.?))\s*[:#]\s*\d[\d -]{4,}"
    r"|\b(?:DOB|date\s+of\s+birth)\s*:\s*\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}"
    r"|(?:환자|병록|차트)\s*(?:등록)?\s*번호\s*[:：]?\s*\d[\d -]{4,}"
    r"|생년월일\s*[:：]?\s*\d{2,4}\s*[년/.-]\s*\d{1,2}\s*[월/.-]\s*\d{1,2}"
    r"|(?<!\d)\d{2}[01]\d[0-3]\d\s*-\s*[1-8]\d{6}(?!\d)", re.IGNORECASE)


# On Windows, a helper program must not open a black window, and output is UTF-8 also where the system uses another code.
QUIET = {"creationflags": subprocess.CREATE_NO_WINDOW} if sys.platform == "win32" else {}
if sys.platform == "win32":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")


def read(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def frontmatter(text):
    """Return (fields, body, number of lines before the body). Flat key: value only."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return {}, text, 0
    fields = {}
    for line in match[1].splitlines():
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip().strip('"')
    return fields, text[match.end():], match[0].count("\n")


def pages(root):
    """Wiki pages, excluding source records, index and log."""
    return sorted(p for p in (Path(root) / "wiki").glob("*.md") if p.stem not in ("index", "log"))


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@functools.lru_cache
def pdf_pages(path):
    out = subprocess.run(["pdfinfo", str(path)], capture_output=True, text=True, errors="replace", check=False, **QUIET).stdout
    match = re.search(r"Pages:\s+(\d+)", out)
    return int(match[1]) if match else 0
