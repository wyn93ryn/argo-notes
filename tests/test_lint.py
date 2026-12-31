from conftest import CITE, REPO, codes, lint, page


def test_clean_vault_passes(vault):
    assert lint(vault)["errors"] == []


def test_uncited_claim(vault):
    (vault / "wiki/a.md").write_text(page(f"A widget is 3 cm long.\n\nSee [[b]].[^a]\n\n{CITE}"))
    assert "uncited" in codes(lint(vault))


def test_inference_needs_no_citation(vault):
    body = f"Widgets are long.[^a]\n\nInference: they may not fit.\n\n> [!note] Inference\n> See [[b]].\n\n{CITE}"
    (vault / "wiki/a.md").write_text(page(body))
    assert lint(vault)["errors"] == []


def test_broken_citation(vault):
    (vault / "wiki/a.md").write_text(page("Long.[^a]\n\n[[b]] matters.[^a]\n\n[^a]: [[text/widgets#Weight|x]]"))
    assert "broken-citation" in codes(lint(vault))


def test_edited_raw_is_caught(vault):
    (vault / "raw/widgets.md").write_text("changed")
    assert "raw-changed" in codes(lint(vault))


def test_orphan(vault):
    (vault / "wiki/c.md").write_text(page(f"Alone.[^a]\n\n{CITE}"))
    assert "orphan" in codes(lint(vault), "warnings")


def test_stale_medicine_after_six_months(vault):
    body = f"Long.[^a]\n\nSee [[b]].[^a]\n\n{CITE}"
    (vault / "wiki/a.md").write_text(page(body, field="medicine", checked="2026-01-01"))
    assert "stale" in codes(lint(vault), "warnings")


def test_law_goes_stale_but_history_does_not(vault):
    body = f"Long.[^a]\n\nSee [[b]].[^a]\n\n{CITE}"
    old = page(body, checked="2026-01-01")
    (vault / "wiki/a.md").write_text(old)
    assert "stale" not in codes(lint(vault), "warnings")
    (vault / "wiki/a.md").write_text(old.replace("field/humanities", "field/humanities, topic/law"))
    assert "stale" in codes(lint(vault), "warnings")


def test_unverified_threshold_is_listed(vault):
    (vault / "wiki/a.md").write_text(page(f"Limit 3 cm. ⚠️ verify [^a]\n\nSee [[b]].[^a]\n\n{CITE}"))
    assert "unverified" in codes(lint(vault), "warnings")


def test_patient_identifiers(vault):
    (vault / "notes/case.md").write_text("MRN: 0000000\nDOB: 01/02/1970\n")
    assert "patient-data" in codes(lint(vault))


def test_overdue_decision(vault):
    (vault / "decisions/x.md").write_text("---\nreview_date: 2026-01-01\n---\n\n## Choice\nA\n")
    assert "decision-overdue" in codes(lint(vault), "warnings")


def test_real_repo_has_no_errors():
    assert lint(REPO)["errors"] == []
