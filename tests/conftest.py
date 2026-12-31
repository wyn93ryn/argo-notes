"""Shared fixtures: a tiny throwaway vault and a script runner."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
RAW_TEXT = "# Widgets\n\n## Size\n\nA widget is 3 cm long.\n"


def run(script, *args):
    return subprocess.run([sys.executable, str(REPO / "scripts" / script), *map(str, args)],
                          capture_output=True, text=True, cwd=REPO, timeout=120, check=False)


def page(body, *, field="humanities", checked="2026-12-01", memorize="false"):
    return (f"---\ntitle: T\ntags: [field/{field}]\ntype: concept\nsources: [widgets]\n"
            f"created: 2026-12-01\nlast_checked: {checked}\nmemorize: {memorize}\n---\n\n# T\n\n{body}\n")


CITE = "[^a]: [[text/widgets#Size|Widgets, Size]]"


def lint(root, today="2026-12-23"):
    result = run("lint.py", "--root", root, "--today", today, "--json")
    assert result.stdout, result.stderr
    report = json.loads(result.stdout)
    assert result.returncode == (1 if report["errors"] else 0)
    return report


def codes(report, key="errors"):
    return {item["code"] for item in report[key]}


@pytest.fixture
def vault(tmp_path):
    for d in ("raw", "text", "wiki/sources", "notes", "decisions", "cards", "review"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "raw/widgets.md").write_text(RAW_TEXT)
    (tmp_path / "text/widgets.md").write_text(RAW_TEXT)
    digest = hashlib.sha256(RAW_TEXT.encode()).hexdigest()
    (tmp_path / "wiki/sources/widgets.md").write_text(
        f"---\ntype: source\ntitle: Widgets\nfile: raw/widgets.md\nsha256: {digest}\n---\n")
    (tmp_path / "wiki/a.md").write_text(page(f"A widget is 3 cm long.[^a]\n\nSee [[b]].\n\n{CITE}"))
    (tmp_path / "wiki/b.md").write_text(page(f"Widgets are long.[^a]\n\nSee [[a]].\n\n{CITE}"))
    return tmp_path
