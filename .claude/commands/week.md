---
description: Write a one-minute review of the week
---
Period: $ARGUMENTS (this week if empty; otherwise write it like `2026-W52`).
Follow .claude/commands/year.md, with `uv run scripts/year.py week` (or the period given) and the file
it prints, except that the text between the `synthesis` comments has these parts:
- **This week**: 2 or 3 sentences on what was added or changed.
- **Worth remembering**: up to 3 bullets, each linking its page.
- **One connection**: a link between two pages not yet joined, marked `Inference:`; leave out if none is real.
- **Next week**: up to 3 small steps, such as `⚠️ verify` marks to check.
Keep it under 200 words.
Every other rule in year.md still applies. If nothing was added or changed, say so in one line and stop.
