"""How the timer counts. Nothing here knows of the window or of sound."""
import math
import time

WORK, REST = 90 * 60, 15 * 60  # seconds of deep work, and of the break after it
MODES = {"deep": "Deep work", "count": "Count", "metronome": "Metronome"}
BEATS = (40, 60, 80, 100, 120)  # a minute


class Clock:
    def __init__(self, now=time.monotonic):
        self.now, self.mode = now, "deep"
        self.kept, self.since = 0, None  # seconds counted before, and when it was started again

    @property
    def running(self):
        return self.since is not None

    def elapsed(self):
        return self.kept + (self.now() - self.since if self.running else 0)

    def start(self):
        if self.phase() == "done":
            self.reset()
        if not self.running:
            self.since = self.now()

    def pause(self):
        self.kept, self.since = self.elapsed(), None

    def reset(self):
        self.kept, self.since = 0, None

    def phase(self):
        """work, break or done for deep work; count for the others."""
        if self.mode != "deep":
            return "count"
        passed = self.elapsed()
        return "work" if passed < WORK else "break" if passed < WORK + REST else "done"

    def shown(self):
        """The time to show: what is left of deep work or of its break, or what has passed."""
        left = {"work": WORK, "break": WORK + REST}.get(self.phase())
        if self.phase() == "done":
            seconds = 0
        else:
            seconds = math.floor(self.elapsed()) if left is None else math.ceil(left - self.elapsed())
        return f"{seconds // 3600}:{seconds // 60 % 60:02}:{seconds % 60:02}"
