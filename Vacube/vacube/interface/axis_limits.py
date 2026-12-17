"""Reusable controls for setting or automatically choosing the vertical axis limits."""

import math
from PySide6 import QtCore, QtWidgets
from vacube.interface.shared_widgets import label


class AxisLimitControls(QtWidgets.QWidget):
    """Y min / Y max / Auto. Writes into a settings dict."""

    changed = QtCore.Signal()

    def __init__(self, limits, is_log, text):
        super().__init__()
        self.limits, self.is_log = limits, is_log
        self.setSizePolicy(QtWidgets.QSizePolicy.Maximum, QtWidgets.QSizePolicy.Fixed)
        self.problem = label("", "problem")
        self.boxes = []
        h = QtWidgets.QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(6)
        h.addWidget(self.problem)
        h.addWidget(label(text, "soft"))
        for key, hint in (("ymin", "min"), ("ymax", "max")):
            e = QtWidgets.QLineEdit("" if limits[key] is None else f"{limits[key]:g}")
            e.setPlaceholderText(hint)
            e.setFixedWidth(64)
            e.setToolTip("Leave blank for automatic. 1e-7 is fine.")
            e.editingFinished.connect(self.read)
            self.boxes.append(e)
            h.addWidget(e)
        auto = QtWidgets.QPushButton("Auto")
        auto.clicked.connect(self.auto)
        h.addWidget(auto)

    def auto(self):
        for e in self.boxes:
            e.clear()
        self.read()

    def read(self):
        values = []
        for e in self.boxes:
            text = e.text().strip()
            try:
                v = float(text) if text else None
                if v is not None and not math.isfinite(v):
                    raise ValueError
                values.append(v)
            except ValueError:
                self.problem.setText(f"“{text}” is not a number")
                return
        a, b = values
        if a is not None and b is not None and a >= b:
            self.problem.setText("Min must be below max")
        elif self.is_log() and any(v is not None and v <= 0 for v in values):
            self.problem.setText("A log scale needs limits above 0")
        else:
            self.problem.setText("")
            if (self.limits["ymin"], self.limits["ymax"]) != (a, b):
                self.limits.update(ymin=a, ymax=b)
                self.changed.emit()
