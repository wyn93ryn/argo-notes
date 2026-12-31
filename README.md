# ![logo](assets/pixel/logo.svg) Argo Notes

![Hippocampus mascot](assets/pixel/mascot.svg)

A study wiki for AI, the humanities, medicine and seaborne navigation, in plain Markdown. Not clinical decision support, legal advice, or for use at sea.

[User guide](docs/user-guide-en.md) ([PDF](docs/user-guide-en.pdf)) · [한국어 사용 설명서](docs/user-guide-ko.md) ([PDF](docs/user-guide-ko.pdf))

## Install

    ./install.sh    # Ubuntu, macOS
    powershell -ExecutionPolicy Bypass -File install.ps1    # Windows

Or run `uv run app/argo_notes.py`. Claude features need Claude Code.

## Daily use

1. **Add** tab: pick a file or paste an address, give a title, press *Add source*. Tick the box to have Claude write the pages. *Summarize web page* writes one page in `wiki/`.
2. **Library**: search, or press *Ask Claude*. Click a number to open its source. Click **⚠️ verify** after checking a dose or threshold yourself. *Add files*, or files and links dropped here, are copied with related files beside them. *Summarize in bullets* changes nothing.
3. **Review**: choose *Pages to learn*, draft cards, then answer each in your head, press Space and rate it (keys 1 to 4). A card returns when your chance to recall it falls to about 90% (FSRS).
4. **Health**: weekly, fix errors and check contradictions.
5. **Notebook**: your own notes. They save themselves. *Read* shows the page, *Live* writes in it, *Code* shows plain Markdown. *Cellophane* (F8) hides chosen styles, in the Planner also squares (Shift+F8). Drag to move, right-click for more; links to a moved or renamed note follow.
6. **Send to Library**: select notes (Ctrl or Shift for several) or folders, then choose a field. The note stays in `notes/`, listed as your own.
7. **Planner**: a grid sheet a day: drag or Shift+arrows choose; type, or right-click for more. *Box*, *Branch* and *Arrow* draw mind maps; *Stamp* puts the time, a month, a week or Claude. *Erase* empties squares. *Journal* (also in the Notebook) gives bullets (Ctrl+1–7), moves open tasks, adds logs. Pages: `notes/Planner/`.
8. **KRR**: summarizes a page, folder or field by knowledge graph, rhetorical structure, semantic network, embeddings or ontology. Kept in `notes/KRR/`.
9. **Lessons**: the Library lists transcripts from Korean Lesson STT (`~/Documents/Korean Lessons`, or `ARGO_LESSONS`). *Write a note* opens the Notebook beside the transcript; click a time to play that moment. Right-click a lesson or folder for KRR or review.
10. **Order**: the A–Z button turns the order round. Drag categories to rearrange them, or a page into another category to change its field.
11. **Timer**, under every tab: deep work (90 minutes, 15-minute break), count or ticking metronome.

Patio opens notes and lessons here through `argo-notes://` addresses. *Manage*, *Summarize a PDF…* reads a PDF, also a scanned one, and has Claude write a summary page. **About** shows version and address. **Settings** changes theme, size, style and letters (pixel: Galmuri). After changing `scripts/pixel_art.py`, run it and then `scripts/hd_art.py`.

In Claude Code here, `/ingest`, `/ask`, `/lint`, `/review` and `/summarize` do the same. `/week`, `/month`, `/quarter` and `/year` audit the vault and write a review with a knowledge graph in `years/`.

## Where things live

`raw/` originals (never edit) · `wiki/` AI-written pages · `notes/` yours · `decisions/` your decision log (copy `templates/decision.md`) · `cards/`, `review/` spaced repetition · `CLAUDE.md` the rules.

`home.md` is a dashboard for Obsidian. Open this folder as a vault.

## Privacy and limits

- Search, review and checks run offline. Claude features send what they read to Anthropic. Transcripts are never sent or changed.
- Never add identifiable patient data. The check only catches record numbers and birth dates, not names.
- A citation that exists is not proof the source supports the claim. Spot-check.
- Git omits your notes and sources: back them up.
