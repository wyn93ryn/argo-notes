"""The ticks and chimes of the timer, made here and played by what the system has: aplay on Linux, afplay on macOS,
and Windows itself.

The ticks are one unbroken stream or a long file, so that they stay even while the window is busy.
"""
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject, QProcess, Signal

RATE = 44100  # samples a second, of two bytes
AHEAD = 5 * RATE * 2  # bytes that wait to be played
LONG = 300  # seconds of ticks in a file


def _tone(pitch, seconds, fade, loud):
    at = np.arange(round(RATE * seconds)) / RATE
    return loud * np.sin(2 * np.pi * pitch * at) * np.exp(-at / fade)


def _bytes(line):
    return (np.clip(line, -1, 1) * 32767).astype("<i2").tobytes()


def beat(per_minute):
    """A tick and the silence until the next."""
    line = np.zeros(round(RATE * 60 / per_minute))
    tick = _tone(1900, 0.04, 0.006, 0.35)
    line[:len(tick)] = tick
    return _bytes(line)


def chime(up):
    """Three notes: upwards when work may begin again, downwards when a break begins."""
    pitches = (523, 659, 784) if up else (784, 659, 523)
    return _bytes(np.concatenate([_tone(x, 0.45, 0.15, 0.4) for x in pitches]))


class StreamPlayer(QObject):
    """Linux: aplay reads the sound from a pipe."""

    failed = Signal()  # nothing can be heard

    def __init__(self, parent=None):
        super().__init__(parent)
        self.again = b""
        self.process = QProcess(self)  # one for all sounds: to delete it while it tells of an error would crash Argo
        self.process.setProgram("aplay")
        self.process.setArguments(["-q", "-t", "raw", "-f", "S16_LE", "-r", str(RATE), "-c", "1", "-"])
        self.process.errorOccurred.connect(self._error)
        self.process.finished.connect(self._ended)
        self.process.bytesWritten.connect(self._fill)

    def play(self, sound, again=False):
        """Play this instead of what is heard now. again: over and over, until stop()."""
        self.stop()
        self.again = sound if again else b""
        self.process.start()
        if self.process.state() == QProcess.NotRunning:  # it has told so already
            return
        if again:
            self._fill()
        else:
            self.process.write(sound)
            self.process.closeWriteChannel()

    def _fill(self):
        while self.again and self.process.bytesToWrite() < AHEAD:
            if self.process.write(self.again) <= 0:
                break

    def _error(self, error):
        if error == QProcess.FailedToStart:
            self._ended(1)

    def _ended(self, code, _status=None):
        wrong = code or self.again  # ticks never end by themselves
        self.again = b""
        if wrong:
            self.failed.emit()

    def stop(self):
        self.again = b""
        if self.process.state() != QProcess.NotRunning:
            self.process.blockSignals(True)  # it is no error that it ends
            self.process.kill()
            self.process.waitForFinished(1000)
            self.process.blockSignals(False)


class FilePlayer(QObject):
    """macOS and Windows: the sound is played from a file."""

    failed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.folder, self.count, self.again = tempfile.TemporaryDirectory(prefix="argo-sound-", ignore_cleanup_errors=True), 0, False
        self.process = QProcess(self)
        self.process.errorOccurred.connect(lambda error: error == QProcess.FailedToStart and self._ended(1))
        self.process.finished.connect(self._ended)

    def file(self, sound):
        """A new file each time, as the last one may still be open."""
        self.count += 1
        path = Path(self.folder.name) / f"{self.count % 4}.wav"
        with wave.open(str(path), "wb") as made:
            made.setnchannels(1)
            made.setsampwidth(2)
            made.setframerate(RATE)
            made.writeframes(sound)
        return str(path)

    def play(self, sound, again=False):
        self.stop()
        self.again = again
        if sys.platform == "win32":
            import winsound
            how = winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT | (winsound.SND_LOOP if again else 0)
            try:
                winsound.PlaySound(self.file(sound), how)
            except (RuntimeError, OSError):
                self.failed.emit()
            return
        # afplay cannot repeat, so the file lasts some minutes and is then begun again
        self.process.start("afplay", [self.file(sound * max(LONG * RATE * 2 // len(sound), 1) if again else sound)])

    def _ended(self, code, _status=None):
        if code:
            self.again = False
            self.failed.emit()
        elif self.again:
            self.process.start()

    def stop(self):
        self.again = False
        if sys.platform == "win32":
            import winsound
            winsound.PlaySound(None, 0)
        elif self.process.state() != QProcess.NotRunning:
            self.process.blockSignals(True)
            self.process.kill()
            self.process.waitForFinished(1000)
            self.process.blockSignals(False)


Player = StreamPlayer if sys.platform.startswith("linux") else FilePlayer
