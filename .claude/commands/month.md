---
description: Write a review of the month with a knowledge graph
---
Period: $ARGUMENTS (this month if empty; otherwise write it like `2026-12`).
Follow .claude/commands/year.md, with `uv run scripts/year.py month` (or the period given) and the file
it prints, except that the text between the `synthesis` comments has these parts:
- **The month in one paragraph**
- **Themes**: 2 or 3, each marked as an inference.
- **Tensions**: disagreements added or changed this month, with their dates.
- **What you decided and wrote**: from notes/ and decisions/, labelled as the user's.
- **Next month**: up to 3 suggestions.
Read the weekly reviews of that month in years/ first, if any, and say which of their steps were done.
Those reviews are only a guide: take every claim from the wiki pages, notes and decisions themselves.
Every other rule in year.md still applies. If nothing was added or changed, say so in one line and stop.
