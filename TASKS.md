# Tasks

Run one task's test with `uv run pytest tests/<file> -k <name>`. Tick only when it passes.

## Pilot (awake)
- [x] 1. `scripts/lint.py`: citations, inference marks, raw hashes. Test: `test_lint.py -k "clean or uncited or inference or broken or raw"`
- [x] 2. `scripts/ingest.py` and `/ingest`. Test: `test_ingest_search.py -k ingest`
- [x] 3. `scripts/search.py` and `/ask`. Test: `test_ingest_search.py -k search`
- [ ] 4. Pilot on one new real source; you compare its claims with the original. Test: your sign-off

## Build (unattended)
- [x] 5. Lint: orphan, stale, unverified, patient data, overdue decisions. Test: `test_lint.py`
- [x] 6. `/lint` command, including a read-through for contradictions. Test: `test_presentation.py -k slash`, with 7 and 8 done
- [x] 7. `scripts/review.py`, card format and `/review`. Test: `test_review.py`
- [x] 8. `scripts/home.py`, decision and page templates. Test: `test_presentation.py -k dashboard`
- [x] 9. Ingest one sample source per field and run all four commands; save output in `docs/demo.md`. Test: `./check.sh` lint step
- [x] 10. One-page `README.md`. Test: `test_presentation.py -k readme`
- [x] 11. Ubuntu desktop app (`app/`, `install.sh`), requested 2026-12-24. Tested by script, not by hand.
- [x] 12. Summaries: `/summarize` and two app buttons, requested 2026-12-26. Tested on a scratch copy through the app code, not by hand; no test in `tests/`.
- [x] 13. Year in review: `scripts/year.py` and `/year`, requested 2026-12-26. Checked on a scratch vault; no test in `tests/`.
- [x] 14. Weekly, monthly and quarterly reviews: `/week`, `/month`, `/quarter`, requested 2026-12-26. Checked on a scratch vault; no test in `tests/`.
- [x] 15. Lessons, editor and `argo-notes://` addresses, requested 2026-12-28. Tests in `app/tests/`, run with `uv run pytest -c /dev/null --rootdir . -p no:cacheprovider -q app/tests`; real windows, browser and Korean typing not tried by hand.
- [x] 16. Symbol for Korean Lesson STT, and a folder tree to manage notes in the Library, requested 2026-12-30. Tests in `app/tests/test_tree.py`; dragging with a real mouse and the real trash not tried by hand.
- [x] 17. A–Z and Z–A button, and categories dragged into another order, requested 2026-12-30. Tests in `app/tests/test_tree.py`; not tried with a real mouse.
- [x] 18. Dragon wing on the mascot; lessons, playlists and wiki pages can be dragged too, requested 2026-12-30. Tests in `app/tests/test_tree.py`, and real mouse drags on a virtual X11 display; not tried on the Wayland desktop.
- [x] 19. Symbols for folders: chosen by right-click, and defaults for the four fields by folder name, requested 2026-12-30. Tests in `app/tests/test_tree.py`.
- [x] 20. Review as pixel cards with the mascot and the forgetting curve, medicine first, requested 2026-12-30. Tests in `app/tests/test_cards.py`; tried with sample cards on a scratch vault only, as no page is marked to learn yet.
- [x] 21. Buttons in the pixel style, smaller wing, mascot on the card's title line, requested 2026-12-30. Tests in `app/tests/test_pixels.py`.
- [x] 22. Windows and notes in pixel style, with colors after Rosé Pine Dawn and Moon by the system setting, requested 2026-12-30. Tests in `app/tests/test_theme.py`.
- [x] 23. Folder symbols of classic documents (7) and sea life (8), requested 2026-12-30. Tests in `app/tests/test_tree.py`.
- [x] 24. Finer pixel art in the manner of HD-2D games: shaded mascot and symbols, finer frames, cards with light, a sea behind the head of the Library, requested 2026-12-30. Tests in `app/tests/test_hd.py`.
- [x] 25. Pixel symbols in notes and pages, with a Symbol button in the editor; Claude's creature in the Claude tab, requested 2026-12-30. Tests in `app/tests/test_marks.py`.
- [x] 26. A simpler, cuter mascot in flat 2D pixels, requested 2026-12-30. Test in `app/tests/test_hd.py`.
- [x] 27. Notes are edited in live style: they look finished while one writes, requested 2026-12-30. Tests in `app/tests/test_live.py`.
- [x] 28. All pixel art in one mood: figures as simple as the mascot, in a world with the depth and light of HD-2D, requested 2026-12-30. Tests in `app/tests/test_hd.py`.
- [x] 29. PDFs, also scanned ones, are read (OCR on this computer) and summarized into a page in the Library, requested 2026-12-30. Tests in `app/tests/test_ocr.py`.
- [x] 30. Notebook tab for the notes, moved out of the Library, with Read, Live and Code; notes, also several at once, are sent to the Library, requested 2026-12-30. Tests in `app/tests/test_notebook.py`.
- [x] 31. Settings tab for theme, light or dark, font, size and style, with four themes that follow the system, requested 2026-12-30. Tests in `app/tests/test_settings.py`.
- [x] 32. Planner tab after the Hobonichi Techo: a page a day on grid paper with hours, to-dos and notes, beside a month calendar, requested 2026-12-30. Tests in `app/tests/test_planner.py`.
- [x] 33. Extract tab: core words and sentences, with a choice of knowledge graph, rhetorical structure or semantic (co-occurrence) network, requested 2026-12-30. Tests in `app/tests/test_krr_analysis.py`.
- [x] 34. Light or dark by the desktop's own switch, with Rosé Pine Dawn as the light half of Rosé Pine and System colors, requested 2026-12-30. Tests in `app/tests/test_desktop.py`.
- [x] 35. Planner: symbols after the Hobonichi Techo on any square of the grid, by right click, requested 2026-12-30. Tests in `app/tests/test_stamps.py`.
- [x] 36. Planner as a sheet of cells instead of the Hobonichi page: choosing by drag or Shift+arrows, task boxes, symbols, merging and lines of five types, requested 2026-12-31. Tests in `app/tests/test_planner.py` and `test_sheet.py`. Replaces 32 and 35, but for the calendar and the pictures.
- [x] 37. Cellophane: hides text by its style (bold, italic, struck out, marked, four colors) in the Notebook and the Planner, and styles to give a text, requested 2026-12-31. Tests in `app/tests/test_film.py`.
- [x] 38. Planner: boxes and arrows for mind maps, highlighted squares and edges of boxes, and stamps (time label, calendar, week planner, Claude), requested 2026-12-31. Tests in `app/tests/test_map.py`.
- [x] 39. Links, checks, counts and extracts follow changes; lessons and their folders are extracted and reviewed; files are copied to the Library with related ones, requested 2026-12-31. Tests in `app/tests/test_linked.py`.
- [x] 40. About button: title, version, maker's GitHub name, repository address and QR code, requested 2026-12-31. Tests in `app/tests/test_about.py`.
- [x] 41. The Extract tab is named KRR; vector embeddings, graph embeddings (neuro-symbolic) and ontology, each with a summary; whole fields and folders, requested 2026-12-31. Tests in `app/tests/test_krr_techniques.py`.
- [x] 42. Cellophane over whole squares of the planner's grid, chosen ones or those with a hidden style, requested 2026-12-31. Tests in `app/tests/test_covers.py`.
- [x] 43. Erase in the planner: takes everything out of the chosen squares, requested 2026-12-31. Tests in `app/tests/test_erase.py`.
- [x] 44. Bullet journal in the Notebook and the planner, requested 2026-12-31. Tests in `app/tests/test_journal.py`.
- [x] 45. One order and one naming: app/ in folders (look, markup, library, notebook, planner, krr, tabs), the window split by tab, Extract named KRR everywhere, requested 2026-12-31. Tests in `app/tests/test_krr_name.py`.
- [x] 46. True pixel letters (Galmuri) in the whole app, always at a size at which they are sharp, requested 2026-12-31. Tests in `app/tests/test_letters.py`.
- [x] 47. Tabs of one width, with larger bold letters, requested 2026-12-31. Tests in `app/tests/test_pixels.py`.
- [x] 48. A note kept from KRR ends with the techniques used; KRR pictures, dialogs, splitters, drop marks and the Health report drawn in pixels like the rest, requested 2026-12-31. Tests in `app/tests/test_krr_techniques.py` and `app/tests/test_letters.py`.
- [x] 49. Narrower tabs, so that one or two more fit beside them, requested 2026-12-31. Tests in `app/tests/test_pixels.py`.
- [x] 50. User guide in Korean, `docs/user-guide-ko.md`, requested 2026-12-31.
- [x] 51. Timer under all tabs: deep work (1 h 30 min, then a break of 15 min), count, and metronome with ticks, requested 2026-12-31. Tests in `app/tests/test_timer.py`; the ticks were not listened to.
- [x] 52. User guide in English, `docs/user-guide-en.md`, and the Korean one brought up to date with the timer; both also as PDF, requested 2026-12-31.
- [x] 53. Code and folders tidied before GitHub, and the name pkm replaced by argo-notes: start with `uv run app/argo_notes.py`, requested 2026-12-31. No new tests; all in `app/tests/` pass.
- [x] 54. Argo on macOS 15 and later and on 64-bit Windows 10 and 11, requested 2026-12-31: `install.sh`, `install.ps1`, and `.github/workflows/test.yml`, which runs `app/tests/` on Ubuntu, macOS and Windows, and installs and opens Argo there. The sounds were not listened to.
