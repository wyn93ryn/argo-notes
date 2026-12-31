"""Make reading copies in text/ for raw sources Obsidian cannot display (JATS XML).

Usage: uv run scripts/extract_text.py raw/name.xml
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def words(el):
    return " ".join("".join(el.itertext()).split())


def walk(el, level, out):
    for child in el:
        if child.tag == "title":
            out.append(f"{'#' * level} {words(child)}")
        elif child.tag == "sec":
            walk(child, level + 1, out)
        elif child.tag == "p":
            out.append(words(child))
        elif child.tag == "table-wrap":
            for row in child.iter("tr"):
                out.append("- " + " | ".join(words(c) for c in row))


def render(data, origin):
    root = ET.fromstring(data)
    out = [f"<!-- generated from {Path(origin).as_posix()}; do not edit -->"]
    title = root.find(".//article-title")
    if title is not None:
        out.append(f"# {words(title)}")
    body = root.find("body")
    walk(root if body is None else body, 1, out)
    return "\n\n".join(out) + "\n"


def main(path):
    src = Path(path)
    dest = Path("text") / f"{src.stem}.md"
    dest.write_text(render(src.read_bytes(), src), encoding="utf-8", newline="\n")
    print(dest)


if __name__ == "__main__":
    main(sys.argv[1])
