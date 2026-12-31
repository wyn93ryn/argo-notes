"""What was kept while the KRR tab was called Extract."""
import json

import argo_notes
from PySide6.QtCore import QSettings


def begin(vault_root, **kept):
    settings = QSettings("argo-notes", "argo-notes")
    settings.clear()
    for name, value in kept.items():
        settings.setValue(name, value)
    settings.sync()
    made = argo_notes.Window()
    return made, made.settings


def test_it_goes_along(window, vault_root):
    old = vault_root / "notes/Extracts"
    (old / "more").mkdir(parents=True)
    (old / "Extract 한글.md").write_text("one")
    (vault_root / "notes/n.md").write_text("[[notes/Extracts/Extract 한글|x]] [[other]]")
    again, settings = begin(vault_root, extract=json.dumps({"view": "ontology", "size": 40}), notebook=["folder:notes/Extracts", "folder:notes/b"],
                            symbols=json.dumps({"folder:notes/Extracts": "whale"}))
    assert not old.exists() and (vault_root / "notes/KRR/Extract 한글.md").read_text() == "one" and (vault_root / "notes/KRR/more").is_dir()
    assert (vault_root / "notes/n.md").read_text() == "[[notes/KRR/Extract 한글|x]] [[other]]"
    assert again.krr.view.currentData() == "ontology" and not settings.contains("extract")
    assert settings.value("notebook") == ["folder:notes/KRR", "folder:notes/b"] and again.remembered("symbols") == {"folder:notes/KRR": "whale"}
    again.close()


def test_nothing_is_replaced(window, vault_root):
    for folder in ("Extracts", "KRR"):
        (vault_root / "notes" / folder).mkdir()
        (vault_root / "notes" / folder / "a.md").write_text(folder)
    again, settings = begin(vault_root, extract=json.dumps({"view": "network"}), krr=json.dumps({"view": "vectors"}))
    assert [(vault_root / f"notes/{x}/a.md").read_text() for x in ("Extracts", "KRR")] == ["Extracts", "KRR"]
    assert again.krr.view.currentData() == "vectors" and not settings.contains("extract")
    again.close()
