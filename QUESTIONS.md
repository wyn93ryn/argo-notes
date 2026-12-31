# Open questions (default used if unanswered)

1. Stale after 6 months (medicine) and 24 months (management, STEM)? Default: yes.
2. Who writes review cards? Default: Claude drafts them from `memorize: true` pages, you edit.
3. Where do you do reviews? Default: in the terminal through `/review`, not an Obsidian plugin.
4. What do you usually ingest (PDFs, web pages, books, pasted text)? Default: PDF, web page, Markdown/text.
5. May `/ask` use your `notes/`? Default: yes, labelled as your notes, not as sources.
6. Will the repo ever be pushed to a remote? Answered 2026-12-31: yes, to a public repository, without sources and the user's own notes.
7. Does "under a minute" mean your time, or until the pages are finished? Default: your time.
8. Fix the nine lint findings in `docs/demo.md`? Answered 2026-12-25: yes, done.
9. Where should web page summaries go? Default: `wiki/summary-<slug>.md`, since `notes/` is only for your own writing.
10. Should bullet summaries of your notes be saved? Default: no, shown on screen only.
11. Add tests for summaries to `tests/`? I may not edit that folder. Default: not added.
12. Add a "Year in review" button to the desktop app? Default: no, `/year` in Claude Code only.
13. Run the reviews on a schedule? Default: no, you start each one; a schedule would send your notes to Anthropic unattended.
14. Should a note sent to the Library also become a wiki page written by Claude, with citations? Default: no, the note itself is listed there, marked as yours.
15. In a table right after a quote or code, the first column title sits lower and is not bold, also before the Settings tab. Fix it? Default: not changed.
16. `scripts/ingest.py` writes no licence line, so each new source record lacks one. Add a field for it, and a lint finding when it is missing? Default: not changed.
17. `raw/`, `text/`, `notes/`, `decisions/`, `years/` and `review/` are not kept by git. Where should their backup go? Default: none is made.
18. Which licence should the public repository have? Default: none, so others may read it but have no permission to reuse it.
