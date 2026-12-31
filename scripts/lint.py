"""Check the vault against the trust rules. Contradictions need /lint (Claude).

Usage: uv run scripts/lint.py [--root DIR] [--today YYYY-MM-DD] [--json]
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

import vault

WIKILINK = re.compile(r"(?<!!)\[\[([^\]|#]+)(?:#([^\]|]+))?(?:\|[^\]]*)?\]\]")
FOOTNOTE_DEF = re.compile(r"^\[\^([\w-]+)\]:\s*(.*)$")
FOOTNOTE_USE = re.compile(r"\[\^([\w-]+)\](?!:)")


def claim_lines(body):
    """Yield (index, line) for every line that states something and so needs a citation."""
    lines = body.splitlines()
    fence = math = inference = header_cited = in_table = False
    for i, raw in enumerate(lines):
        line = raw.strip()
        if line.startswith("```"):
            fence = not fence
            continue
        if line == "$$":
            math = not math
            continue
        if line.startswith(">"):
            line = line.lstrip("> ").strip()
            if line.startswith("[!"):
                inference = "inference" in line.lower()
                continue
            if inference:
                continue
        else:
            inference = False
        if fence or math or not line or line.startswith(("#", "$$", "![", "Inference:", "- Inference:")):
            continue
        if FOOTNOTE_DEF.match(line):
            continue
        if line.startswith("|"):
            if not in_table:  # header row: a footnote here covers the whole table
                in_table, header_cited = True, bool(FOOTNOTE_USE.search(line))
                continue
            if header_cited or set(line) <= set("|-: "):
                continue
        else:
            in_table = False
        words = re.findall(r"[^\W\d_]{2,}|\d+", WIKILINK.sub("", line))
        if len(words) <= 1 or (line.endswith(":") and len(words) <= 3):
            continue
        yield i, line


def citation_problem(root, target, anchor):
    path = root / target
    if not path.suffix:
        path = path.with_name(path.name + ".md")
    if not path.is_file():
        return f"{target} does not exist"
    if not anchor:
        return f"{target} has no page or section"
    if anchor.startswith("page="):
        number = anchor[5:]
        if not number.isdigit() or not 1 <= int(number) <= vault.pdf_pages(path):
            return f"{target} has no {anchor}"
    elif not re.search(rf"^#+ {re.escape(anchor)}\s*$", vault.read(path), re.MULTILINE):
        return f'{target} has no heading "{anchor}"'
    return None


def check(root, today):
    root = Path(root)
    errors, warnings = [], []

    def add(bucket, code, path, message, line=0):
        bucket.append({"code": code, "file": path.relative_to(root).as_posix(), "line": line,
                       "message": message})

    linked = set()
    for page in vault.pages(root):
        fields, body, offset = vault.frontmatter(vault.read(page))
        defs, lines = {}, body.splitlines()
        for i, line in enumerate(lines):
            if match := FOOTNOTE_DEF.match(line):
                links = WIKILINK.findall(match[2])
                sources = [(t, a) for t, a in links if t.startswith(("raw/", "text/"))]
                if not sources:
                    add(errors, "broken-citation", page, f"[^{match[1]}] does not point to a source",
                        offset + i + 1)
                for target, anchor in sources:
                    if problem := citation_problem(root, target, anchor):
                        add(errors, "broken-citation", page, problem, offset + i + 1)
                defs[match[1]] = sources
        for name in set(FOOTNOTE_USE.findall(body)) - set(defs):
            add(errors, "broken-citation", page, f"[^{name}] is not defined")
        for i, line in claim_lines(body):
            if not FOOTNOTE_USE.search(line):
                add(errors, "uncited", page, line[:100], offset + i + 1)
        for i, line in enumerate(lines):
            if "⚠️ verify" in line:
                add(warnings, "unverified", page, line.strip()[:100], offset + i + 1)
        linked |= {t for t, _ in WIKILINK.findall(body) if t != page.stem}
        limit = 183 if any(tag in fields.get("tags", "") for tag in vault.FAST) else 730
        try:
            age = (today - date.fromisoformat(fields.get("last_checked", ""))).days
            if age > limit:
                add(warnings, "stale", page, f"last checked {age} days ago")
        except ValueError:
            add(warnings, "stale", page, "no valid last_checked date")

    for page in vault.pages(root):
        if page.stem not in linked:
            add(warnings, "orphan", page, "no other page links here")

    for record in sorted((root / "wiki/sources").glob("*.md")):
        fields = vault.frontmatter(vault.read(record))[0]
        original = root / fields.get("file", "missing")
        if not original.is_file() or vault.sha256(original) != fields.get("sha256"):
            add(errors, "raw-changed", record, f"{fields.get('file')} is missing or changed")

    for folder in ("notes", "decisions", "wiki", "cards", "text", "raw"):
        for path in sorted((root / folder).rglob("*")):
            if path.suffix in (".md", ".txt", ".html", ".xml") and vault.PATIENT.search(vault.read(path)):
                add(errors, "patient-data", path, "looks like a patient identifier")

    for path in sorted((root / "decisions").glob("*.md")):
        fields, body, _ = vault.frontmatter(vault.read(path))
        done = re.search(r"^## Actual result\s*\n+\s*[^#\s]", body, re.MULTILINE)
        try:
            if date.fromisoformat(fields.get("review_date", "")) < today and not done:
                add(warnings, "decision-overdue", path, f"review was due {fields['review_date']}")
        except ValueError:
            pass
    return {"errors": errors, "warnings": warnings}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=vault.ROOT)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = check(args.root, args.today)
    if args.json:
        print(json.dumps(report))
    else:
        for level, items in report.items():
            print(f"{len(items)} {level}")
            for item in items:
                print(f"  [{item['code']}] {item['file']}:{item['line']} {item['message']}")
    sys.exit(1 if report["errors"] else 0)


if __name__ == "__main__":
    main()
