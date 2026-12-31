"""The row under the tabs with the timer. It stays there, and goes on counting, whatever tab is open."""
from look import theme
from look.pixels import PixelButton, PixelChoice
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QHBoxLayout, QLabel, QWidget

from timer import sound
from timer.clock import BEATS, MODES, Clock

SAYS = {"work": "Focus", "break": "Break", "done": "Done", "count": "Counting"}


class TimerBar(QWidget):
    def __init__(self, kept, keep):
        """kept: the mode and beats chosen last time. keep(dictionary) remembers them."""
        super().__init__()
        self.keep, self.clock, self.player = keep, Clock(), sound.Player(self)
        self.player.failed.connect(self.no_sound)
        self.silent = False
        self.mode, self.beats = PixelChoice(), PixelChoice()
        for value, text in MODES.items():
            self.mode.addItem(text, value)
        for value in BEATS:
            self.beats.addItem(f"{value} a minute", value)
        self.mode.setAccessibleName("Timer")
        self.beats.setAccessibleName("Ticks a minute")
        self.beats.setToolTip("At 60, a tick is a second.")
        self.mode.setCurrentIndex(max(self.mode.findData(kept.get("mode")), 0))
        found = self.beats.findData(kept.get("beats"))
        self.beats.setCurrentIndex(found if found >= 0 else BEATS.index(60))
        self.time, self.state = QLabel(), QLabel()
        self.time.setAccessibleName("Time")
        self.time.setAlignment(Qt.AlignCenter)
        self.start_button, self.reset_button = PixelButton("Start", "b"), PixelButton("Reset")
        self.start_button.clicked.connect(self.start_or_pause)
        self.reset_button.clicked.connect(self.reset)
        self.mode.activated.connect(self.set_mode)
        self.beats.activated.connect(self.set_beats)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 4, 8, 4)
        for widget in (self.mode, self.beats, self.time, self.start_button, self.reset_button, self.state):
            row.addWidget(widget)
        row.addStretch(1)
        for widget in (self.mode, self.beats, self.start_button, self.reset_button):
            widget.setFocusPolicy(Qt.TabFocus)  # a click leaves the cursor in the note
        self.pulse = QTimer(self, interval=200)
        self.pulse.timeout.connect(self.count)
        self.clock.mode = self.mode.currentData()
        self.phase = self.clock.phase()
        self.dress()

    def dress(self):
        """Take the letters of the look in use."""
        self.time.setFont(theme.font(20, True))
        self.time.setMinimumWidth(self.time.fontMetrics().horizontalAdvance("00:00:00") + 8)
        self.state.setFont(theme.label_font())
        self.show_time()

    def set_mode(self):
        self.clock.mode = self.mode.currentData()
        self.reset()
        self.remember()

    def set_beats(self):
        self.remember()
        if self.clock.running:
            self.tick()

    def remember(self):
        self.keep({"mode": self.mode.currentData(), "beats": self.beats.currentData()})

    def tick(self):
        self.silent = False
        self.player.play(sound.beat(self.beats.currentData()), again=True)

    def start_or_pause(self):
        if self.clock.running:
            self.count()  # the time may have run out since the last look
            if self.clock.running:
                self.clock.pause()
                self.pulse.stop()
                self.player.stop()
        else:
            self.silent = False
            self.clock.start()
            self.phase = self.clock.phase()
            self.pulse.start()
            if self.clock.mode == "metronome":
                self.tick()
        self.show_time()

    def reset(self):
        self.clock.reset()
        self.phase, self.silent = self.clock.phase(), False
        self.pulse.stop()
        self.player.stop()
        self.show_time()

    def count(self):
        phase = self.clock.phase()
        if phase != self.phase:
            self.phase = phase
            if phase == "done":
                self.clock.pause()
                self.pulse.stop()
            self.player.play(sound.chime(up=phase == "done"))
            QApplication.alert(self.window())
        self.show_time()

    def no_sound(self):
        self.silent = True
        self.show_time()

    def show_time(self):
        begun = self.clock.running or self.clock.elapsed() > 0
        over = self.phase == "done"
        self.time.setText(self.clock.shown())
        says = SAYS[self.phase] if self.clock.running or over else "Paused" if begun else ""
        self.state.setText(says + (" (no sound: aplay does not work)" if self.silent else ""))
        self.start_button.setText("Pause" if self.clock.running else "Resume" if begun and not over else "Start")
        self.reset_button.setEnabled(begun)
        self.beats.setVisible(self.clock.mode == "metronome")
        self.mode.setEnabled(not begun or over)
        self.mode.setToolTip("Press Reset to choose another." if begun and not over else
                             "Deep work: 1 h 30 min, then a break of 15 min. Count: the time that passes. Metronome: the same, with ticks.")

    def stop(self):
        """Argo closes."""
        self.pulse.stop()
        self.player.stop()
