"""argo-notes:// addresses, and handing them to the Argo that is already open."""
import getpass
import hashlib
import os
import re
import sys
import time
import unicodedata
from urllib.parse import unquote, urlsplit

from library import lessons
from PySide6.QtCore import QDir, QObject, Qt, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

NAME = f"argo-notes-{os.getuid() if hasattr(os, 'getuid') else hashlib.sha256(getpass.getuser().encode()).hexdigest()[:12]}"
END = b"\0"  # closes a message; an address cannot hold it
BEFORE_TOKEN = b"\xff"  # never in UTF-8, so never in an address
TOKEN = re.compile(r"[!-~]{1,512}")  # printable ASCII
PATIENCE = 500  # milliseconds hand_over waits for each step
READING = 5000 if sys.platform == "win32" else PATIENCE  # there, a message is only sent once the other Argo reads it


def _control(text):
    return any(unicodedata.category(character) == "Cc" for character in text)


def _page(file):
    """Whether this is a Markdown file inside notes/ or wiki/."""
    parts = file.split("/")
    return (parts[0] in ("notes", "wiki") and len(parts) > 1 and "\\" not in file and not _control(file)
            and all(part not in ("", ".", "..") for part in parts)
            and parts[-1].endswith(".md") and parts[-1] != ".md")


if sys.platform == "win32":
    import msvcrt

    def _lock(file):
        end = time.monotonic() + 2  # after a crash Windows frees the lock a little later
        while True:
            try:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
                return
            except OSError:
                if time.monotonic() > end:
                    raise
                time.sleep(0.05)
else:
    import fcntl

    def _lock(file):
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _claim(name):
    """The open, locked file that makes the name ours, or None if a live process has it.

    The kernel drops the lock when its holder dies. The file stays: removing it would let two hold one.
    """
    try:
        # Beside the socket, so that whoever shares the one shares the other.
        file = open(os.path.join(QDir.tempPath(), f"{name}.lock"), "a")  # noqa: SIM115 - kept open to hold it
    except OSError:
        return None
    try:
        _lock(file)
    except OSError:
        file.close()
        return None
    return file


def parse(url):
    """("open", file in the vault) or ("new", lesson id), else None. Any web page can send an address."""
    # urlsplit drops tabs and newlines, so look first
    if not url.startswith("argo-notes://") or "#" in url or "\\" in url or _control(url):
        return None
    try:
        address = urlsplit(url)
        key, _, value = address.query.partition("=")
        value = unquote(value, errors="strict")  # as encodeURIComponent wrote it: + stays +
    except ValueError:
        return None
    if address.path not in ("", "/") or "&" in address.query:  # Windows puts a / before the ?
        return None
    if (address.netloc, key) == ("open", "file") and _page(value):
        return "open", value
    if (address.netloc, key) == ("new", "lesson") and lessons.ID.fullmatch(value):
        return "new", value
    return None


def _token(text):
    """The text if it can be an activation token, else nothing. Any program can send one."""
    return text if TOKEN.fullmatch(text) else ""


def launch_token():
    """What lets the window opened by this start come to the front, or nothing.

    Read it before there is a QApplication, which may remove it from the environment.
    """
    return _token(os.environ.get("XDG_ACTIVATION_TOKEN", "")) or _token(os.environ.get("DESKTOP_STARTUP_ID", ""))


def hand_over(name, message, token=""):
    """True if a running Argo took it. It may act later, if it is busy just now."""
    data = message.encode("utf-8", errors="replace")
    if token := _token(token):
        data += BEFORE_TOKEN + token.encode()
    socket = QLocalSocket()
    socket.connectToServer(name)
    if not socket.waitForConnected(PATIENCE):
        return False
    # No reply is awaited: a busy Argo cannot send one, and must not lead to a second window.
    socket.write(data + END)
    while socket.bytesToWrite():
        if not socket.waitForBytesWritten(READING):
            socket.abort()
            return False
    socket.disconnectFromServer()
    return True


class Listener(QObject):
    """Emits received(message, token) for each hand_over to this name. The token is empty if none was sent.

    One live process at a time has a name. listening is False when another has it: hand_over again.
    """

    received = Signal(str, str)
    _read_whole = Signal(str, str)

    def __init__(self, name):
        super().__init__()
        self.listening = False
        # Queued: a receiver may open a dialog, whose event loop would delete the socket still being read.
        self._read_whole.connect(self._deliver, Qt.QueuedConnection)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        self.server.newConnection.connect(self._accept)
        self.lock = _claim(name)
        if not self.lock:
            return
        QLocalServer.removeServer(name)  # ours now, so any socket here was left by a crash
        self.listening = self.server.listen(name)
        if not self.listening:
            print(f"Argo cannot listen for addresses: {self.server.errorString()}", file=sys.stderr)
            self.lock.close()

    def close(self):
        self.listening = False
        self.server.close()  # before the lock goes: closing removes the socket
        if self.lock:
            self.lock.close()

    def _accept(self):
        while socket := self.server.nextPendingConnection():
            # sender(), not a lambda holding the socket: that crashes when the server is destroyed
            socket.readyRead.connect(self._ready)
            socket.disconnected.connect(socket.deleteLater)
            self._read(socket)

    def _ready(self):
        self._read(self.sender())

    def _read(self, socket):
        if bytes(socket.peek(socket.bytesAvailable())).endswith(END):
            message, _, token = bytes(socket.readAll())[:-len(END)].partition(BEFORE_TOKEN)
            self._read_whole.emit(message.decode("utf-8", errors="replace"),
                                  _token(token.decode("utf-8", errors="replace")))

    def _deliver(self, message, token):
        if self.listening:  # not after close()
            self.received.emit(message, token)
