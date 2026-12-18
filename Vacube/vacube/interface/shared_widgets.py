"""Small shared pieces: text formatting, channels and plot axes."""

import math

import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from vacube.interface.theme import PRINT_SERIES

SUP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def format_reading(v, kind):
    if v is None or not math.isfinite(v):
        return "–"
    if kind == "temp":
        return f"{v:.3f}" if v < 100 else f"{v:.2f}"
    if 0.01 <= v < 10000:
        return f"{v:#.3g}".rstrip(".") if v < 1000 else f"{v:.0f}"
    m, e = f"{v:.2e}".split("e")
    return f"{m} × 10{str(int(e)).translate(SUP)}"


def format_elapsed_time(seconds):
    s = max(0, int(seconds))
    if s < 60:
        return f"{s} s"
    if s < 3600:
        return f"{s // 60} min"
    if s < 2 * 86400:
        return f"{s // 3600} h {s % 3600 // 60} min"
    return f"{s // 86400} days"


def label(text, name=""):
    w = QtWidgets.QLabel(text)
    w.setObjectName(name)
    return w


def dot(color, size=10):
    w = QtWidgets.QLabel()
    w.setFixedSize(size, size)
    color_status_dot(w, color)
    return w


def color_status_dot(w, color):
    w.setStyleSheet(f"background:{color}; border-radius:{w.width() // 2}px;")


class Channel:
    """One measured quantity, combining its definition and the user's settings."""

    def __init__(self, instrument_definition, i, settings_data, colors):
        self.instrument_definition, self.channel_index, self.key = (
            instrument_definition,
            i,
            f"{instrument_definition.instrument_id}:{i}",
        )
        self.channel_settings = settings_data["channels"][self.key]
        self.name = self.channel_settings["name"] or instrument_definition.names[i]
        self.group = self.channel_settings["group"]
        slot = {"mks902b": 3, "mks925": 5}.get(
            instrument_definition.instrument_id, i
        )  # 331 reuses 1-2, dashed
        self.color = colors["series"][slot]
        self.print_color = PRINT_SERIES[slot]
        self.dashed = instrument_definition.instrument_id not in ("lakeshore", "xgs")
        self.on = self.channel_settings["show"]

    def pen(self):
        return pg.mkPen(
            self.color, width=1.4, style=QtCore.Qt.DashLine if self.dashed else QtCore.Qt.SolidLine
        )
