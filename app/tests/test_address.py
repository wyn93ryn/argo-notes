import json
import os
import socket
import stat
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

import address
import pytest
from address import END, NAME, Listener, launch_token, parse
from conftest import POSIX, REPO, wait, wait_until
from PySide6.QtCore import QDir

LINUX = sys.platform.startswith("linux")
WAITS = pytest.mark.skipif(not LINUX, reason="only there does a message wait in the socket while nobody reads")


def hand_over(*given):
    """Elsewhere than on Linux from another process, as in use: there a message waits until the other side reads it."""
    if LINUX:
        return address.hand_over(*given)
    code = ("import json, sys; sys.path[:0] = sys.argv[1:]; from PySide6.QtCore import QCoreApplication; app = QCoreApplication([]); "
            "from address import hand_over; print(hand_over(*json.loads(sys.stdin.read())))")
    with subprocess.Popen([sys.executable, "-c", code, str(REPO / "app"), str(REPO / "scripts")],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as process:
        process.stdin.write(json.dumps(given))
        process.stdin.close()
        wait_until(lambda: process.poll() is not None, 15000)
        return process.stdout.read().strip() == "True"


def test_only_vault_pages_and_lessons():
    assert parse("argo-notes://open?file=notes%2F%ED%95%9C.md") == ("open", "notes/한.md")
    assert parse("argo-notes://open?file=wiki%2Frag.md") == ("open", "wiki/rag.md")
    assert parse("argo-notes://new?lesson=abcdefghijk") == ("new", "abcdefghijk")
    for bad in ("", "https://x", "argo-notes://open?file=..%2Fx.md", "argo-notes://open?file=notes%2F..%2F..%2Fx.md",
                "argo-notes://open?file=%2Fetc%2Fpasswd", "argo-notes://open?file=raw%2Fa.md",
                "argo-notes://open?file=notes%2Fa.sh", "argo-notes://new?lesson=short", "argo-notes://delete?file=notes%2Fa.md"):
        assert parse(bad) is None


@pytest.mark.parametrize("file", ["notes/Python/1 + 1 = 2.md", "notes/한 글/a..b.md", "notes/Wait....md",
                                  "wiki/sources/a.md", "notes/100% #1 & a?.md"])
def test_names_as_patio_encodes_them(file):
    # quote with these safe characters is JavaScript's encodeURIComponent
    assert parse("argo-notes://open?file=" + quote(file, safe="!'()*")) == ("open", file)


@pytest.mark.parametrize("query", [
    "open?file=notes%2Fa.md&file=notes%2Fb.md", "open?file=notes%2Fa.md&x=1", "open?file=notes%2Fa.md&",
    "open?x=1&file=notes%2Fa.md", "open?lesson=abcdefghijk", "open?file=", "open?file", "open",
    "open?file=notes%2Fa.md#top", "open?file=notes%2Fa.md#", "open/x?file=notes%2Fa.md",
    "user@open?file=notes%2Fa.md", "open:1?file=notes%2Fa.md", "OPEN?file=notes%2Fa.md",
    "open?file=notes", "open?file=notes%2F", "open?file=notes%2F.md", "open?file=notes%2F%2Fa.md",
    "open?file=notes%2F.%2Fa.md", "open?file=notes%2F..", "open?file=wiki%2F..%2Fraw%2Fa.md",
    "open?file=notesx%2Fa.md", "open?file=%2Fnotes%2Fa.md", "open?file=notes%5Ca.md",
    "open?file=notes%2F..%5C..%5Cx.md", "open?file=notes\\a.md", "open?file=notes%2Fa%00.md",
    "open?file=notes%2Fa.sh%00.md", "open?file=notes%2Fa%0Ab.md", "open?file=notes%2Fa%7F.md",
    "open?file=notes%2Fa%C2%85.md", "open?file=notes%2Fa%FF.md", "open?file=notes%2Fa\n.md",
    "open?file=notes%2F\ta.md", "open?file=notes%2Fa.md\n", "new?lesson=abcdefghijkl",
    "new?lesson=abcdefghij%2F", "new?lesson=abcdefghij%ED%95%9C", "new?lesson=abcdefghijk%0A",
    "new?file=notes%2Fa.md", "new?lesson=abcdefghijk&lesson=abcdefghijk", "[?file=notes%2Fa.md",
])
def test_refused(query):
    assert parse("argo-notes://" + query) is None


@pytest.fixture
def name():
    name = f"argo-test-{os.getpid()}"
    yield name
    for left in (name, f"{name}.lock"):
        (Path(QDir.tempPath()) / left).unlink(missing_ok=True)


@pytest.fixture
def listening(qapp, name):
    got = []
    listener = Listener(name)
    listener.received.connect(lambda message, token: got.append(message))
    yield got
    listener.close()


def test_a_second_start_reaches_the_first(qapp, name):
    got = []
    assert hand_over(name, "x") is False
    listener = Listener(name)
    listener.received.connect(lambda message, token: got.append(message))
    assert hand_over(name, "argo-notes://new?lesson=abcdefghijk")
    wait_until(lambda: got)
    assert got == ["argo-notes://new?lesson=abcdefghijk"]
    listener.close()


def test_an_empty_message_arrives(listening, name):
    assert hand_over(name, "")
    wait_until(lambda: listening)
    assert listening == [""]
    assert parse("") is None


def test_long_korean_messages_arrive_whole_and_once(listening, name):
    messages = ["한글 노트 " * 5000, "둘"]
    for message in messages:
        assert hand_over(name, message)
    wait_until(lambda: len(listening) == 2)
    wait(100)
    assert sorted(listening) == sorted(messages)


def test_messages_arrive_in_order(listening, name):
    messages = [str(number) for number in range(20)] + ["", "가" * 5000, "last"]
    for message in messages:
        assert hand_over(name, message)
    assert wait_until(lambda: len(listening) == len(messages)) and listening == messages


TOKEN = "gnome-shell/Patio/1234-5-host_TIME678"
BAD_TOKENS = ["two words", "a\nb", "a\tb", "a\x7f", "a\0b", "한", "é", "\udcff", "x" * 513]


@pytest.fixture
def pairs(qapp, name):
    """Each message with its token."""
    got = []
    listener = Listener(name)
    listener.received.connect(lambda *both: got.append(both))
    yield got
    listener.close()


def test_a_token_arrives_beside_its_message(pairs, name):
    sent = [(NAME, TOKEN), ("", TOKEN), ("", ""), ("한 \x01\n" + TOKEN, "x" * 512), (TOKEN, "")]
    for message, token in sent:
        assert hand_over(name, message, token)
    assert wait_until(lambda: len(pairs) == len(sent)) and pairs == sent


@pytest.mark.parametrize("token", BAD_TOKENS)
def test_a_bad_token_is_not_sent_but_its_message_is(pairs, name, token):
    assert hand_over(name, "address", token)
    assert wait_until(lambda: pairs) and pairs == [("address", "")]


def send(name, data):
    with socket.socket(socket.AF_UNIX) as client:
        client.connect(str(Path(QDir.tempPath()) / name))
        client.sendall(data)


@POSIX
@pytest.mark.parametrize("token", [b"", b"two words", b"a\nb", b"\xed\x95\x9c", b"\xff", b"a\xffb", b"a\0b", b"x" * 513])
def test_a_bad_token_from_another_program_is_ignored(pairs, name, token):
    send(name, b"address\xff" + token + END)
    assert wait_until(lambda: pairs) and pairs == [("address", "")]


@POSIX
def test_an_older_copy_sends_no_token(pairs, name):
    send(name, b"address" + END)
    send(name, END)
    assert wait_until(lambda: len(pairs) == 2) and pairs == [("address", ""), ("", "")]


def test_the_token_of_this_start(monkeypatch):
    assert launch_token() == ""
    monkeypatch.setenv("DESKTOP_STARTUP_ID", "x11")
    assert launch_token() == "x11"
    monkeypatch.setenv("XDG_ACTIVATION_TOKEN", "wayland")
    assert launch_token() == "wayland"
    monkeypatch.setenv("XDG_ACTIVATION_TOKEN", "two words")
    assert launch_token() == "x11"
    assert os.environ["XDG_ACTIVATION_TOKEN"] == "two words"  # only read


@WAITS
def test_nothing_arrives_after_closing(qapp, name):
    listener, got = Listener(name), []
    listener.received.connect(lambda message, token: (got.append(message), listener.close()))
    for message in ("one", "two", "three"):
        assert hand_over(name, message)
    assert wait_until(lambda: got)
    wait(100)
    assert got == ["one"]


@POSIX
def test_a_connection_that_sends_no_whole_message_is_ignored(listening, name):
    for sent in (b"", b"argo-notes://ne"):
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(Path(QDir.tempPath()) / name))
            client.sendall(sent)
        wait(100)
    assert listening == []


@POSIX
def test_only_this_user_may_connect(listening, name):
    assert stat.S_IMODE((Path(QDir.tempPath()) / name).stat().st_mode) & 0o077 == 0


@POSIX
def test_a_socket_left_by_a_crash(qapp, name):
    path = Path(QDir.tempPath()) / name
    with socket.socket(socket.AF_UNIX) as crashed:
        crashed.bind(str(path))
    assert path.exists()
    assert hand_over(name, "x") is False
    listener, got = Listener(name), []
    listener.received.connect(lambda message, token: got.append(message))
    assert hand_over(name, "x")
    assert wait_until(lambda: got)
    listener.close()


@POSIX
def test_a_listener_that_does_not_answer_does_not_hold_us_up(qapp, name):
    path = Path(QDir.tempPath()) / name
    with socket.socket(socket.AF_UNIX) as silent:
        silent.bind(str(path))
        silent.listen()
        try:
            start = time.monotonic()
            assert address.hand_over(name, "x") is True  # buffered for when it wakes
            assert address.hand_over(name, "x" * 10_000_000) is False  # more than the socket can buffer
            assert time.monotonic() - start < 2
        finally:
            path.unlink()


def test_a_second_listener_leaves_the_first_alone(qapp, name):
    first, second, got = Listener(name), Listener(name), []
    first.received.connect(lambda message, token: got.append(message))
    assert (first.listening, second.listening) == (True, False)
    assert hand_over(name, "one")
    assert wait_until(lambda: got == ["one"])
    second.close()
    assert hand_over(name, "two")
    assert wait_until(lambda: got == ["one", "two"])
    first.close()
    assert not first.listening
    third = Listener(name)
    assert third.listening
    third.close()


@WAITS
def test_a_listener_too_busy_to_answer_keeps_its_name(qapp, name):
    first, got = Listener(name), []
    first.received.connect(lambda message, token: got.append(message))
    sent = 0
    while hand_over(name, "x") and sent < 1000:  # no events processed, so its queue fills
        sent += 1
    assert 0 < sent < 1000  # it did fill
    second = Listener(name)
    assert not second.listening
    assert wait_until(lambda: len(got) == sent)
    assert hand_over(name, "after")
    assert wait_until(lambda: got[-1] == "after")
    first.close()


# Waits for a line, listens, says whether it could, then holds on until its input closes.
CHILD = """
import sys
sys.path[:0] = sys.argv[2:]
from PySide6.QtCore import QCoreApplication
app = QCoreApplication([])
from address import Listener
print("ready", flush=True)
sys.stdin.readline()
listener = Listener(sys.argv[1])
print(listener.listening, flush=True)
sys.stdin.read()
"""


@pytest.fixture
def start(name):
    children = []

    def child():
        repo = Path(__file__).resolve().parents[2]
        children.append(subprocess.Popen([sys.executable, "-c", CHILD, name, str(repo / "app"), str(repo / "scripts")],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True))
        assert children[-1].stdout.readline() == "ready\n"
        return children[-1]

    yield child
    for process in children:
        process.kill()
        process.communicate()


def go(process):
    process.stdin.write("\n")
    process.stdin.flush()


def test_a_killed_process_does_not_block_the_next(qapp, name, start):
    killed = start()
    go(killed)
    assert killed.stdout.readline() == "True\n"
    assert not Listener(name).listening
    killed.kill()
    killed.wait()
    assert sys.platform == "win32" or (Path(QDir.tempPath()) / name).exists()
    for _ in range(50 if sys.platform == "win32" else 1):  # Windows frees the lock a little later
        listener = Listener(name)
        if listener.listening:
            break
        wait(100)
    assert listener.listening
    listener.close()


def test_an_empty_lock_file_does_not_block(qapp, name):
    (Path(QDir.tempPath()) / f"{name}.lock").touch()  # a process killed as it made the file
    listener = Listener(name)
    assert listener.listening
    listener.close()


def test_of_two_starting_at_once_one_listens(qapp, name, start):
    for _ in range(5):  # from the second round on, over what the killed ones left
        pair = [start(), start()]
        for process in pair:
            go(process)
        assert sorted(process.stdout.readline() for process in pair) == ["False\n", "True\n"]
        for process in pair:
            process.kill()
            process.wait()
    last = Listener(name)
    assert last.listening
    last.close()


def test_the_name_is_per_user():
    if sys.platform == "win32":
        assert len(NAME) == len("argo-notes-") + 12
    else:
        assert NAME == f"argo-notes-{os.getuid()}"
