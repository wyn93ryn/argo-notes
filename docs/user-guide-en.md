# Argo Notes User Guide

Argo Notes is a personal study wiki for collecting sources and notes on AI, the humanities, medicine and navigation. Everything is stored on your computer as plain Markdown files.

> **Caution:** This is a study aid. Do not use it for clinical decisions, legal advice or navigation at sea.

Names of buttons and menus are in **bold**, as they appear in the app.

## Contents

1. [Install and start](#1-install-and-start)
2. [Your first 10 minutes](#2-your-first-10-minutes)
3. [Library: read and search](#3-library-read-and-search)
4. [Add: new sources](#4-add-new-sources)
5. [Notebook: your own notes](#5-notebook-your-own-notes)
6. [Planner: a page for each day](#6-planner-a-page-for-each-day)
7. [KRR: the core of a text](#7-krr-the-core-of-a-text)
8. [Lessons: lecture transcripts](#8-lessons-lecture-transcripts)
9. [Review: study with cards](#9-review-study-with-cards)
10. [Health, Claude, Settings, About, timer](#10-health-claude-settings-about-timer)
11. [Keyboard shortcuts](#11-keyboard-shortcuts)
12. [Where files are, and backup](#12-where-files-are-and-backup)
13. [Privacy and limits](#13-privacy-and-limits)
14. [When something goes wrong](#14-when-something-goes-wrong)

## 1. Install and start

Argo Notes runs on Ubuntu, on macOS 15 or later, and on 64-bit Windows 10 and 11 (Intel or AMD). First install [uv](https://docs.astral.sh/uv/). Then open a terminal in the project folder (on Windows: PowerShell) and type:

| System | Command | Where the app is then |
|---|---|---|
| Ubuntu | `./install.sh` | App menu |
| macOS | `./install.sh` | `Applications` in your home folder |
| Windows | `powershell -ExecutionPolicy Bypass -File install.ps1` | Start menu |

To start it without installing, type `uv run app/argo_notes.py`. Do not move the project folder afterwards; if you do, install again.

| What you need | What for | If it is missing |
|---|---|---|
| `uv` | Running the app | The app cannot be installed or started |
| Poppler | Reading PDFs | Ubuntu: `sudo apt install poppler-utils`<br>macOS: `brew install poppler`<br>Windows: `winget install oschwartz10612.Poppler` |
| Claude Code, signed in | Claude features | Only the Claude buttons do not work |

To remove the app, type `./install.sh --remove`; on Windows add `-Remove` to the end of the command above. Your notes and sources are not deleted.

## 2. Your first 10 minutes

1. In the **Add** tab, add a PDF or a web address.
2. In the **Library** tab, read a page and click the number after a sentence to check its source.
3. In the **Notebook** tab, press **New note** and sum it up in your own words.
4. On a page you want to learn by heart, tick **Memorize this page**.
5. In the **Review** tab, make cards and review them.

## 3. Library: read and search

![Library tab](guide/library.png)

The list of fields is on the left, the page on the right. The fields are AI, Humanities, Medicine and Navigation.

| To do this | Do that |
|---|---|
| Search | Type words in the box at the top. |
| Ask | Type a question and press **Ask Claude**. The answer appears in the **Claude** tab. |
| Check a source | Click the number, such as `[1]`, after a sentence. |
| See only the main points | Press **Summarize in bullets**. No file changes. |
| Add files | Press **Add files**, or drop files or links from a file manager or browser. |
| Change the order | Each press of the **A–Z** button turns the order round. |
| Rearrange the fields | Drag the name of a field. |
| Move a page to another field | Drag the page onto that field. |
| Change the picture of a folder | Right-click a field or folder and choose from **Symbol**. |

**The ⚠️ verify mark** stands beside things you must check yourself, such as doses, thresholds and safety limits. Read the original, make sure it is right, then click the mark. It changes to **✅ verified** with the date. Do not click it without reading.

If the wiki does not cover your question, the answer is "The wiki doesn't know this". Add a source on the subject and ask again.

## 4. Add: new sources

![Add tab](guide/add.png)

1. In **Source**, enter a file path or an `https://` address. **Browse…** lets you pick a file.
2. In **Title**, enter a title. This is required.
3. In **Published**, enter the publication date. You can leave it empty.
4. To have Claude write wiki pages too, tick the box. The source is then sent to Anthropic.
5. Press **Add source**.

- **Summarize web page or PDF into a note** makes one summary page with citations from a web page or PDF. The source is sent to Anthropic.
- Scanned PDFs can be read too. The text is recognized on your computer; if it takes long, **Stop reading** ends it. Always compare recognized numbers with the original.
- **Add files** in the Library copies PDF, MD, TXT, HTML and XML files. It also offers files with similar names or links between them, so untick those you do not need. The original files stay where they are.

## 5. Notebook: your own notes

![Notebook tab](guide/notebook-en.png)

### Writing

| Mode | What it does |
|---|---|
| **Read** | Shows the finished page. |
| **Live** | Lets you edit the page as it will look. Markdown signs show only where the cursor is. |
| **Code** | Lets you edit the plain Markdown. |

Notes save themselves. Press **Save** to save at once, and **Done** to stop editing. If the same file was changed elsewhere, the app asks which version to keep.

- **Style**: bold, italic, struck out, highlighted, red, gold, teal, blue
- **Symbol**: puts a pixel picture at the cursor
- **Journal**: bullet journal signs (see [chapter 6](#bullet-journal))

### Organizing

- Make new ones with **New note** and **New folder**.
- Drag notes and folders to move them.
- Right-click, or use **Manage**, to rename (**Rename…**), move (**Move to**) or delete (**Move to trash…**).
- When you rename or move a note, links to it change too.
- Deleted notes go to the system trash.

### Sending notes to the Library

Select a note (Ctrl or Shift for several), then choose a field under **Send to Library**. The file stays in `notes/` and is also listed in the Library. To undo this, choose **Take out of the Library** in the same menu.

### Learning with cellophane

Like a sheet of red cellophane, this hides text of certain styles.

1. Give the words to learn a style, such as highlighted or red.
2. Under **Cellophane**, choose the styles to hide. At first these are highlighted and red.
3. Press **F8** to cover or uncover them.
4. Click a covered place to see only that part.

## 6. Planner: a page for each day

![Planner tab](guide/planner-en.png)

Each day has one sheet of grid paper. Choose a day in the calendar on the left; **Today** takes you back to today. **Write now** enters the current time and lets you write beside it. Pages save themselves.

### Working with cells

It works much like a spreadsheet: choose a cell and type. Drag the mouse or press **Shift+arrow** to choose several. Right-click for all functions.

| Button | What it does |
|---|---|
| **Task box** | A box to tick. Click it or press Space when the task is done. |
| **Symbol** | Puts a picture in the cell |
| **Stamp** | The current time, a month calendar, a week plan, or a picture of Claude |
| **Style** | Text styles |
| **Merge** | Joins cells. On joined cells it becomes **Unmerge**. |
| **Lines** | Borders and lines, with a choice of type and color |
| **Highlight** | Colors cells, or the edge of a box |
| **Erase** | Removes all text, lines, colors, pictures and arrows from the chosen cells |
| **Undo**, **Redo** | Take back a change, or make it again |

The Delete key empties cells but keeps lines and joined cells. Use **Erase** to remove everything.

### Mind maps

1. Choose a cell, press **Box** to make a box, and write in it.
2. **Branch** adds a new box to the right, joined by an arrow.
3. To join boxes that are apart, press **Arrow** and click the cell where it should end. Esc cancels.

### Covering cells

Choose cells and press **Shift+F8** to cover them whole. **Uncover the whole page** in the **Cellophane** menu uncovers them all.

### Bullet journal

Use the **Journal** button or a shortcut to put a sign on a line or cell. It works the same way in the Notebook.

| Shortcut | Name | Meaning |
|---|---|---|
| Ctrl+1 | **Task** | To do |
| Ctrl+2 | **Done** | Finished |
| Ctrl+3 | **Moved on** | Moved to a later day |
| Ctrl+4 | **Scheduled** | Planned for a certain date |
| Ctrl+5 | **Dropped** | Will not be done |
| Ctrl+6 | **Event** | An appointment or event |
| Ctrl+7 | **Note** | A remark |
| Ctrl+0 | **No bullet** | Removes the sign |

From the **Journal** menu you can also move open tasks to another day (**Move…**, **Schedule…**), bring in what was left open on earlier days (**Bring…**), and add a **Monthly log** or a six-month plan (**Future log**).

## 7. KRR: the core of a text

![KRR tab](guide/krr.png)

KRR (Knowledge Representation & Reasoning) finds the core words and sentences of a text and shows them as a picture.

1. Pick a text under **Choose a text**: a page, a whole field, your notes, a folder, a lesson, or text you copied.
2. At the top right, choose the kind of picture and the number of words (12, 20 or 30).
3. Click a box to see, on the left, the sentences that contain its word. You can drag the boxes.
4. **Keep as a note** saves the result in `notes/KRR/`. The end of the note, **Techniques**, lists the methods used.

| Picture | What it shows |
|---|---|
| **Knowledge graph** | Facts in the text: what does what |
| **Rhetorical structure** | The role each part plays for another, such as cause, contrast or example. The further left, the closer to the main point. |
| **Semantic network** | Words that appear in the same sentences. The thicker the line, the more often. |
| **Vector embeddings** | Words close in meaning, as they are used in similar contexts |
| **Graph embeddings** | New relations guessed from the facts in the text. Dashed lines with `?` are guesses that are not in the text. |
| **Ontology** | What is a kind of what |

Results are worked out on your computer with rules and statistics, so they can be rough. Compare them with the text. **Read closer with Claude** has Claude read it more carefully; the text is then sent to Anthropic.

## 8. Lessons: lecture transcripts

Lecture transcripts made by Korean Lesson STT appear under **Lessons** in the Library. They are read from `~/Documents/Korean Lessons`; to use another folder, put its path in the environment variable `ARGO_LESSONS`.

- **Write a note** lets you write beside the transcript. If there is a note already, the button says **Open its note**.
- Click a time to open the video at that moment.
- Right-click a lesson or folder to open it in KRR (**Open in KRR**) or to add it to your reviews (**Review this lesson**).

Transcripts are never changed and never sent to Claude. They are made automatically, so they may contain mistakes.

## 9. Review: study with cards

![Review tab](guide/review.png)

### Making cards

1. Under **Pages to learn**, choose the pages to learn by heart. This is the same as **Memorize this page** in the Library.
2. Press **Draft cards with Claude**. The pages are sent to Anthropic.

Cards for lessons are made on your computer, without Claude.

### Reviewing

1. Choose a set of cards at the top left. **All cards** is all of them.
2. Answer in your head first, then press **Space**.
3. Choose how well you remembered.

| Key | Button | When to choose it |
|---|---|---|
| 1 | **Again** | You did not know it |
| 2 | **Hard** | You knew it, but with great effort |
| 3 | **Good** | You knew it |
| 4 | **Easy** | You knew it at once |

Each button says when the card will come back. That is about when your chance of remembering it falls to 90%; the curve below shows this. The chance is an estimate by the FSRS model, not a measurement of your memory.

**NOT VERIFIED** on a card means that nobody has compared it with the original yet. Check it with **Open the source**.

## 10. Health, Claude, Settings, About, timer

### Health

Checks the wiki for problems. Once a week is enough. `[error]` is a problem to fix; `[warning]` is something to look at.

| Label | Meaning |
|---|---|
| `broken-citation` | A link to a source does not work |
| `uncited` | A claim without a source |
| `unverified` | A figure you have not checked yourself yet |
| `stale` | A page last checked long ago |
| `orphan` | A page no other page links to |
| `raw-changed` | An original file has changed |
| `decision-overdue` | A decision whose review date has passed |
| `patient-data` | Something that looks like patient data |

**Run checks again** repeats the checks. **Check contradictions with Claude** looks for pages that contradict each other.

### Claude

Shows Claude's answers and the results of its work. This can take a few minutes; **Stop** ends it. When started from the app, Claude can write only in `wiki/` and `cards/`, and cannot change your notes.

### Settings

| Setting | Choices |
|---|---|
| **Theme** | Rosé Pine, Catppuccin, Gruvbox, System colors |
| **Light or dark** | **Match system**, **Light**, **Dark** |
| **Font** | The font used when **Letters** is **Smooth** |
| **Font size** | 10–28 |
| **Style** | Regular, italic, bold, bold italic |
| **Letters** | **Pixel (Galmuri)** or **Smooth** |

Changes show at once. **Back to the first look** restores the original look.

### About

The **About** button at the top right shows the version, the maker, the address and a QR code.

### Timer

![Timer](guide/timer.png)

The timer is at the bottom of the window, under every tab. It keeps going when you change tabs. While a note fills the screen (F11) it is hidden, but still counts.

| Mode | What it does |
|---|---|
| **Deep work** | 1 hour 30 minutes of work, followed by a 15-minute break that starts by itself. A chime marks the end of each. After the break it stops; press **Start** to begin again. |
| **Count** | Counts the time that passes, from 0. |
| **Metronome** | Counts the time with a ticking sound: 40, 60, 80, 100 or 120 ticks a minute. At 60, each tick is one second. |

Press **Start** to begin, **Pause** to pause and **Reset** to go back to the beginning. Press **Reset** before you change the mode. The mode and speed are remembered, but the time counted is lost when you close the app. The timer stands still while the computer sleeps.

## 11. Keyboard shortcuts

On a Mac, press ⌘ where this table says Ctrl. For F2, F8 and F11 you may have to hold fn.

| Where | Key | What it does |
|---|---|---|
| Notebook | Ctrl+S | Save |
| Notebook | F11 | Show only the note, on the full screen |
| Notebook list | F2 | Rename |
| Notebook list | Delete | Move to trash |
| Notebook, Planner | Ctrl+B / Ctrl+I / Ctrl+M | Bold / italic / highlighted |
| Notebook, Planner | Ctrl+1–7, Ctrl+0 | Bullet journal signs, none |
| Notebook, Planner | F8 | Cover or uncover with cellophane |
| Planner | Shift+F8 | Cover the chosen cells |
| Planner | Arrows, Shift+arrows | Move, choose several cells |
| Planner | Enter, F2 | Go to the next row, edit the cell |
| Planner | Space | Tick a task |
| Planner | Ctrl+C / X / V | Copy / cut / paste |
| Planner | Ctrl+Z, Ctrl+Y | Undo, redo |
| Planner | Delete, Ctrl+Delete | Empty the cells, erase everything |
| Review | Space, 1–4 | Show the answer, rate it |

## 12. Where files are, and backup

| Folder | What is in it |
|---|---|
| `notes/` | Notes you wrote |
| `notes/Planner/` | Planner pages |
| `notes/KRR/` | Notes kept from KRR |
| `wiki/` | Wiki pages written by Claude |
| `raw/` | Original sources. Do not change or delete them. |
| `text/` | Text taken from the originals |
| `cards/`, `review/` | Review cards and their schedule |
| `decisions/` | Your decision log |

The app makes no backups. Copy the whole project folder to another place regularly. `raw/`, `text/`, `notes/`, `decisions/`, `years/` and `review/` are not kept in Git, so Git alone does not back them up.

## 13. Privacy and limits

- Search, review, checks, KRR and text recognition all run on your computer.
- Claude features send what they read to Anthropic.
- **Never enter anything that could identify a patient.** The automatic check finds only record numbers and birth dates, not names.
- A citation does not prove that a claim is right. Compare important points with the original.
- The project folder holds copyrighted sources and your own notes. The Git repository leaves them out; do not make the folder itself public.

## 14. When something goes wrong

| Problem | What to do |
|---|---|
| "Claude Code not found" | Install Claude Code and sign in. |
| Claude stops partway | See the **Claude** tab for the reason. |
| "Not sent" | Something looked like patient data, so nothing was sent. Remove it. |
| A PDF cannot be read | Check that Poppler is installed (see [chapter 1](#1-install-and-start)) and that the PDF has no password. |
| The timer says "no sound" | Check your speakers. On Ubuntu, also type `sudo apt install alsa-utils`. |
| Lessons do not appear | Check where the transcripts are, and `ARGO_LESSONS`. |
| The KRR picture is empty | Choose a longer text or another kind of picture. |
| A new font changes nothing | In **Settings**, set **Letters** to **Smooth**. |
| You want a deleted note back | Restore it from the system trash. |
