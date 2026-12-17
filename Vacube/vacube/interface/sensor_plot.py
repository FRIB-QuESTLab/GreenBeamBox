"""One reusable sensor plot and its independent zoom state.

A plot can display a single channel or a group of channels. The smaller plot
and its enlarged counterpart share the same view state.
"""

import math
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets

from vacube.data import log_files, plot_sampling
from vacube.exports import plot_export
from vacube.interface.plot_axes import PlotGrid, TimeAxis, ValueAxis
from vacube.interface.plot_interaction import InteractivePlot, Crosshair
from vacube.interface.shared_widgets import dot, format_reading, label

MAX_SPAN = 31 * 86400
WORDS = {"NOCBL": "No cable", "OPEN": "Not connected", "OFF": "Off"}


class PlotViewState:
    """A tile's own zoom and scale. Shared with its enlarged copy."""

    def __init__(self, log_y):
        self.x = None  # None follows the time range chosen at the top
        self.log_y = log_y
        self.hidden = set()  # channel keys switched off in an "all" plot


class SensorPlot(QtWidgets.QFrame):
    """One plot with its own time zoom. Holds one channel, or all of a kind."""

    enlarge = QtCore.Signal(object)
    zoomed = QtCore.Signal()

    def __init__(self, channels, title, kind, colors, state, limits, fallback, big=False):
        super().__init__()
        self.setObjectName("tile")
        self.channels, self.title, self.kind = channels, title, kind
        self.colors, self.state, self.big = colors, state, big
        self.limits, self.fallback = limits, fallback
        self.single = len(channels) == 1 and not title.startswith("All ")
        self.snapshot, self.shared_x, self._busy = None, (0, 1), False
        self.unit = channels[0].instrument_definition.unit

        head = QtWidgets.QHBoxLayout()
        head.setContentsMargins(10, 5, 10, 0)
        head.setSpacing(6)
        if self.single:
            d = dot(channels[0].color, 10)
            if channels[0].dashed:
                d.setStyleSheet(f"background:{channels[0].color}; border-radius:2px;")
            head.addWidget(d)
        head.addWidget(label(title, "tilename"))
        if self.single and channels[0].group:
            head.addWidget(label(channels[0].group, "soft"))
        head.addStretch()
        self.reset = QtWidgets.QPushButton("Reset zoom")
        self.reset.setObjectName("small")
        self.reset.clicked.connect(self.reset_zoom)
        keep = self.reset.sizePolicy()
        keep.setRetainSizeWhenHidden(False)
        self.reset.setSizePolicy(keep)
        head.addWidget(self.reset)
        self.latest = label("latest", "soft")
        self.latest.setToolTip("The current reading, not one from the dates on this plot")
        self.latest.hide()
        head.addWidget(self.latest)
        self.value = label("–", "bigvalue" if big else "value")
        self.value.setVisible(self.single)
        head.addWidget(self.value)
        unit = label(self.unit, "soft")
        head.addWidget(unit)

        ink = colors["ink"]
        axes = {
            side: (TimeAxis if side in ("bottom", "top") else ValueAxis)(side, ink)
            for side in ("bottom", "top", "left", "right")
        }
        self.plot = p = InteractivePlot(axisItems=axes, background=colors["card"])
        item = p.getPlotItem()
        for side in axes:
            item.showAxis(side)
        symbol = "T" if kind == "temp" else "P"
        axes["left"].setLabel(
            f"{plot_export.NAMES[kind]} ({self.unit})" if big else f"<i>{symbol}</i> ({self.unit})",
            color=ink,
        )
        axes["left"].setWidth(72 if big else 62)
        if big:
            axes["bottom"].setLabel("Local time", color=ink)
        item.layout.setContentsMargins(2, 6, 14, 4)
        item.setMenuEnabled(False)
        item.hideButtons()
        item.setMouseEnabled(x=True, y=False)
        self.curves = [
            (c, item.plot(pen=c.pen(), connect="finite", antialias=True)) for c in channels
        ]
        self.dots = [
            item.plot(pen=None, symbol="o", symbolSize=4, symbolPen=None, symbolBrush=c.color)
            for c in channels
        ]
        self.line = Crosshair(p, colors["soft"])
        self.view_box = item.getViewBox()
        self.view_box.disableAutoRange()
        self.view_box.addItem(
            PlotGrid(self.view_box, axes["bottom"], axes["left"], colors["grid"]), ignoreBounds=True
        )
        self.view_box.sigXRangeChanged.connect(self._x_changed)
        p.scene().sigMouseMoved.connect(self._mouse)
        p.left.connect(self._leave)
        p.double_clicked.connect(lambda: self.enlarge.emit(self))
        p.setMinimumSize(120, 70)
        self.settle = QtCore.QTimer(self, singleShot=True, interval=30)
        self.settle.timeout.connect(self._settled)

        self.tip = label("", "tip")
        self.tip.setParent(p)
        self.tip.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.tip.hide()
        self.empty = label("", "soft")
        self.empty.setParent(p)
        self.empty.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        if not big:
            p.setToolTip("Scroll to zoom, drag to move, double-click to enlarge")
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addLayout(head)
        v.addWidget(p, 1)
        self.apply_log()

    def mouseDoubleClickEvent(self, e):
        self.enlarge.emit(self)

    # ---- zoom ----
    @property
    def x(self):
        return self.state.x or self.shared_x

    def _x_changed(self, _vb, r):
        if self._busy:
            return
        self._leave()
        lo, hi = r
        width = min(max(hi - lo, 60), MAX_SPAN)
        mid = (lo + hi) / 2
        hi = min(mid + width / 2, log_files.current_time_seconds() + width / 2)
        self.state.x = (hi - width, hi)
        if not self.settle.isActive():  # restarting would starve a long drag
            self.settle.start()

    def _settled(self):
        self.draw()
        self.zoomed.emit()

    def reset_zoom(self):
        self.state.x = None
        self._settled()

    # ---- drawing ----
    def apply_log(self):
        self.plot.getPlotItem().setLogMode(y=self.state.log_y)

    def show_data(self, snapshot, shared_x):
        self.snapshot, self.shared_x = snapshot, shared_x
        self.draw()

    def series(self, channel):
        got = (
            self.snapshot.data.get(channel.instrument_definition.instrument_id)
            if self.snapshot
            else None
        )
        if not got:
            return np.empty(0), np.empty(0)
        t, v = got
        a, b = np.searchsorted(t, self.x)
        a, b = max(0, a - 1), min(len(t), b + 1)
        return t[a:b], v[a:b, channel.channel_index]

    def draw(self):
        self._busy = True
        lo, hi, x = math.inf, -math.inf, self.x
        bins = 1200 if self.big else 400
        for (channel, curve), dots in zip(self.curves, self.dots):
            show = channel.key not in self.state.hidden
            curve.setVisible(show)
            dots.setVisible(show)
            if not show:
                continue
            t, y = self.series(channel)
            inside = y[(t >= x[0]) & (t <= x[1]) & np.isfinite(y)]
            if len(inside):
                lo, hi = min(lo, inside.min()), max(hi, inside.max())
            curve.setData(*plot_sampling.reduce_plot_points(t, y, bins))
            dots.setData(*plot_sampling.isolated_readings(t, y))
        self.view_box.setXRange(*x, padding=0)
        self._set_y(lo, hi)
        self._busy = False
        self.reset.setVisible(self.state.x is not None)
        self.empty.setText(
            "" if math.isfinite(lo) else "Loading…" if self.snapshot is None else "No readings"
        )
        self._place_empty()
        if not self.line.isHidden():
            self.line.retake()

    def _set_y(self, lo, hi):
        log_y = self.state.log_y
        if math.isinf(lo):
            lo, hi = (1e-8, 1e3) if self.kind == "pressure" else (1, 300)
        # Keep a minimum span, so steady readings look steady and sensor noise
        # is not blown up to fill the plot.
        if log_y:
            lo, hi = math.log10(max(lo, 1e-12)), math.log10(max(hi, 1e-12))
            least = 1.2 if self.kind == "pressure" else 0.1
        else:
            least = max(abs(hi) * 0.1, 1e-12)
        pad = max((hi - lo) * 0.08, (least - (hi - lo)) / 2)
        lo, hi = lo - pad, hi + pad
        ends = []
        for k, auto in (("ymin", lo), ("ymax", hi)):
            v = self.limits[k] if self.limits[k] is not None else self.fallback[k]
            if v is not None and log_y:
                v = math.log10(v) if v > 0 else None
            ends.append(auto if v is None else v)
        if ends[0] < ends[1]:
            self.view_box.setYRange(*ends, padding=0)

    # ---- saving ----
    def lines(self):
        """What is on screen, at full resolution."""
        return [
            (channel.name, channel.print_color, channel.dashed, *self.series(channel))
            for channel, curve in self.curves
            if curve.isVisible() and np.isfinite(self.series(channel)[1]).any()
        ]

    def save(self, path, what):
        lines = self.lines()
        if what == "csv":
            return plot_export.save_csv(path, lines, self.unit, self.x)
        y = self.view_box.viewRange()[1]
        if self.state.log_y:
            y = [10**v for v in y]
        plot_export.save_figure(
            path, lines, self.kind, self.unit, self.x, y, self.state.log_y, what
        )

    # ---- hover ----
    def _mouse(self, pos):
        if not self.view_box.sceneBoundingRect().contains(pos):
            return self._leave()
        x = self.view_box.mapSceneToView(pos).x()
        lines, when = [], None
        for channel, curve in self.curves:
            if not curve.isVisible():
                continue
            t, y = self.series(channel)
            if not len(t):
                continue
            k = int(np.argmin(np.abs(t - x)))
            if np.isnan(y[k]) or abs(t[k] - x) > max(
                log_files.GAP_S, (self.x[1] - self.x[0]) / 200
            ):
                continue
            when = t[k] if when is None else when
            lines.append(
                f"<span style='color:{channel.color}'>{'■' if channel.dashed else '●'}</span> "
                f"{channel.name}&nbsp;&nbsp;<b>{format_reading(y[k], self.kind)}</b> {self.unit}"
            )
        at = self.plot.mapFromScene(pos)
        box = self.plot.mapFromScene(self.view_box.sceneBoundingRect()).boundingRect()
        self.line.point(at.x(), box.top(), box.bottom())
        if not lines:
            self.tip.hide()
            return
        self.tip.setText(
            f"{log_files.seconds_to_time(when):%b %d, %H:%M:%S}<br>" + "<br>".join(lines)
        )
        self.tip.adjustSize()
        left = at.x() + 14
        if left + self.tip.width() > self.plot.width():
            left = at.x() - 14 - self.tip.width()
        top = min(at.y() - 20, self.plot.height() - self.tip.height() - 2)
        self.tip.move(int(max(0, left)), int(max(0, top)))
        self.tip.show()
        self.tip.raise_()

    def _leave(self):
        self.line.hide()
        self.tip.hide()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._leave()
        self._place_empty()

    def _place_empty(self):
        self.empty.adjustSize()
        mid = self.plot.mapFromScene(self.view_box.sceneBoundingRect().center())
        self.empty.move(mid.x() - self.empty.width() // 2, mid.y() - self.empty.height() // 2)

    def update_value(self, recorders):
        if not self.single:
            return
        channel = self.channels[0]
        got = (
            self.snapshot.latest.get(channel.instrument_definition.instrument_id)
            if self.snapshot
            else None
        )
        recording_worker = recorders.get(channel.instrument_definition.instrument_id)
        note = (
            recording_worker.notes.get(channel.channel_index)
            if recording_worker and recording_worker.active
            else None
        )
        text, stale = "–", True
        if note:
            text = WORDS.get(note, note)
        elif got:
            t, values, step = got
            text = format_reading(values[channel.channel_index], self.kind)
            stale = log_files.current_time_seconds() - t > max(3 * step, 90)
            self.latest.setVisible(text != "–" and not self.x[0] <= t <= self.x[1] + 2 * step)
        self.value.setText(text)
        flag = "true" if stale else "false"
        if self.value.property("stale") != flag:
            self.value.setProperty("stale", flag)
            self.value.style().unpolish(self.value)
            self.value.style().polish(self.value)
