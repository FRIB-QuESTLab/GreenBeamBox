"""Minimal axes and major gridlines for monitoring plots."""

import math

import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui

from vacube.data import log_files
from vacube.interface.theme import font_family


LABEL_GAP = 13  # pixels from one label to the next, so they never overlap
# Round pressures to label, from sparse to dense: (smallest step, digits).
ROUND_PRESSURES = [(1, [1]), (1, [1, 2, 5]), (0.5, [1, 1.5, 2, 3, 5, 7])] + [
    (step, np.arange(round(1 / step), round(10 / step)) * step)
    for step in (1, 0.5, 0.2, 0.1, 0.05, 0.02, 0.01)
]


class _Axis(pg.AxisItem):
    def __init__(self, side, ink):
        super().__init__(
            side, pen=pg.mkPen(None), textPen=ink, tickPen=pg.mkPen(None)
        )
        self.setStyle(
            tickLength=0, maxTextLevel=0, tickAlpha=0, showValues=side in ("bottom", "left")
        )
        font = QtGui.QFont(font_family())
        font.setPixelSize(11)
        self.setTickFont(font)
        self.enableAutoSIPrefix(False)
        if side in ("top", "right"):
            (self.setHeight if side == "top" else self.setWidth)(1)


def _multiples(lo, hi, step):
    return list(np.arange(math.ceil(lo / step - 1e-9), math.floor(hi / step + 1e-9) + 1) * step)


class ValueAxis(_Axis):
    """Temperature or pressure, linear or logarithmic."""

    def tickValues(self, lo, hi, size):
        if not hi > lo:
            return []
        if not self.logMode:
            rough = (hi - lo) / max(4, size / 42)
            ten = 10.0 ** math.floor(math.log10(rough))
            m = next(m for m in (1, 2, 5, 10) if m * ten >= rough * 0.999)
            while (count := len(_multiples(lo, hi, m * ten))) < 4:
                # Aim for four scale marks, but only while the labels still fit.
                finer = {10: (5, ten), 5: (2, ten), 2: (1, ten), 1: (5, ten / 10)}[m]
                fits = finer[0] * finer[1] / (hi - lo) * size >= LABEL_GAP
                if count >= 2 and not fits:
                    break
                m, ten = finer
            return [
                (m * ten, _multiples(lo, hi, m * ten)),
                (0, _multiples(lo, hi, m * ten / (4 if m == 2 else 5))),
            ]
        a, b = math.ceil(lo - 1e-9), math.floor(hi + 1e-9)
        inner = [math.log10(m) + d for d in range(a - 1, b + 1) for m in range(2, 10)]
        inner = [v for v in inner if lo <= v <= hi]
        step = max(1, math.ceil((b - a + 1) / max(4, size / 24)))
        decades = [float(v) for v in range(a, b + 1) if v % step == 0]
        if len(decades) >= (4 if step == 1 else 2):
            small = inner if step == 1 else [float(v) for v in range(a, b + 1)]
            return [(step, decades), (0, small)]
        # A narrower range: use the sparsest set of round values with four labels,
        # or failing that the fullest set whose labels still fit.
        best = []
        for step, digits in ROUND_PRESSURES:
            marks = [math.log10(m) + d for d in range(a - 1, b + 1) for m in digits]
            marks = [v for v in marks if lo <= v <= hi]
            gap = min(np.diff(marks), default=math.inf) / (hi - lo) * size
            if gap >= LABEL_GAP and len(marks) > len(best[1] if best else []):
                best = [step, marks]
                if len(marks) >= 4:
                    break
        if best and len(best[1]) >= 2:
            return [tuple(best), (0, inner)]
        # Zoomed in extremely far: use evenly spaced log coordinates.
        # Labels below convert these back to actual pressure values.
        return [((hi - lo) / 5, list(np.linspace(lo, hi, 6)[1:-1])), (0, inner)]

    def tickStrings(self, values, scale, spacing):
        if not self.logMode:
            places = max(0, -math.floor(math.log10(spacing) + 1e-9)) if spacing else 0
            return [f"{v + 0.0:.{places}f}" for v in values]
        out = []
        for v in values:
            e = math.floor(v + 1e-6)
            m = 10 ** (v - e)
            if math.isclose(m, 1, rel_tol=1e-5):
                m = 1.0
            digits = max(3, 2 - math.floor(math.log10(max(abs(spacing), 1e-12))))
            out.append(f"{m:.{digits}g}e{e}")
        return out


class TimeAxis(_Axis):
    """Clock times, with the date shown at midnight."""

    STEPS = [
        1,
        5,
        10,
        30,
        60,
        300,
        600,
        1800,
        3600,
        2 * 3600,
        3 * 3600,
        6 * 3600,
        8 * 3600,
        12 * 3600,
        86400,
        2 * 86400,
        5 * 86400,
        10 * 86400,
    ]

    def tickValues(self, lo, hi, size):
        if not hi > lo:
            return []
        want = (hi - lo) / max(1, size / 60)
        step = next((s for s in self.STEPS if s >= want), self.STEPS[-1])
        small = next((s for s in self.STEPS if step % s == 0 and 2 <= step / s <= 6), step)
        return [(step, _multiples(lo, hi, step)), (0, _multiples(lo, hi, small))]

    def tickStrings(self, values, scale, spacing):
        return [
            (
                f"{d:%b} {d.day}"
                if v % 86400 == 0
                else f"{d:%H:%M:%S}" if spacing < 60 else f"{d:%H:%M}"
            )
            for v in values
            for d in [log_files.seconds_to_time(v)]
        ]


class PlotGrid(pg.GraphicsObject):
    """Light lines at the numbered ticks, behind the data."""

    def __init__(self, view, bottom, left, color):
        super().__init__()
        self.view, self.bottom, self.left = view, bottom, left
        self.pen = pg.mkPen(color, width=1)  # one pixel at any zoom
        self.setZValue(-100)
        view.sigRangeChanged.connect(self._moved)
        view.sigResized.connect(self._moved)

    def _moved(self, *_):
        self.prepareGeometryChange()
        self.update()

    def boundingRect(self):
        return QtCore.QRectF(self.view.viewRect())

    def paint(self, p, *_):
        (x0, x1), (y0, y1) = self.view.viewRange()
        p.setPen(self.pen)
        for _, xs in self.bottom.tickValues(x0, x1, self.view.width())[:1]:
            for x in xs:
                p.drawLine(QtCore.QPointF(x, y0), QtCore.QPointF(x, y1))
        for _, ys in self.left.tickValues(y0, y1, self.view.height())[:1]:
            for y in ys:
                p.drawLine(QtCore.QPointF(x0, y), QtCore.QPointF(x1, y))
