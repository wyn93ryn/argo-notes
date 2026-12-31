"""Write years/PERIOD.md: counts, audit and knowledge graph for a week, month, quarter or year.
The synthesis is written by /week, /month, /quarter and /year (Claude).

Usage: uv run scripts/year.py [PERIOD] [--root DIR] [--today YYYY-MM-DD]
PERIOD: 2026, 2026-Q4, 2026-12 or 2026-W52 (ISO week, Monday to Sunday); or year, quarter,
month or week for the current one. Default: year.
"""
import argparse
import re
import sys
from collections import Counter
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path

import lint
import vault

START, END = "<!-- synthesis: kept when this file is regenerated -->", "<!-- end synthesis -->"
EMPTY = "Not written yet. Run `/{}` in Claude Code."


def parse(period, today):
    """Return (name, kind, first day, last day) for a period such as 2026-Q4 or "week"."""
    iso = today.isocalendar()
    period = {"year": f"{today.year}", "quarter": f"{today.year}-Q{(today.month + 2) // 3}",
              "month": f"{today:%Y-%m}", "week": f"{iso.year}-W{iso.week:02}"}.get(period, period.upper())
    match = re.fullmatch(r"(\d{4})(?:-(?:Q([1-4])|W(\d\d)|(\d\d)))?", period)
    if not match:
        raise ValueError(f"not a period: {period} (use 2026, 2026-Q4, 2026-12 or 2026-W52)")
    year, quarter, week, month = (int(g) if g else 0 for g in match.groups())
    if match[3]:
        first = date.fromisocalendar(year, week, 1)
        return period, "week", first, first + timedelta(days=6)
    if match[4]:
        kind, start, length = "month", month, 1
    elif quarter:
        kind, start, length = "quarter", quarter * 3 - 2, 3
    else:
        kind, start, length = "year", 1, 12
    after = start + length
    return (period, kind, date(year, start, 1),
            date(year + (after > 12), (after - 1) % 12 + 1, 1) - timedelta(days=1))


def logged(root, inside):
    """Page names mentioned in wiki/log.md on days inside the period."""
    log = root / "wiki/log.md"
    lines = vault.read(log).splitlines() if log.is_file() else []
    return {target for line in lines if (m := re.match(r"- (\d{4}-\d\d-\d\d):", line)) and inside(m[1])
            for target, _ in lint.WIKILINK.findall(line)}


def load(root):
    """Return ({slug: fields}, {(from, to)}) for the wiki pages."""
    texts = {p.stem: vault.frontmatter(vault.read(p)) for p in vault.pages(root)}
    links = {(slug, target) for slug, (_, body, _) in texts.items()
             for target, _ in lint.WIKILINK.findall(body) if target in texts and target != slug}
    return {slug: fields for slug, (fields, _, _) in texts.items()}, links


def page_fields(fields):
    """Field tags in the order written; the first one is the page's main field."""
    return [f for f in re.findall(r"field/(\w+)", fields.get("tags", "")) if f in vault.FIELDS]


def graph(pages, edges):
    """Mermaid graph; each page sits in its first field, dotted lines cross fields."""
    ids = {slug: f"n{i}" for i, slug in enumerate(sorted(pages))}
    home = {slug: next(iter(page_fields(pages[slug])), "") for slug in pages}
    out = ["```mermaid", "graph LR"]
    for field, label in vault.FIELDS.items():
        members = [s for s in sorted(pages) if home[s] == field]
        if members:
            out += [f'  subgraph {field}["{label}"]', *(f'    {ids[s]}["{s}"]' for s in members), "  end"]
    out += [f'  {ids[s]}["{s}"]' for s in sorted(pages) if not home[s]]
    out += [f"  {ids[a]} {'---' if home[a] == home[b] else '-.-'} {ids[b]}" for a, b in sorted(edges)]
    if ids:  # Obsidian turns these nodes into links to the pages
        out.append(f"  class {','.join(ids.values())} internal-link")
    return [*out, "```"]


def bullets(items):
    return [f"- {item}" for item in items] or ["- None."]


def created(path):
    """Own files: the created or date field if there is one, else the last file change."""
    fields = vault.frontmatter(vault.read(path))[0]
    return fields.get("created") or fields.get("date") or date.fromtimestamp(path.stat().st_mtime).isoformat()


def build(root, period, today):
    root = Path(root)
    name, kind, first, last = parse(str(period), today)

    def inside(stamp):
        return first.isoformat() <= stamp[:10] <= last.isoformat()

    everything, all_links = load(root)
    pages = {s: f for s, f in everything.items() if f.get("created", "") <= last.isoformat()}
    links = {(a, b) for a, b in all_links if a in pages and b in pages}
    edges = {tuple(sorted(pair)) for pair in links}
    new = [s for s in pages if inside(pages[s].get("created", ""))]
    changed = logged(root, inside)
    updated = [s for s in pages if s not in new and (s in changed or inside(pages[s].get("last_checked", "")))]
    records = {p.stem: vault.frontmatter(vault.read(p))[0]
               for p in sorted((root / "wiki/sources").glob("*.md"))}
    added = [s for s, f in records.items() if inside(f.get("retrieved", ""))]
    own = {folder: sum(inside(created(p)) for p in (root / folder).rglob("*.md"))
           for folder in ("notes", "decisions")}
    shown = set(pages)
    if kind != "year":  # shorter reviews show what changed and its direct neighbours
        active = {*new, *updated}
        shown = active | {s for edge in edges if active & set(edge) for s in edge}
    drawn = {edge for edge in edges if set(edge) <= shown}
    cross = [(a, b) for a, b in drawn if not set(page_fields(pages[a])) & set(page_fields(pages[b]))]

    near = {s: {b if a == s else a for a, b in edges if s in (a, b)} for s in pages}
    gaps = sorted(((len(near[a] & near[b]), a, b) for a, b in combinations(sorted(pages), 2)
                   if (a, b) not in edges and len(near[a] & near[b]) >= 2), key=lambda g: (-g[0], g[1:]))
    used = " ".join(f.get("sources", "") for f in everything.values())
    single = [s for s in sorted(pages) if len(pages[s].get("sources", "").split(",")) == 1]
    report = lint.check(root, today)
    counts = Counter(i["code"] for items in report.values() for i in items)
    waiting = Counter(Path(i["file"]).stem for i in report["warnings"] if i["code"] == "unverified")
    memorized = sum(f.get("memorize") == "true" for f in everything.values())

    target = root / "years" / f"{name}.md"
    old = vault.read(target) if target.is_file() else ""
    kept = old.split(START, 1)[1].split(END, 1)[0].strip() if START in old and END in old else ""
    if not kept or re.fullmatch(EMPTY.format("[a-z]+"), kept):
        kept = EMPTY.format(kind)

    out = [f"# {kind.title()} in review: {name}", "",
           f"{first} to {last}{', not finished yet' if today < last else ''}.", "",
           (f"Counts, audit and graph generated by `scripts/year.py` on {today}; only the synthesis is "
            "kept when it runs again."), "",
           "## In numbers", "",
           f"| | This {kind} |", "|---|---|",
           f"| New wiki pages | {len(new)} |", f"| Updated wiki pages | {len(updated)} |",
           f"| New sources | {len(added)} |",
           f"| Your notes | {own['notes']} |", f"| Your decisions | {own['decisions']} |", "",
           "| Field | New pages |", "|---|---|",
           *(f"| {label} | {sum(field in page_fields(pages[s]) for s in new)} |"
             for field, label in vault.FIELDS.items()), "",
           "A page with two field tags counts in both."]
    if kind in ("year", "quarter"):
        out += ["", "| Month | New pages | New sources |", "|---|---|---|"]
    months = range(first.month, last.month + 1) if kind in ("year", "quarter") else ()
    for month in (f"{first.year}-{m:02}" for m in months):
        row = [sum(pages[s]["created"].startswith(month) for s in new),
               sum(records[s]["retrieved"].startswith(month) for s in added)]
        if any(row):
            out.append(f"| {month} | {row[0]} | {row[1]} |")
    out += ["", "## Synthesis", "", START, "", kept, "", END, "",
            "## Knowledge graph", "",
            (f"{len(shown)} pages, {len(drawn)} connections, {len(cross)} of them between pages with no "
             "field in common. Dotted lines join different boxes."
             + ("" if kind == "year" else f" Shows pages added or updated this {kind} and their neighbours.")),
            "", *(graph({s: pages[s] for s in shown}, drawn) if shown else ["Nothing changed."]), "", "**Most connected**", "",
            *bullets(f"[[{s}]]: {len(near[s])}" for s in sorted(shown, key=lambda s: (-len(near[s]), s))[:5]),
            "", "**Not linked, but they share two or more neighbours**", "",
            *bullets(f"[[{a}]] and [[{b}]] ({n} shared)" for n, a, b in [g for g in gaps if {g[1], g[2]} <= shown][:5]), "",
            f"## Audit (the vault as it is on {today})", "",
            *bullets([f"Errors: {len(report['errors'])}",
                      f"`⚠️ verify` marks waiting: {counts['unverified']}"
                      + "".join(f"; [[{s}]] {n}" for s, n in waiting.most_common(3)),
                      f"Stale pages: {counts['stale']}", f"Pages nothing links to: {counts['orphan']}",
                      f"Overdue decisions: {counts['decision-overdue']}",
                      f"Pages marked to memorize: {memorized}"]), "",
            "**Pages resting on a single source**", "", *bullets(f"[[{s}]]" for s in single), "",
            "**Sources no page uses**", "",
            *bullets(f"[[{s}]]" for s in records if not re.search(rf"(?<![\w-]){re.escape(s)}(?![\w-])", used))]
    target.parent.mkdir(exist_ok=True)
    target.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    return target


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("period", nargs="?", default="year")
    parser.add_argument("--root", default=vault.ROOT)
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    try:
        print(build(args.root, args.period, args.today))
    except ValueError as error:
        sys.exit(f"review failed: {error}")


if __name__ == "__main__":
    main()
