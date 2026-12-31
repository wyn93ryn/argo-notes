"""Find wiki pages and notes containing every word of a query.

Usage: uv run scripts/search.py "words" [--root DIR] [--json]
"""
import argparse
import json
import re
from pathlib import Path

import vault

STOP = {"the", "a", "an", "of", "in", "is", "are", "what", "how", "for", "to", "and", "does", "do"}


def search(query, root=vault.ROOT):
    root = Path(root)
    terms = [t for t in re.findall(r"\w+", query.lower()) if t not in STOP]
    if not terms:
        return []
    hits = []
    for path in [*vault.pages(root), *sorted((root / "notes").rglob("*.md"))]:
        fields, body, _ = vault.frontmatter(vault.read(path))
        title = fields.get("title") or path.stem
        text = f"{title}\n{body}".lower()
        counts = [len(re.findall(rf"\b{re.escape(t)}", text)) for t in terms]
        if all(counts):
            line = next((ln for ln in body.splitlines()
                         if not ln.startswith(("#", "[^")) and any(t in ln.lower() for t in terms)), "")
            hits.append({"file": path.relative_to(root).as_posix(), "title": title,
                         "snippet": line.strip()[:160], "score": sum(counts)})
    return sorted(hits, key=lambda h: -h["score"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("query")
    parser.add_argument("--root", default=vault.ROOT)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    hits = search(args.query, args.root)
    if args.json:
        print(json.dumps(hits))
    elif not hits:
        print("The wiki doesn't know this (no page contains all those words).")
    for hit in [] if args.json else hits:
        print(f"{hit['file']}: {hit['snippet']}")


if __name__ == "__main__":
    main()
