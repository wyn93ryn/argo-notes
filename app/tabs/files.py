"""Managing notes/. A file is a path in the vault, such as "notes/a/b.md"."""
import os
from datetime import date
from pathlib import Path

from library import lessons
from library.tree import VALUE, renamed
from notebook import notes
from notebook.editor import reason
from PySide6.QtWidgets import QInputDialog

import review
from tabs import common
from tabs.common import count_of


class Files:
    def put_down(self, file):
        """Save and leave the note in the editor if it is this file or in this folder. False: the user stays in it."""
        self.spot = None
        if self.editing() and self.note.is_relative_to(common.ROOT / file):
            text = self.editor.text
            self.spot = text.document().characterCount() - text.textCursor().position()
            return self.editor.leave()
        return True

    def take_up(self):
        """Show the note anew after its file was changed, moved or removed."""
        if not self.note:
            return
        if not self.note.is_file() or not self.editing():
            self.show_again()
            return
        self.load(self.note)
        if self.spot:
            cursor = self.editor.text.textCursor()
            cursor.setPosition(max(self.editor.text.document().characterCount() - self.spot, 0))
            self.editor.text.setTextCursor(cursor)
            self.editor.text.centerCursor()

    def own_selected(self):
        """The selected file if it can be renamed, moved or removed, else nothing. That is done one at a time."""
        file = self.selected_file()
        return file if file.startswith("notes/") and len(self.notes_tree.selectedItems()) == 1 else ""

    def fill_menu(self, menu, file, holder=None):
        """What can be done with this file, and with a row that holds others, as "kind:value". The tree may be filled again before one is chosen, so it is not asked."""
        self.start_menu(menu, holder)
        menu.addAction("New note…", lambda: self.new_note(file))
        menu.addAction("New folder…", lambda: self.new_folder(file))
        menu.addSeparator()
        chosen = [x.data(0, VALUE) for x in self.notes_tree.selectedItems()]
        several = file in chosen and len(chosen) > 1
        files = self.notes_in(chosen if several else [file])
        send = menu.addMenu("Send to Library")
        self.fill_send(send, files)
        send.setEnabled(bool(files))
        if several or not file.endswith(".md"):
            pages = files if several else self.pages_in(f"folder:{file}")
            menu.addAction(f"Open these {len(pages)} notes in KRR" if several else f"Open this folder in KRR ({count_of(len(pages), 'note')})",
                           lambda: self.krr_files("My notes" if several or file == "notes" else Path(file).name, pages)).setEnabled(bool(pages))
        else:
            menu.addAction("Open in KRR", lambda: self.krr_file(file))
        menu.addSeparator()
        own = file.startswith("notes/") and not several
        menu.addAction("Rename…", lambda: self.rename(file)).setEnabled(own)
        goals = menu.addMenu("Move to")
        for depth, label, kind, folder in [(0, "My notes", "folder", "notes"), *notes.listed(common.ROOT)]:
            if kind == "folder" and folder != file.rpartition("/")[0] and not f"{folder}/".startswith(f"{file}/"):
                goals.addAction("    " * depth + label.replace("&", "&&"),
                                lambda folder=folder: self.move_file(file, folder))
        goals.setEnabled(own and not goals.isEmpty())
        menu.addAction("Move to trash…", lambda: self.trash(file)).setEnabled(own)

    def folder_of(self, file):
        """Where something new goes when this file is selected."""
        if file != "notes" and not file.startswith("notes/"):
            return "notes"
        return file if (common.ROOT / file).is_dir() else file.rpartition("/")[0]

    def ask_name(self, title, question, name=""):
        """The name typed, or nothing."""
        text, given = QInputDialog.getText(self, title, question, text=name)
        return text.strip() if given else ""

    def new_note(self, file):
        """A draft beside this file or in this folder. The first Save makes the file."""
        folder = self.folder_of(file)
        name = self.ask_name("New note", f"Name of the new note in “{self.folder_label(folder)}”:")
        if name and self.editor.leave():
            self.show_editor(lessons.note_path(common.ROOT, name, folder), None, notes.draft(name, date.today()))

    def new_folder(self, file):
        folder = self.folder_of(file)
        if name := self.ask_name("New folder", f"Name of the new folder in “{self.folder_label(folder)}”:"):
            self.change(lambda: notes.new_folder(common.ROOT, folder, name), "Not made")

    def rename(self, file):
        path = common.ROOT / file
        try:
            old = path.name if path.is_dir() else notes.title(path)
        except OSError as error:
            self.tell(f"Not renamed: {reason(error)}.")
            return
        name = self.ask_name("Rename", "New name:", old)
        if name and name != old:
            self.change(lambda: notes.rename(common.ROOT, file, name), "Not renamed", file)

    def move_file(self, file, folder):
        self.change(lambda: notes.move(common.ROOT, file, folder), "Not moved", file)

    def trash(self, file):
        path = common.ROOT / file
        what = f"“{path.name}”"
        if path.is_dir() and not path.is_symlink():
            count = sum(len(files) for _, _, files in os.walk(path))
            what = f"the folder {what} and the {count} file{'' if count == 1 else 's'} in it"
        if self.choose(f"Move {what} to the trash?", ["Move to trash", "Cancel"]) == "Move to trash":
            self.change(lambda: notes.trash(common.ROOT, file), "Not moved to the trash", file)

    def folder_label(self, folder):
        return "My notes" + folder.removeprefix("notes").replace("/", " / ")

    def change(self, act, problem, old=None):
        """Change something in notes/. act returns the new path, or None if the old one is gone. Links to it follow."""
        self.tell("")
        linked = notes.linked_from(common.ROOT, old, True) if old else []
        open_ = next((x for x in [old, *linked] if self.note and self.note.is_relative_to(common.ROOT / x)), old)
        if old and (not self.put_down(open_) or linked and self.planner.dirty and not self.planner.leave()):
            return
        alone = bool(old) and len(notes.named(common.ROOT, Path(old).stem)) == 1
        new = None
        try:
            new = act()
        except (OSError, ValueError) as error:
            self.tell(f"{problem}: {reason(error)}.")
        mine = bool(old and self.note and self.note.is_relative_to(common.ROOT / open_))
        said = self.move_links(old, new, alone) if new and old and new != old else ""
        if not new and linked and not os.path.lexists(common.ROOT / old):
            said = f"These pages still link to it: {', '.join(linked[:5])}{' and others' if linked[5:] else ''}."
        if new and old:
            self.notes_tree.moved(old, new)
            self.settings.setValue("notebook", sorted(self.notes_tree.changed))
            self.remember("symbols", {renamed(x, old, new): y for x, y in self.remembered("symbols").items()})
            for shown in ("page", "note"):
                path = getattr(self, shown)
                if path and path.is_relative_to(common.ROOT / old):
                    setattr(self, shown, common.ROOT / new / path.relative_to(common.ROOT / old))
            if f"{self.krr.source}/".startswith(f"{old}/"):
                self.krr.source = new + self.krr.source[len(old):]
        elif old and not os.path.lexists(common.ROOT / old):  # a later folder with this name starts afresh
            self.remember("symbols", {x: y for x, y in self.remembered("symbols").items()
                                      if renamed(x, old, "") == x})
        if mine:
            self.take_up()
        self.update_list()
        if new:
            self.notes_tree.show_row("page" if new.endswith(".md") and (common.ROOT / new).is_file() else "folder", new)
        if self.page and self.page.is_relative_to(common.ROOT / "notes") and not self.page.exists():
            self.page, self.sources = None, {}
            self.viewer.clear()
            self.memorize.setEnabled(False)
        self.show_buttons()
        if said:
            self.tell(said)

    def move_links(self, old, new, alone):
        """Let every link to a note or folder follow it: what to say about it."""
        cards = review.cards(common.ROOT)
        changed, failed = notes.relink(common.ROOT, old, new, alone)
        if any(x.startswith("cards/") for x in changed):
            review.relinked(common.ROOT, cards)
        said = [f"Links to it were updated in {count_of(len(changed), 'page')}."] if changed else []
        if failed:
            said.append(f"Links to it could not be updated in: {', '.join(failed[:5])}{' and others' if failed[5:] else ''}.")
        return " ".join(said)
