import re
import shutil
import subprocess
import sys

from conftest import REPO, run


def test_pixel_art_is_reproducible(tmp_path):
    shutil.copytree(REPO / "scripts", tmp_path / "scripts")
    subprocess.run([sys.executable, "scripts/pixel_art.py"], cwd=tmp_path, check=True)
    fills = set()
    for name in ("mascot", "ai", "humanities", "medicine", "navigation"):
        made = (tmp_path / f"assets/pixel/{name}.svg").read_text()
        assert made == (REPO / f"assets/pixel/{name}.svg").read_text()
        fills |= set(re.findall(r'fill="(#\w+)"', made))
    assert len(fills) <= 8


def test_dashboard(vault):
    result = run("home.py", "--root", vault, "--today", "2026-12-23")
    assert result.returncode == 0, result.stderr
    home = (vault / "home.md").read_text()
    assert "assets/pixel/mascot.svg" in home
    for field in ("ai", "humanities", "medicine", "navigation"):
        assert f"assets/pixel/{field}.svg" in home


def test_readme():
    text = (REPO / "README.md").read_text()
    assert len(text.split()) <= 600
    assert "assets/pixel/mascot.svg" in text
    for command in ("/ingest", "/ask", "/lint", "/review"):
        assert command in text


def test_slash_commands():
    for name, script in (("ingest", "ingest.py"), ("ask", "search.py"),
                         ("lint", "lint.py"), ("review", "review.py")):
        assert script in (REPO / f".claude/commands/{name}.md").read_text()
