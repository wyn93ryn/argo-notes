"""The timer under the tabs."""
import sys
import wave

import numpy as np
import pytest
from conftest import POSIX, wait_until
from look.looks import Look
from PySide6.QtCore import QProcess, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from timer import sound
from timer.bar import TimerBar
from timer.clock import REST, WORK, Clock


class Time:
    at = 1000.0

    def __call__(self):
        return self.at


class Silent:
    """Notes what would be heard."""

    def __init__(self):
        self.heard = []

    def play(self, wave, again=False):
        self.heard.append((wave, again))

    def stop(self):
        self.heard.append("stop")


@pytest.fixture
def time():
    return Time()


@pytest.fixture
def bar(window, time):
    window.timer.clock.now, window.timer.player = time, Silent()
    return window.timer


def press(button):
    QTest.mouseClick(button, Qt.LeftButton)


def choose(bar, mode):
    bar.mode.setCurrentIndex(bar.mode.findData(mode))
    bar.set_mode()


def test_deep_work_is_followed_by_a_break(time):
    clock = Clock(time)
    assert (WORK, REST) == (5400, 900) and clock.shown() == "1:30:00"
    clock.start()
    time.at += 0.5
    assert clock.shown() == "1:30:00"
    time.at += 5398.5
    assert clock.shown() == "0:00:01" and clock.phase() == "work"
    time.at += 1
    assert clock.shown() == "0:15:00" and clock.phase() == "break"
    time.at += 900
    assert clock.shown() == "0:00:00" and clock.phase() == "done"
    clock.start()
    assert clock.shown() == "1:30:00" and clock.running


def test_a_pause_does_not_count(time):
    clock = Clock(time)
    clock.mode = "count"
    clock.start()
    time.at += 3725.9
    clock.pause()
    time.at += 500
    assert clock.shown() == "1:02:05"
    clock.start()
    time.at += 1
    assert clock.shown() == "1:02:06"
    clock.reset()
    assert clock.shown() == "0:00:00" and not clock.running


def test_it_is_in_all_tabs_and_goes_on(window, bar, time):
    window.show()
    choose(bar, "count")
    press(bar.start_button)
    for number in range(window.tabs.count()):
        window.tabs.setCurrentIndex(number)
        time.at += 1
        bar.count()
        assert bar.isVisible() and bar.time.text() == f"0:00:{number + 1:02}"
    window.set_look(Look(size=28))
    assert bar.clock.running
    assert bar.time.width() >= bar.time.fontMetrics().horizontalAdvance(bar.time.text())


def test_each_part_of_deep_work_ends_with_a_chime(bar, time):
    press(bar.start_button)
    assert bar.state.text() == "Focus" and bar.start_button.text() == "Pause" and not bar.mode.isEnabled()
    time.at += WORK
    bar.count()
    bar.count()
    assert bar.state.text() == "Break" and bar.player.heard == [(sound.chime(False), False)]
    time.at += REST
    bar.count()
    assert bar.state.text() == "Done" and bar.player.heard[1:] == [(sound.chime(True), False)]
    assert not bar.clock.running and not bar.pulse.isActive() and bar.mode.isEnabled() and bar.start_button.text() == "Start"
    press(bar.start_button)
    assert bar.time.text() == "1:30:00" and bar.state.text() == "Focus"


def test_the_metronome_ticks_until_it_is_paused(bar, time):
    assert not bar.beats.isVisibleTo(bar)
    choose(bar, "metronome")
    assert bar.beats.isVisibleTo(bar) and bar.beats.currentData() == 60
    bar.player.heard.clear()
    press(bar.start_button)
    assert bar.player.heard == [(sound.beat(60), True)]
    bar.beats.setCurrentIndex(bar.beats.findData(120))
    bar.set_beats()
    assert bar.player.heard[1:] == [(sound.beat(120), True)]
    time.at += 65
    press(bar.start_button)
    assert bar.player.heard[-1] == "stop" and bar.time.text() == "0:01:05" and bar.state.text() == "Paused"
    bar.beats.setCurrentIndex(0)
    bar.set_beats()
    assert bar.player.heard[-1] == "stop"  # no tick while it is paused


def test_the_choice_is_remembered(window, bar):
    choose(bar, "metronome")
    bar.beats.setCurrentIndex(bar.beats.findData(80))
    bar.set_beats()
    again = TimerBar(window.remembered("timer"), lambda kept: None)
    assert again.clock.mode == "metronome" and again.beats.currentData() == 80 and again.time.text() == "0:00:00"
    odd = TimerBar({"mode": "x", "beats": [1]}, lambda kept: None)
    assert odd.clock.mode == "deep" and odd.beats.currentData() == 60


def test_a_click_leaves_the_cursor_where_it_is(window, bar):
    window.show()
    window.activateWindow()
    QTest.qWaitForWindowActive(window)
    window.tree.setFocus()
    before = QApplication.focusWidget()
    press(bar.start_button)
    assert before and QApplication.focusWidget() is before


def test_a_tick_is_short_and_a_beat_exact():
    for beats in (40, 60, 80, 100, 120):
        wave = np.frombuffer(sound.beat(beats), "<i2")
        assert len(wave) * beats == sound.RATE * 60
        assert abs(wave[:500]).max() > 3000 and not wave[2000:].any()


def fake(tmp_path, monkeypatch, script, name="afplay" if sys.platform == "darwin" else "aplay"):
    file = tmp_path / "bin" / name
    file.parent.mkdir()
    file.write_text(f"#!/bin/sh\n{script}\n")
    file.chmod(0o755)
    monkeypatch.setenv("PATH", f"{file.parent}:/usr/bin:/bin")


@POSIX
def test_the_player_feeds_ticks_and_stops(qapp, tmp_path, monkeypatch):
    fake(tmp_path, monkeypatch, f"exec cat > {tmp_path}/heard", "aplay")
    player, failed = sound.StreamPlayer(), []
    player.failed.connect(lambda: failed.append(1))
    tick, heard = sound.beat(120), tmp_path / "heard"
    player.play(tick, again=True)
    assert wait_until(lambda: heard.exists() and heard.stat().st_size > 20 * len(tick))
    player.stop()
    assert player.process.state() == QProcess.NotRunning and not failed
    data = heard.read_bytes()
    assert data[:3 * len(tick)] == tick * 3
    player.play(b"\1\0" * 50)
    assert wait_until(lambda: player.process.state() == QProcess.NotRunning)
    assert heard.read_bytes() == b"\1\0" * 50 and not failed


@POSIX
def test_the_player_with_files_begins_again_and_stops(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sound, "LONG", 2)
    fake(tmp_path, monkeypatch, f'cp "$1" {tmp_path}/heard.wav; echo x >> {tmp_path}/times', "afplay")
    player, failed = sound.FilePlayer(), []
    player.failed.connect(lambda: failed.append(1))
    player.play(sound.beat(60), again=True)
    assert wait_until(lambda: (tmp_path / "times").exists() and (tmp_path / "times").read_text().count("x") > 2)
    player.stop()
    with wave.open(str(tmp_path / "heard.wav")) as heard:
        assert heard.getframerate() == sound.RATE and heard.readframes(heard.getnframes()) == sound.beat(60) * 2
    assert player.process.state() == QProcess.NotRunning and not failed


@POSIX
def test_without_sound_it_still_counts(bar, tmp_path, monkeypatch):
    bar.player = sound.Player(bar)
    bar.player.failed.connect(bar.no_sound)
    choose(bar, "metronome")
    monkeypatch.setenv("PATH", str(tmp_path))
    press(bar.start_button)
    assert wait_until(lambda: "no sound" in bar.state.text()) and bar.clock.running
    press(bar.start_button)
    bar.player.play(sound.chime(True))  # a chime that cannot start does no harm either
    fake(tmp_path, monkeypatch, "exit 1")
    press(bar.start_button)
    assert "no sound" not in bar.state.text()
    assert wait_until(lambda: "no sound" in bar.state.text()) and bar.clock.running


def test_closing_stops_the_ticks(window, bar):
    choose(bar, "metronome")
    press(bar.start_button)
    bar.player.heard.clear()
    assert window.close() and bar.player.heard == ["stop"] and not bar.pulse.isActive()


def test_only_the_note_fills_the_screen(window, bar):
    window.tabs.setCurrentWidget(window.notebook)
    window.showFullScreen()
    QApplication.processEvents()
    assert not bar.isVisible()
    window.showNormal()
    QApplication.processEvents()
    assert bar.isVisible()
