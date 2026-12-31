"""Lessons written by Korean Lesson STT, and the notes made from them. Transcripts are only read."""
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import vault

ID = re.compile(r"[\w-]{11}", re.ASCII)
DEVICE = re.compile(r"con|prn|aux|nul|(?:com|lpt)[0-9¹²³]", re.IGNORECASE)


@dataclass(frozen=True)
class Lesson:
    id: str
    title: str
    playlist: str
    url: str
    path: Path


def folder():
    return Path(os.environ.get("ARGO_LESSONS") or "~/Documents/Korean Lessons").expanduser()


def _lesson(path):
    """The lesson in this file, or None if it is not one or cannot be read."""
    try:
        if not path.is_file():
            return None
        with path.open("rb") as file:
            head = file.read(4096).decode("utf-8", errors="replace").replace("\r\n", "\n")
    except OSError:
        return None
    fields = vault.frontmatter(head)[0]
    url = fields.get("url", "")
    video = re.search(r"[?&]v=([\w-]{11})(?![\w-])", url, re.ASCII)
    if not video:
        return None
    return Lesson(video[1], fields.get("title") or path.stem, fields.get("playlist", ""), url, path)


def lessons(where):
    """By playlist, then file name. STT puts a file in the folder itself or in one per playlist, which can be
    inside folders of the user's own."""
    # The second also looks in a folder that is a link, which ** does not follow.
    paths = [p for p in {p for pattern in ("**/*.md", "*/*.md") for p in Path(where).glob(pattern)}
             if not any(part.startswith(".") for part in p.relative_to(where).parts)]
    found = filter(None, map(_lesson, paths))
    return sorted(found, key=lambda x: (x.playlist, x.path.name, x.path))


def arranged(found, places):
    """Rows for the tree: depth, label, "playlist" or "lesson", and name or id.

    places holds what the user moved: "lesson:<id>" or "playlist:<name>" -> the playlist it is in, or "" for none.
    """
    names = {x.playlist for x in found if x.playlist}

    def above(row, usual):
        name = places.get(row, usual)
        return name if name == "" or name in names else usual

    def within(name):
        """The playlists around this one, itself first. Any that would hold itself is left where STT has it."""
        chain = [name]
        while (name := above(f"playlist:{name}", "")) and name not in chain:
            chain.append(name)
        return chain, bool(name)

    def rows(parent, depth):
        out = []
        for name in sorted(names):
            chain, circle = within(name)
            if (chain[1] if len(chain) > 1 and not circle else "") == parent:
                out += [(depth, name, "playlist", name), *rows(name, depth + 1)]
        return out + [(depth, x.title, "lesson", x.id) for x in found if above(f"lesson:{x.id}", x.playlist) == parent]
    return rows("", 1)


def find(where, id):
    return next((x for x in lessons(where) if x.id == id), None)


def lesson_id(note_text):
    value = vault.frontmatter(note_text)[0].get("lesson", "")
    return value if ID.fullmatch(value) else None


def written(root):
    """Lesson id -> its note under root/notes; the first by path if there are several."""
    notes, found = Path(root) / "notes", {}
    for path in sorted(notes.rglob("*.md")):
        if any(part.startswith(".") for part in path.relative_to(notes).parts):
            continue
        try:
            id = lesson_id(vault.read(path)) if path.is_file() else None
        except OSError:
            continue
        if id:
            found.setdefault(id, path)
    return found


def _video(id):
    return f"https://www.youtube.com/watch?v={id}"


def one_line(title):
    """The title as it can stand between quotes in a note's header."""
    return " ".join(title.split()).replace('"', "'")


def new_note(lesson, today):
    title = one_line(lesson.title)
    label = title.replace("[", "(").replace("]", ")")
    return (f'---\ntitle: "{title}"\nlesson: {lesson.id}\ncreated: {today}\n---\n\n# {title}\n\n\n\n'
            f"## References\n\n- [{label}]({_video(lesson.id)})\n")


def file_name(title):
    """A name that [[links]] can hold and Patio does not skip; empty if nothing of the title can be used."""
    name = " ".join(re.sub(r'[\\/:*?"<>|#^\[\]\x00-\x1f\x7f-\x9f]', " ", title).split()).lstrip("._ ")
    name = name.encode()[:200].decode(errors="ignore").strip()  # a file name holds 255 bytes
    if sys.platform == "win32":  # there no name ends with a dot, and some names are those of devices
        name = name.rstrip(". ")
        name += "_" if DEVICE.fullmatch(name.partition(".")[0].strip()) else ""
    return name


def note_path(root, title, folder="notes"):
    """A free path for a note in this folder of the vault."""
    name = file_name(title) or "Lesson"
    notes = Path(root) / folder
    path, number = notes / f"{name}.md", 1
    while path.exists() or path.is_symlink():
        number += 1
        path = notes / f"{name} {number}.md"
    return path


def transcript(text, id):
    """The lesson without its header; the time of each heading and paragraph links into the video."""
    def link(time):
        hours, minutes, seconds = map(int, time.split(":"))
        return f"[{time}]({_video(id)}&t={hours * 3600 + minutes * 60 + seconds}s)"

    body = vault.frontmatter(text)[1]
    body = re.sub(r"^## (\d+:\d\d:\d\d)(?!\S)", lambda m: f"## {link(m[1])}", body, flags=re.MULTILINE)
    return re.sub(r"^\*\*(\d+:\d\d:\d\d)\*\*(?!\S)", lambda m: link(m[1]), body, flags=re.MULTILINE)
