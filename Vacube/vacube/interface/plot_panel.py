"""Lay out a grid of sensor plots for one measurement type."""

from PySide6 import QtCore, QtWidgets
from vacube.interface.axis_limits import AxisLimitControls
from vacube.interface.sensor_plot import SensorPlot, PlotViewState
from vacube.interface.shared_widgets import label


class PlotPanel(QtWidgets.QWidget):
    """Every plot for one kind of quantity, plus one with all of them."""

    enlarge = QtCore.Signal(object)
    zoomed = QtCore.Signal()
    limits_changed = QtCore.Signal()
    renamed = QtCore.Signal(object, str)

    def __init__(self, kind, title, channels, columns, colors, settings_data, states, parent=None):
        super().__init__(parent)
        self.kind, self.columns = kind, columns
        limits = settings_data["limits"]
        self.box = AxisLimitControls(limits[kind], lambda: kind == "pressure", "Y axis, all plots")
        self.box.changed.connect(self.limits_changed)
        head = QtWidgets.QHBoxLayout()
        head.setContentsMargins(4, 0, 4, 0)
        head.addWidget(label(title, "temp-heading" if kind == "temp" else "pressure-heading"))
        head.addWidget(label("K" if kind == "temp" else "Torr · log", "soft"))
        head.addStretch()
        # Keep detailed scale adjustments available but out of the live view.
        self.scale_button = QtWidgets.QPushButton("Y limits")
        self.scale_button.setCheckable(True)
        self.scale_button.setToolTip("Set the shared vertical axis limits")
        head.addWidget(self.scale_button)
        self.scale_button.toggled.connect(self.box.setVisible)
        self.box.hide()

        def make(channels, name, key, own):
            state = states.setdefault(key, PlotViewState(kind == "pressure"))
            t = SensorPlot(channels, name, kind, colors, state, own, limits[kind], parent=self)
            t.enlarge.connect(self.enlarge)
            t.zoomed.connect(self.zoomed)
            t.renamed.connect(self.renamed)
            return t

        names = list(dict.fromkeys(c.group for c in channels))
        channels = sorted(channels, key=lambda c: (c.group == "", names.index(c.group)))
        self.singles = [make([c], c.name, c.key, c.channel_settings) for c in channels]
        self.all = make(channels, f"All {title.lower()}", kind + "_all", limits[kind + "_all"])
        self.tiles = self.singles + [self.all]
        self.grid = QtWidgets.QGridLayout()
        self.grid.setSpacing(6)
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(6)
        v.addLayout(head)
        v.addWidget(self.box, alignment=QtCore.Qt.AlignRight)
        v.addLayout(self.grid, 1)
        self.shown = None
        self.arrange(None)

    def set_columns(self, n):
        if n != self.columns:
            self.columns, self.shown = n, None
            for c in range(self.grid.columnCount()):
                self.grid.setColumnStretch(c, 0)

    def arrange(self, snapshot):
        """Old-log gauges get a plot only while the dates on screen have data."""
        shown = [
            t
            for t in self.singles
            if t.channels[0].instrument_definition.recordable
            or (snapshot and t.channels[0].instrument_definition.instrument_id in snapshot.data)
        ]
        if shown == self.shown:
            return
        self.shown = shown
        for t in self.tiles:
            self.grid.removeWidget(t)
            t.setVisible(t in shown or t is self.all)
        for r in range(self.grid.rowCount()):
            self.grid.setRowStretch(r, 0)
            self.grid.setRowMinimumHeight(r, 0)
        n, cols = len(shown), self.columns
        for i, t in enumerate(shown):
            self.grid.addWidget(t, i // cols, i % cols)
        full, left = divmod(n, cols)
        if left:  # the "all" plot fills the rest of the last row
            self.grid.addWidget(self.all, full, left, 1, cols - left)
            rows = full + 1
        else:  # or takes a row of its own
            extra = 1
            self.grid.addWidget(self.all, full, 0, extra, cols)
            rows = full + extra
        for r in range(rows):
            self.grid.setRowStretch(r, 1)
            self.grid.setRowMinimumHeight(r, 100)
        for c in range(cols):
            self.grid.setColumnStretch(c, 1)

    def show_data(self, snapshot, x):
        self.arrange(snapshot)
        for t in self.shown + [self.all]:
            t.show_data(snapshot, x)

    def update_values(self, recorders):
        for t in self.shown:
            t.update_value(recorders)
