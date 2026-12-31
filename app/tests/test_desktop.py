"""Light or dark by the desktop's own switch."""
import shutil
import subprocess
import sys
import tempfile
import textwrap

import pytest
from conftest import REPO
from look import looks, theme
from look.desktop import Desktop
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication


@pytest.mark.parametrize("switch,place,scheme,dark", [
    (1, "ubuntu:GNOME", Qt.ColorScheme.Light, True), (2, "ubuntu:GNOME", Qt.ColorScheme.Dark, False),
    (0, "ubuntu:GNOME", Qt.ColorScheme.Dark, False),  # a dark GTK theme alone is not the switch
    (0, "XFCE", Qt.ColorScheme.Dark, True), (None, "ubuntu:GNOME", Qt.ColorScheme.Dark, True), (None, "KDE", Qt.ColorScheme.Light, False)])
def test_the_switch_decides(qapp, monkeypatch, switch, place, scheme, dark):
    class Hints:
        def colorScheme(self):
            return scheme
    monkeypatch.setattr(QGuiApplication, "styleHints", lambda: Hints())
    monkeypatch.setenv("XDG_CURRENT_DESKTOP", place)
    desktop = Desktop()
    desktop.switch = switch
    assert desktop.dark() == dark


def test_dawn_is_the_light_half_of_the_system(qapp):
    for accent in (None, QColor("#e95420")):
        one, dawn = theme.colors(False, "system", accent), theme.colors(False)
        assert {x for x in dawn if one[x] != dawn[x]} <= {"dark"}  # only the ink on buttons, from the dark half
    assert theme.colors(True, "system", QColor("#e95420"))["rose"] == QColor("#e95420") and looks.Look().theme == "rose-pine"


@pytest.mark.skipif(not shutil.which("dbus-run-session"), reason="needs dbus")
def test_a_change_is_heard_while_argo_runs():
    """With a stand-in for the desktop, on a bus of its own."""
    code = textwrap.dedent(f"""
        import subprocess, sys
        sys.path[:0] = [{str(REPO / 'app')!r}]
        from PySide6.QtCore import QCoreApplication, QTimer
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtDBus import QDBusConnection, QDBusMessage, QDBusVariant
        from look import desktop
        if len(sys.argv) > 1:
            app = QCoreApplication([])
            bus = QDBusConnection.sessionBus()
            assert bus.registerService(desktop.PORTAL[0])
            for value in (1, 2):
                for names in (["org.gnome", "color-scheme"], desktop.SETTING):
                    said = QDBusMessage.createSignal(desktop.PORTAL[1], desktop.PORTAL[2], "SettingChanged")
                    said.setArguments([*names, QDBusVariant(value)])
                    bus.send(said)
            QTimer.singleShot(300, app.quit)
            app.exec()
            sys.exit()
        app = QGuiApplication(["x", "-platform", "offscreen"])
        QGuiApplication.platformName = staticmethod(lambda: "wayland")
        here, heard = desktop.Desktop(), []
        here.changed.connect(lambda: (heard.append(here.dark()), len(heard) == 2 and app.quit()))
        other = subprocess.Popen([sys.executable, __file__, "send"])
        QTimer.singleShot(8000, app.quit)
        app.exec()
        other.wait()
        print(heard)
        """)
    with tempfile.NamedTemporaryFile("w", suffix=".py") as file:
        file.write(code)
        file.flush()
        done = subprocess.run(["dbus-run-session", "--", sys.executable, file.name], capture_output=True, text=True, timeout=40, check=False)
    assert done.stdout.strip().endswith("[True, False]"), done.stdout + done.stderr
