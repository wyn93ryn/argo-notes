"""Store a source in raw/ and record it. Writing wiki pages is /ingest (Claude).

Usage: uv run scripts/ingest.py FILE_OR_URL --slug s --title t [--published d] [--url u] [--field f]
"""
import argparse
import html
import re
import signal
import sys
import tempfile
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from html.parser import HTMLParser
from pathlib import Path

import ocr
import vault

LIMIT = 50 * 1024 * 1024
FILE_LIMIT = 300 * 1024 * 1024  # scans are large


class Scanned(ValueError):
    """Pages must be read by OCR, which takes a while."""


class Headings(HTMLParser):
    """Readable Markdown from HTML, keeping headings so claims can cite a section."""

    def __init__(self):
        super().__init__()
        self.out, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "nav", "footer"):
            self.skip += 1
        elif re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag in ("p", "li", "tr", "br", "div"):
            self.out.append("\n\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "nav", "footer"):
            self.skip -= 1
        elif re.fullmatch(r"h[1-6]", tag):
            self.out.append("\n\n")

    def handle_data(self, data):
        if not self.skip:
            self.out.append(re.sub(r"\s+", " ", data))


def readable(data, suffix, scans=None):
    """Text of a source, or None if the type cannot be read. scans: as for ocr.pdf_text; None: raise Scanned."""
    if suffix in (".md", ".txt"):
        return data.decode("utf-8", errors="replace")
    if suffix == ".pdf":
        with tempfile.TemporaryDirectory() as folder:  # Windows lets no other program read a file that is open here
            path = Path(folder) / "x.pdf"
            path.write_bytes(data)
            if scans is None and ocr.pages(path)[1]:
                raise Scanned("some pages are pictures and must be read by OCR")
            return ocr.pdf_text(path, scans)
    if suffix in (".html", ".htm"):
        parser = Headings()
        parser.feed(data.decode("utf-8", errors="replace"))
        return re.sub(r"\n\s*\n+", "\n\n", "".join(parser.out)).strip() + "\n"
    if suffix == ".xml":
        return " ".join(ET.fromstring(data).itertext())
    return None


def fetch(source):
    """Return (bytes, suffix) for a local file or an http(s) address."""
    if re.match(r"https?://", source):
        request = urllib.request.Request(source, headers={"User-Agent": "argo-notes-ingest"})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = response.read(LIMIT + 1)
            kind = response.headers.get_content_type()
        suffix = ".pdf" if data.startswith(b"%PDF") else {"text/html": ".html"}.get(kind, ".txt")
    else:
        path = Path(source).expanduser()
        if path.stat().st_size > FILE_LIMIT:
            raise ValueError("source is larger than 300 MB")
        data, suffix = path.read_bytes(), path.suffix.lower() or ".txt"
        return data, suffix
    if len(data) > LIMIT:
        raise ValueError("source is larger than 50 MB")
    return data, suffix


def web_title(address):
    """The <title> of a web page, or "" if it has none."""
    data, suffix = fetch(address)
    match = re.search(r"<title[^>]*>(.*?)</title>", data.decode("utf-8", errors="replace"),
                      re.IGNORECASE | re.DOTALL) if suffix == ".html" else None
    return " ".join(html.unescape(match[1]).split()) if match else ""


def stored(address, root=vault.ROOT):
    """The raw/ file already recorded for a web address, or None."""
    for record in sorted((Path(root) / "wiki/sources").glob("*.md")):
        fields = vault.frontmatter(vault.read(record))[0]
        if fields.get("url") == address:
            return Path(root) / fields["file"]
    return None


def same(path, root=vault.ROOT):
    """The raw/ file already recorded with the same content as this file, or None."""
    digest = vault.sha256(Path(path).expanduser())
    for record in sorted((Path(root) / "wiki/sources").glob("*.md")):
        fields = vault.frontmatter(vault.read(record))[0]
        if fields.get("sha256") == digest and (Path(root) / fields["file"]).is_file():
            return Path(root) / fields["file"]
    return None


def shown(root, record, field):
    """List a stored source in this field of the Library. False if it is in one already."""
    path = Path(root) / record
    text = vault.read(path)
    if "field/" in vault.frontmatter(text)[0].get("tags", ""):
        return False
    path.write_text(text.replace("type: source\n", f"type: source\ntags: [field/{field}]\n", 1), encoding="utf-8", newline="\n")
    return True


def together(root, slugs):
    """Link the records of sources that were added together."""
    records = {x: Path(root) / f"wiki/sources/{x}.md" for x in slugs}
    titles = {x: vault.frontmatter(vault.read(path))[0].get("title", x).translate({91: "(", 93: ")", 124: " "}) for x, path in records.items()}
    for slug, path in records.items():
        if others := [f"[[{x}|{titles[x]}]]" for x in slugs if x != slug]:
            with path.open("a", encoding="utf-8", newline="\n") as file:
                file.write(f"\nAdded together with: {', '.join(others)}\n")


def ingest(source, slug, title, published="unknown", url="", root=vault.ROOT, scans=None, field=""):
    """field: where the Library lists the source itself, if anywhere."""
    root = Path(root)
    if field and field not in vault.FIELDS:
        raise ValueError(f"there is no field {field}")
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError("short name must be lower-case words joined by hyphens")
    record = root / "wiki/sources" / f"{slug}.md"
    if record.exists() or list((root / "raw").glob(f"{slug}.*")):
        raise ValueError(f"'{slug}' already exists; raw/ is never overwritten")
    data, suffix = fetch(source)
    text = readable(data, suffix, scans)
    if suffix == ".pdf" and not ocr.letters(text):
        raise ValueError("no text was found in this PDF")
    if text is None:
        raise ValueError(f"unsupported file type: {suffix}")
    if vault.PATIENT.search(text) or vault.PATIENT.search(title):
        raise ValueError("refused: this looks like identifiable patient data")
    if not url and re.match(r"https?://", source):
        url = source

    def clean(value):
        return value.replace('"', "'").replace("\n", " ")

    for folder in ("raw", "wiki/sources", "text"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    original = root / "raw" / f"{slug}{suffix}"
    original.write_bytes(data)
    if suffix not in (".md", ".txt"):
        if suffix == ".pdf":  # for search only; cite the PDF by page
            body = "".join(f"## PDF page {i}\n\n{p}\n" for i, p in enumerate(text.removesuffix("\f").split("\f"), 1))
        elif suffix == ".xml":
            from extract_text import render
            body = render(data, original.relative_to(root))
        else:  # a page without headings still needs one to cite
            body = text if re.search(r"^#+ \S", text, re.MULTILINE) else f"# {clean(title)}\n\n{text}"
        (root / "text" / f"{slug}.md").write_text(body, encoding="utf-8", newline="\n")

    today = date.today().isoformat()
    record.write_text(
        f'---\ntype: source\n{f"tags: [field/{field}]" + chr(10) if field else ""}title: "{clean(title)}"\npublished: "{clean(published)}"\n'
        f'url: "{clean(url)}"\nretrieved: {today}\nfile: raw/{original.name}\n'
        f"sha256: {vault.sha256(original)}\n---\n\n# {clean(title)}\n\n"
        f"Original: [[raw/{original.name}]]\n", encoding="utf-8", newline="\n")
    with (root / "wiki/log.md").open("a", encoding="utf-8", newline="\n") as log:
        log.write(f"- {today}: added source [[{slug}]] ({clean(title)})\n")
    return original


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("--slug", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--published", default="unknown")
    parser.add_argument("--url", default="")
    parser.add_argument("--field", default="")
    parser.add_argument("--root", default=vault.ROOT)
    args = parser.parse_args()

    def scans(done, of):
        print(f"page {done} of {of}", file=sys.stderr, flush=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("ingest failed: stopped"))  # clears temporary files
    try:
        print(ingest(args.source, args.slug, args.title, args.published, args.url, args.root, scans, args.field))
    except (ValueError, OSError, RuntimeError, ET.ParseError) as error:
        sys.exit(f"ingest failed: {error}")


if __name__ == "__main__":
    main()
