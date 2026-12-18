"""Status and recording controls for one instrument."""

from PySide6 import QtCore, QtWidgets

from vacube.data import log_files
from vacube.interface.shared_widgets import format_elapsed_time, dot, label, color_status_dot


class InstrumentStatus(QtWidgets.QFrame):
    """One instrument's state and its Record/Stop button, on a single line."""

    clicked = QtCore.Signal(str)

    def __init__(self, instrument_definition, colors, settings_data):
        super().__init__()
        self.setObjectName("card")
        self.instrument_definition, self.colors, self.settings_data = (
            instrument_definition,
            colors,
            settings_data,
        )
        self.dot = dot(colors["idle"], 10)
        self.text = label("", "instrument-status")
        self.text.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        self.full = ""
        self.button = QtWidgets.QPushButton("Record", self)
        self.button.setObjectName("small")
        self.button.setVisible(not settings_data["view_only"])
        self.button.clicked.connect(lambda: self.clicked.emit(instrument_definition.instrument_id))
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(5, 1, 5, 1)
        layout.setSpacing(0)
        top = QtWidgets.QHBoxLayout()
        top.setSpacing(4)
        top.addWidget(self.dot)
        short = {"lakeshore": "LS218", "ls331": "LS331", "xgs": "XGS600"}
        name = label(short.get(instrument_definition.instrument_id, instrument_definition.label), "instrument-name")
        name.setToolTip(instrument_definition.label)
        top.addWidget(name)
        top.addStretch()
        top.addWidget(self.button)
        layout.addLayout(top)
        layout.addWidget(self.text)

    def refresh(self, recording_worker, snapshot, elsewhere):
        latest = snapshot.latest.get(self.instrument_definition.instrument_id) if snapshot else None
        age = log_files.current_time_seconds() - latest[0] if latest else None
        color, text, btn, enabled = "idle", "", "Record", True
        if recording_worker and recording_worker.active:
            btn = "Stop"
            if recording_worker.state == recording_worker.RECORDING:
                color, text = "good", f"Recording every {recording_worker.interval:g} s"
                if recording_worker.unsaved:
                    color = "warn"
                    text = (
                        f"Log folder unreachable. Holding {len(recording_worker.unsaved)} readings."
                    )
            elif recording_worker.state == recording_worker.CONNECTING:
                color, text = "warn", "Connecting…"
            elif recording_worker.state == recording_worker.STOPPING:
                color, text, btn, enabled = "warn", "Stopping…", "Stopping…", False
            else:
                color, text = "bad", f"Reconnecting. {recording_worker.message}"
            if recording_worker.unsaved:
                color = "warn"
                text = f"LOG WRITE ERROR · {len(recording_worker.unsaved)} held"
        elif recording_worker and recording_worker.message:
            color, text = "bad", recording_worker.message
        elif snapshot and self.instrument_definition.instrument_id in snapshot.errors:
            color, text = "bad", snapshot.errors[self.instrument_definition.instrument_id]
        elif elsewhere:
            color, text = "good", "Being recorded by another program"
        elif age is not None:
            text = f"Not recording. Last reading {format_elapsed_time(age)} ago"
        elif (
            snapshot
            and not self.settings_data["instruments"][self.instrument_definition.instrument_id][
                "port"
            ]
        ):
            text = "Port not set. Choose it in Settings."
        else:
            text = "Not recording. No readings yet" if snapshot else "Loading…"
        color_status_dot(self.dot, self.colors[color])
        self.full = text
        self.text.setToolTip(text)
        self._elide()
        self.button.setText(btn)
        self.button.setEnabled(enabled)

    def _elide(self):
        self.text.setText(
            self.text.fontMetrics().elidedText(
                self.full, QtCore.Qt.ElideRight, max(40, self.text.width())
            )
        )

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._elide()
