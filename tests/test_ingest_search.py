import hashlib
import json

from conftest import lint, run


def ingest(vault, src, slug="gears"):
    return run("ingest.py", src, "--slug", slug, "--title", "Gears", "--published", "2025-01-01",
               "--url", "https://example.org/gears", "--root", vault)


def test_ingest_stores_original_and_record(vault, tmp_path_factory):
    src = tmp_path_factory.mktemp("in") / "gears.md"
    src.write_text("# Gears\n\n## Teeth\n\nA gear has teeth.\n")
    result = ingest(vault, src)
    assert result.returncode == 0, result.stderr
    assert (vault / "raw/gears.md").read_bytes() == src.read_bytes()
    record = (vault / "wiki/sources/gears.md").read_text()
    assert hashlib.sha256(src.read_bytes()).hexdigest() in record
    assert "2025-01-01" in record
    assert "gears" in (vault / "wiki/log.md").read_text()
    assert lint(vault)["errors"] == []


def test_ingest_never_overwrites_raw(vault, tmp_path_factory):
    src = tmp_path_factory.mktemp("in") / "widgets.md"
    src.write_text("different")
    before = (vault / "raw/widgets.md").read_bytes()
    assert ingest(vault, src, "widgets").returncode != 0
    assert (vault / "raw/widgets.md").read_bytes() == before


def test_ingest_refuses_patient_data(vault, tmp_path_factory):
    src = tmp_path_factory.mktemp("in") / "case.md"
    src.write_text("MRN: 0000000\nDOB: 01/02/1970\n")
    assert ingest(vault, src, "case").returncode != 0
    assert not (vault / "raw/case.md").exists()


def search(vault, query):
    result = run("search.py", query, "--root", vault, "--json")
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def test_search_finds_page(vault):
    assert any(hit["file"] == "wiki/a.md" for hit in search(vault, "widget long"))


def test_search_admits_nothing(vault):
    assert search(vault, "photosynthesis") == []
