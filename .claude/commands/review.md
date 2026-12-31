---
description: Draft cards and run spaced repetition
---
For each wiki page with `memorize: true`, make sure cards/<page>.md exists (draft it if not), in the
format "## id", "Q: ...", "A: ...", "Source: [[...]]", using only cited claims. Each card asks for one fact with a short answer,
names the guideline or setting in the question, and keeps the claim's `⚠️ verify` or `✅ verified` mark in the answer. Never set
`memorize` yourself. Then run `uv run scripts/review.py sync` and `due --json`, quiz the user one
card at a time, and record each answer with `uv run scripts/review.py rate ID again|hard|good|easy`.
