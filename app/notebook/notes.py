"""The user's own notes and their folders. Files are named by their path in the vault, such as "notes/a/b.md".

Nothing is replaced, and nothing is removed except to the trash. What cannot be done raises OSError or ValueError.
"""
import os
import re
from pathlib import Path

import vault
from library import lessons
from PySide6.QtCore import QFile

from notebook.editor import write

LINK = re.compile(r"\[\[([^\]|#]+)")


def listed(root, folder="notes", depth=1):
    """Rows for the tree: depth, label, "folder" or "page", and path. Folders come first; hidden files are left out."""
    try:
        entries = sorted(x for x in (Path(root) / folder).iterdir() if not x.name.startswith("."))
    except OSError:
        return []
    folders, pages = [], []
    for path in entries:
        file = f"{folder}/{path.name}"
        if path.is_dir():
            if not path.is_symlink():
                folders += [(depth, path.name, "folder", file), *listed(root, file, depth + 1)]
        elif path.name.endswith(".md"):
            try:
                pages.append((depth, title(path), "page", file))
            except OSError:  # such as a link to nothing
                continue
    return folders + pages


def title(path):
    return vault.frontmatter(vault.read(path))[0].get("title") or path.stem


def draft(name, today):
    name = lessons.one_line(name)
    return f'---\ntitle: "{name}"\ncreated: {today}\n---\n\n# {name}\n\n\n\n'


def linked_from(root, file, renamed):
    """The pages with a [[link]] that breaks when this note or folder gets another path."""
    name = file.removesuffix(".md")
    found = []
    for folder in ("notes", "wiki", "decisions", "cards"):
        for path in sorted((Path(root) / folder).rglob("*.md")):
            try:
                targets = {x.strip().removesuffix(".md") for x in LINK.findall(vault.read(path))}
            except OSError:
                continue
            if any(x == name or x.startswith(f"{file}/") or (renamed and x == Path(name).name and file != name)
                   for x in targets):
                found.append(path.relative_to(root).as_posix())
    return found


def relink(root, old, new, alone):
    """Point the links to a note or folder to its new path: (pages changed, pages that could not be).

    alone: no other page had this note's name, so that a link by name alone meant it.
    """
    was, now, folder = old.removesuffix(".md"), new.removesuffix(".md"), not new.endswith(".md")
    changed, failed = [], []

    def link(match):
        name = match[2].strip()
        bare, end = (name[:-3], ".md") if name.endswith(".md") else (name, "")
        if bare == was:
            goal = now
        elif folder and name.startswith(f"{old}/"):
            return f"{match[1]}{new}{name[len(old):]}{match[3]}"
        elif alone and not folder and bare == Path(was).name and Path(was).name != Path(now).name:
            goal = Path(now).name if len(named(root, Path(now).name)) == 1 else now
        else:
            return match[0]
        return f"{match[1]}{goal}{end}{match[3]}"
    for area in ("notes", "wiki", "decisions", "cards"):
        for path in sorted((Path(root) / area).rglob("*.md")):
            try:
                before = path.read_bytes()
                after = re.sub(r"(\[\[\s*)([^\]|#]+?)(\s*(?=[\]|#]))", link, before.decode()).encode()
                if after == before:
                    continue
                done = not path.is_symlink() and write(path, after, before)
            except (OSError, ValueError):  # also text that is not UTF-8
                done = False
                if not path.is_file():
                    continue
            (changed if done else failed).append(path.relative_to(root).as_posix())
    return changed, failed


def named(root, name):
    """The pages that a link by this name alone can mean."""
    found = [f"wiki/{x}{name}.md" for x in ("", "sources/") if (Path(root) / f"wiki/{x}{name}.md").is_file()]
    return found + [file for _, _, kind, file in listed(root) if kind == "page" and Path(file).stem == name]


def goal(root, name):
    """The file in the vault that [[name]] leads to, or None."""
    name = name.strip()
    if not name or ".." in name.split("/") or name.startswith("/"):
        return None
    for file in (name, f"{name}.md", f"notes/{name}", f"notes/{name}.md"):
        if file.startswith(("notes/", "wiki/", "decisions/", "raw/", "text/")) and (Path(root) / file).is_file():
            return file
    return next(iter(named(root, name.removesuffix(".md"))), None)


def _name(text):
    if not (name := lessons.file_name(text)):
        raise ValueError("this name has no letters that a file name can hold")
    return name


def _put(root, file, target):
    """Give the file or folder this path; the path in the vault is returned."""
    path, goal = Path(root) / file, Path(root) / target
    if path.is_symlink():
        raise ValueError("it is a link to another place; use the file manager")
    if os.path.lexists(goal):
        raise ValueError(f"“{goal.name}” is already there")
    os.rename(path, goal)
    return target


def new_folder(root, folder, name):
    file = f"{folder}/{_name(name)}"
    try:
        (Path(root) / file).mkdir(parents=True)
    except FileExistsError:
        raise ValueError(f"“{Path(file).name}” is already there") from None
    return file


def move(root, file, folder):
    if folder == file or folder.startswith(f"{file}/"):
        raise ValueError("a folder cannot go into itself")
    target = f"{folder}/{Path(file).name}"
    return file if target == file else _put(root, file, target)


def rename(root, file, name):
    """A note gets the new name as file name, and as title if it has one. The rest of its text stays."""
    path, note = Path(root) / file, not (Path(root) / file).is_dir()
    target = f"{Path(file).parent.as_posix()}/{_name(name)}" + (".md" if note else "")
    if target != file:
        file = _put(root, file, target)
        path = Path(root) / file
    if note:
        old = path.read_bytes()
        if header := re.match(rb"---\r?\n(.*?)\r?\n---\r?\n", old, re.DOTALL):
            line = f'title: "{lessons.one_line(name)}"'.encode()
            fields = re.sub(rb"^title:[^\r\n]*", lambda _: line, header[1], count=1, flags=re.MULTILINE)
            new = old[:header.start(1)] + fields + old[header.end(1):]
            if new != old and not write(path, new, old):
                raise ValueError("its title was not changed, as another program changed the file")
    return file


def shelved(root):
    """The notes sent to the Library: {file: field}. A line "library: medicine" in the note's header says so."""
    found = {}
    for _, _, kind, file in listed(root):
        if kind == "page":
            field = vault.frontmatter(vault.read(Path(root) / file))[0].get("library", "").casefold()
            if field in vault.FIELDS:
                found[file] = field
    return found


def shelve(root, file, field):
    """Send a note to this field of the Library, or with "" take it out. Only that line of its header changes."""
    path = Path(root) / file
    if path.is_symlink():
        raise ValueError("it is a link to another place")
    old = path.read_bytes()
    end = b"\r\n" if b"\r\n" in old else b"\n"
    line = b"library: " + field.encode() + end if field else b""
    if header := re.match(rb"---\r?\n(.*?\r?\n)---\r?\n", old, re.DOTALL):
        fields, found = re.subn(rb"^library:[^\n]*\n", lambda _: line, header[1], count=1, flags=re.MULTILINE)
        if not found:
            fields += line
        # A header that held nothing else came with the line, and goes with it
        new = old[:header.start(1)] + fields + old[header.end(1):] if fields else old[header.end():]
    elif old.startswith((b"---", b"\xef\xbb\xbf")):
        raise ValueError("its header cannot be read")
    else:
        new = b"---" + end + line + b"---" + end + old if field else old
    if new != old and not write(path, new, old):
        raise ValueError("another program changed the file")


def trash(root, file):
    done = QFile.moveToTrash(str(Path(root) / file))
    if not (done[0] if isinstance(done, tuple) else done):
        raise ValueError("the system's trash did not take it")
