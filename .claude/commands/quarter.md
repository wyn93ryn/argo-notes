---
description: Write a review of the quarter with a knowledge graph
---
Period: $ARGUMENTS (this quarter if empty; otherwise write it like `2026-Q4`).
Follow .claude/commands/year.md, with `uv run scripts/year.py quarter` (or the period given) and the file
it prints, except that the text between the `synthesis` comments has these parts:
- **The quarter in one paragraph**, including which fields were neglected.
- **Themes**: 3 or 4, each marked as an inference, saying what is new since last quarter if there is a review of it.
- **Tensions**: open disagreements and superseded claims, with their dates.
- **What you decided and wrote**: include decisions whose review date fell in the quarter and their actual result.
- **Next quarter**: 3 to 5 suggestions.
Read the monthly reviews of that quarter in years/ first, if any, and say which of their steps were done.
Those reviews are only a guide: take every claim from the wiki pages, notes and decisions themselves.
Every other rule in year.md still applies. If nothing was added or changed, say so in one line and stop.
