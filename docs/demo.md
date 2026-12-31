# Demo of the four commands (2026-12-25)

Run in a Claude Code session by following `.claude/commands/`. `ingest` and `review` used throwaway
copies, so nothing in `raw/`, `wiki/`, `cards/` or `review/` changed.

## 1. ingest: one source per field

This shows only the storing step, repeated on files already in `raw/`. The wiki pages for these
sources were written on 2026-12-24 (see `wiki/log.md`).

```
$ ingest.py raw/yao-2022-react.pdf --slug yao-2022-react --title "ReAct"
raw/yao-2022-react.pdf
$ ingest.py raw/google-rework-okrs.html --slug google-rework-okrs --title "Google re:Work OKRs"
raw/google-rework-okrs.html
$ ingest.py raw/recovery-2021-dexamethasone.xml --slug recovery-2021-dexamethasone --title "RECOVERY dexamethasone"
raw/recovery-2021-dexamethasone.xml
$ ingest.py raw/imo-a893-voyage-planning.pdf --slug imo-a893-voyage-planning --title "IMO A.893(21)"
raw/imo-a893-voyage-planning.pdf
--- second try, same slug
ingest failed: 'yao-2022-react' already exists; raw/ is never overwritten
--- log
- 2026-12-25: added source [[yao-2022-react]] (ReAct)
- 2026-12-25: added source [[google-rework-okrs]] (Google re:Work OKRs)
- 2026-12-25: added source [[recovery-2021-dexamethasone]] (RECOVERY dexamethasone)
- 2026-12-25: added source [[imo-a893-voyage-planning]] (IMO A.893(21))
raw:
google-rework-okrs.html
imo-a893-voyage-planning.pdf
recovery-2021-dexamethasone.xml
yao-2022-react.pdf

text:
google-rework-okrs.md
imo-a893-voyage-planning.md
recovery-2021-dexamethasone.md
yao-2022-react.md
identical: google-rework-okrs.html
identical: imo-a893-voyage-planning.pdf
identical: recovery-2021-dexamethasone.xml
identical: yao-2022-react.pdf
```

| Field | Source | Page in the wiki |
|---|---|---|
| AI | yao-2022-react | `wiki/ai-agents-and-robot-learning.md` |
| Humanities | google-rework-okrs | `wiki/okrs.md` |
| Medicine | recovery-2021-dexamethasone | `wiki/adaptive-platform-trials.md` |
| Navigation | imo-a893-voyage-planning | `wiki/passage-planning.md` |

## 2. ask

```
$ search.py "restricted visibility"
wiki/collision-avoidance-colregs.md: A power-driven vessel keeps clear of vessels not under command, restricted in ability to manoeuvre, fishing or sailing, unless Rules 9, 10 or 13 say otherwise (
$ search.py "stretch goals"
wiki/okrs.md: - Stretch goals not explained to teams that depend on the work.[^c]
$ search.py "warfarin dose"
The wiki doesn't know this (no page contains all those words).
```

**Q: Which COLREG applies when vessels cannot see each other in restricted visibility?**
Rule 19, for vessels not in sight of one another in or near an area of restricted visibility
([[raw/uscg-2022-navigation-rules.pdf#page=39|USCG 2022, Rule 19, p.39]]). ⚠️ verify

**Q: Are stretch goals a good idea?**
The sources disagree. Google (2016) says they tend to attract the best people and create exciting work
([[text/google-rework-okrs#OKRs and Stretch Goals|Google re:Work, "OKRs and Stretch Goals"]]).
Ordóñez et al. (2009) warn of narrow focus, unethical behaviour and distorted risk-taking
([[raw/ordonez-2009-goals-gone-wild.pdf#page=3|Ordóñez et al. 2009, p.3]]).

**Q: What is the starting dose of warfarin?**
The wiki doesn't know this.

## 3. lint

`uv run scripts/lint.py` (the 28 warnings are all `⚠️ verify` marks waiting for you):

```
0 errors
28 warnings
```

Then all 19 pages were compared with the passages they cite. No wrong number and no direct
contradiction between pages was found. These were the findings; all nine were fixed
later on 2026-12-25 (see `wiki/log.md`).

**Fix first**

1. `risk-based-regulation.md`: leaves out rules that the stored Council text says apply from December
   2026: a ban on AI that makes non-consensual intimate images or child sexual abuse material, and a
   2 December 2026 deadline for marking AI-generated content
   ([[text/eu-2026-ai-omnibus-council#Other key elements of the new regulation|Council 2026, "Other key elements of the new regulation"]]).
2. `risk-based-regulation.md`: marks the whole 2024 timetable "Superseded", but the Council text moves
   the high-risk dates, not the general date of 2 August 2026. The page also omits the earlier dates:
   2 February 2025 for prohibited practices and 2 August 2025 for general-purpose models
   ([[raw/eu-2024-1689-ai-act.pdf#page=123|AI Act, Art. 113, p.123]]).
3. `adaptive-platform-trials.md`: never says the RECOVERY patients were in hospital with Covid-19, so
   the dexamethasone dose and death rates have no context
   ([[text/recovery-2021-dexamethasone#Trial Design and Oversight|RECOVERY 2021, "Trial Design and Oversight"]]).
4. `grade-evidence.md`: says non-randomised studies may start "high" with ROBINS-I, but not that they
   should then generally be lowered two levels
   ([[text/cochrane-2024-ch14-grade#14.2.1 The GRADE approach|Cochrane ch. 14, "14.2.1 The GRADE approach"]]).
5. `bridge-resource-management.md`: omits two evaluations on the page it cites. One reported casualties
   falling from one per 30 to one per 90 ship years; the other found no systematic difference in shared
   mental models ([[raw/oconnor-2011-brm.pdf#page=5|O'Connor 2011, p.5]]).

**Smaller**

6. `collision-avoidance-colregs.md`: omits that the give-way vessel in a crossing should avoid crossing
   ahead, and that a stand-on vessel acting early should not turn to port for a vessel on her port side,
   each if circumstances admit ([[raw/uscg-2022-navigation-rules.pdf#page=35|Rules 15 and 17, p.35]]).
7. `collision-avoidance-colregs.md`: "Rule 19 applies instead" could be read as replacing Rules 5 to 8.
   Those apply in any visibility ([[raw/uscg-2022-navigation-rules.pdf#page=19|Rule 4, p.19]]).
8. `target-trial-emulation.md`: cites the 2023 protocol for the existence of a 2025 statement. The cited
   passage does not mention one.
9. `retrieval-augmented-generation.md`: the 42.7% against 7.1% result is for writing Jeopardy questions
   only; the page does not say so ([[raw/lewis-2020-rag.pdf#page=8|Lewis et al. 2020, table 4, p.8]]).

Not checked: whether newer versions of any source exist online.

## 4. review

No page is marked `memorize: true`, and only you may set that. This run used a copy of
`littles-law.md` with the mark switched on, three drafted cards and made-up ratings.

```
$ review.py sync --today 2026-12-25
$ review.py due --today 2026-12-25
littles-law/formula: What does Little's Law say about the average number of items in a steady-state system?
littles-law/not-required: Name two things Little's Law does not need you to know.
littles-law/limit: Why can you not size a ward from Little's Law alone?
$ review.py rate littles-law/formula good --today 2026-12-25
2026-12-25
$ review.py rate littles-law/not-required again --today 2026-12-25
2026-12-25
$ review.py rate littles-law/limit easy --today 2026-12-25
2027-01-01
--- due the next day
$ review.py due --today 2026-12-26
littles-law/formula: What does Little's Law say about the average number of items in a steady-state system?
littles-law/not-required: Name two things Little's Law does not need you to know.
--- edit an answer, then sync: that card resets
$ review.py sync --today 2026-12-26
$ review.py due --today 2026-12-26
littles-law/formula: What does Little's Law say about the average number of items in a steady-state system?
littles-law/not-required: Name two things Little's Law does not need you to know.
littles-law/limit: Why can you not size a ward from Little's Law alone?
```
