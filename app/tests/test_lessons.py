import sys
from datetime import date
from pathlib import Path

from library import lessons


def add(where, name, title, video, playlist=""):
    path = where / name
    path.parent.mkdir(parents=True, exist_ok=True)
    extra = f'playlist: "{playlist}"\n' if playlist else ""
    path.write_text(f'---\ntitle: "{title}"\nurl: "https://www.youtube.com/watch?v={video}"\n{extra}---\n',
                    encoding="utf-8")
    return path


def test_reads_lessons_and_skips_other_files(lesson_folder):
    (lesson_folder / "plain.md").write_text("# no header")
    (lesson_folder / ".x.part").write_text("")
    assert [(x.id, x.title, x.playlist) for x in lessons.lessons(lesson_folder)] == [("abcdefghijk", "파이썬 1강", "Python")]
    assert lessons.lessons(lesson_folder / "missing") == []


def test_lesson_keeps_its_address_and_file(lesson_folder):
    [lesson] = lessons.lessons(lesson_folder)
    assert lesson.url == "https://www.youtube.com/watch?v=abcdefghijk"
    assert lesson.path == lesson_folder / "Python/파이썬 1강.md"
    assert lessons.find(lesson_folder, "zzzzzzzzzzz") is None


def test_lessons_are_ordered_by_playlist_then_file_name(lesson_folder):
    add(lesson_folder, "z.md", "no playlist", "zzzzzzzzzzz")
    add(lesson_folder, "Python/가.md", "first", "ggggggggggg", "Python")
    assert [(x.playlist, x.path.name) for x in lessons.lessons(lesson_folder)] == [
        ("", "z.md"), ("Python", "가.md"), ("Python", "파이썬 1강.md")]


def test_lessons_are_found_in_folders_inside_folders(lesson_folder, tmp_path):
    add(lesson_folder, "AI/1주/Vision/a.md", "deep", "ddddddddddd", "Vision")
    add(lesson_folder, "AI/.trash/b.md", "hidden", "hhhhhhhhhhh")
    add(tmp_path / "elsewhere", "c.md", "linked", "ccccccccccc")
    (lesson_folder / "link").symlink_to(tmp_path / "elsewhere")
    (lesson_folder / "AI/loop").symlink_to(lesson_folder)
    assert [x.id for x in lessons.lessons(lesson_folder)] == ["ccccccccccc", "abcdefghijk", "ddddddddddd"]


def test_bad_files_do_not_hide_the_others(lesson_folder):
    (lesson_folder / "binary.md").write_bytes(b"\xff\xfe\x00\x81")
    (lesson_folder / "folder.md").mkdir()
    (lesson_folder / "gone.md").symlink_to(lesson_folder / "nowhere")
    add(lesson_folder, "short.md", "bad id", "abc")
    add(lesson_folder, ".hidden.md", "hidden", "hhhhhhhhhhh")
    locked = add(lesson_folder, "locked.md", "locked", "lllllllllll")
    locked.chmod(0)
    add(lesson_folder, "latin.md", "ok", "kkkkkkkkkkk").open("ab").write(b"\xff")
    try:
        assert [x.id for x in lessons.lessons(lesson_folder)] == ["kkkkkkkkkkk", *(["lllllllllll"] if sys.platform == "win32" else []), "abcdefghijk"]  # no such rights there
    finally:
        locked.chmod(0o600)


def test_folder_comes_from_the_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("ARGO_LESSONS", str(tmp_path))
    assert lessons.folder() == tmp_path
    monkeypatch.delenv("ARGO_LESSONS")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    assert lessons.folder() == tmp_path / "Documents/Korean Lessons"


def test_new_note_names_its_lesson(lesson_folder):
    text = lessons.new_note(lessons.find(lesson_folder, "abcdefghijk"), date(2026, 12, 28))
    assert text == ('---\ntitle: "파이썬 1강"\nlesson: abcdefghijk\ncreated: 2026-12-28\n---\n\n# 파이썬 1강\n\n\n\n'
                    "## References\n\n- [파이썬 1강](https://www.youtube.com/watch?v=abcdefghijk)\n")
    assert lessons.lesson_id(text) == "abcdefghijk"


def test_brackets_in_a_title_do_not_end_the_link_early():
    lesson = lessons.Lesson("abcdefghijk", "[1강] 변수", "", "https://www.youtube.com/watch?v=abcdefghijk", Path("x.md"))
    assert "- [(1강) 변수](https://" in lessons.new_note(lesson, date(2026, 12, 28))


def test_only_a_real_lesson_header_counts():
    assert lessons.lesson_id("# no header\nlesson: abcdefghijk") is None
    assert lessons.lesson_id("---\nlesson: nope\n---\n") is None


def test_written_maps_lessons_to_notes(tmp_path):
    assert lessons.written(tmp_path) == {}
    (tmp_path / "notes/sub").mkdir(parents=True)
    (tmp_path / "notes/.trash").mkdir()
    (tmp_path / "notes/plain.md").write_text("no header")
    (tmp_path / "notes/folder.md").mkdir()
    (tmp_path / "notes/.trash/old.md").write_text("---\nlesson: ooooooooooo\n---\n")
    (tmp_path / "notes/sub/mine.md").write_text("---\nlesson: abcdefghijk\n---\n")
    assert lessons.written(tmp_path) == {"abcdefghijk": tmp_path / "notes/sub/mine.md"}


def test_note_paths_never_collide(tmp_path):
    (tmp_path / "notes").mkdir()
    assert lessons.note_path(tmp_path, "A/B: C?").name == "A B C.md"
    (tmp_path / "notes/A B C.md").write_text("mine")
    assert lessons.note_path(tmp_path, "A/B: C?").name == "A B C 2.md"
    assert lessons.note_path(tmp_path, "???").name == "Lesson.md"
    assert len(lessons.note_path(tmp_path, "가" * 200).name.encode()) <= 210


def test_note_paths_stay_visible_and_skip_broken_links(tmp_path):
    (tmp_path / "notes").mkdir()
    assert lessons.note_path(tmp_path, "._ ../x\ty\x7f").name == "x y.md"
    (tmp_path / "notes/x.md").symlink_to(tmp_path / "nowhere")
    assert lessons.note_path(tmp_path, "x") == tmp_path / "notes/x 2.md"


def test_times_become_links():
    out = lessons.transcript("---\nurl: x\n---\n## 0:10:00 주제\n\n**1:00:05** 안녕", "abcdefghijk")
    assert "## [0:10:00](https://www.youtube.com/watch?v=abcdefghijk&t=600s) 주제" in out
    assert "[1:00:05](https://www.youtube.com/watch?v=abcdefghijk&t=3605s) 안녕" in out
    assert "url: x" not in out


def test_times_in_a_real_lesson_become_links(lesson_folder):
    [lesson] = lessons.lessons(lesson_folder)
    out = lessons.transcript(lesson.path.read_text(encoding="utf-8"), lesson.id)
    link = "[0:00:00](https://www.youtube.com/watch?v=abcdefghijk&t=0s)"
    assert f"## {link}\n" in out
    assert f"{link} 안녕하세요." in out


def test_names_that_windows_does_not_take(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert lessons.file_name("etc.") == "etc." and lessons.file_name("Con") == "Con"
    monkeypatch.setattr(sys, "platform", "win32")
    assert [lessons.file_name(x) for x in ("etc.", "Con", "nul.txt", "Unit 1: what?", "Control", "...")] == [
        "etc", "Con_", "nul.txt_", "Unit 1 what", "Control", ""]
