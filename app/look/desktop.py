"""Whether the desktop is light or dark, by its own switch.

Windows and macOS tell Qt. On Linux, Qt goes by the name of the GTK theme where the switch says nothing, so "Yaru-dark" made Argo dark on a light desktop.
"""
import os
import sys

from PySide6.QtCore import SLOT, QObject, Qt, Signal, Slot
from PySide6.QtGui import QGuiApplication

LINUX = sys.platform.startswith("linux")
if LINUX:
    from PySide6.QtDBus import QDBus, QDBusConnection, QDBusMessage, QDBusVariant
else:
    QDBusMessage = QObject  # only for the name in heard()

PORTAL = ("org.freedesktop.portal.Desktop", "/org/freedesktop/portal/desktop", "org.freedesktop.portal.Settings")
SETTING = ["org.freedesktop.appearance", "color-scheme"]


def _plain(value):
    while isinstance(value, QDBusVariant):
        value = value.variant()
    return value


class Desktop(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.switch = None  # 1: dark, 2: light, 0: no wish, None: the desktop does not say
        if not LINUX or QGuiApplication.platformName() in ("offscreen", "minimal"):  # no desktop, as in the tests
            return
        bus = QDBusConnection.sessionBus()
        bus.connect(*PORTAL, "SettingChanged", self, SLOT("heard(QDBusMessage)"))
        for method in ("ReadOne", "Read"):  # the second is for older desktops
            ask = QDBusMessage.createMethodCall(*PORTAL, method)
            ask.setArguments(SETTING)
            answer = bus.call(ask, QDBus.CallMode.Block, 1000)
            if answer.type() == QDBusMessage.MessageType.ReplyMessage and answer.arguments():
                self.switch = _plain(answer.arguments()[0])
                break

    @Slot(QDBusMessage)
    def heard(self, message):
        said = message.arguments()
        if said[:2] == SETTING and len(said) == 3:
            self.switch = _plain(said[2])
            self.changed.emit()

    def dark(self):
        if self.switch in (1, 2):
            return self.switch == 1
        if self.switch == 0 and "GNOME" in os.environ.get("XDG_CURRENT_DESKTOP", ""):
            return False  # GNOME's switch has only "dark" and this
        return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
