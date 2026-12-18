"""Decorative gradient below a single trend, in displayed axis coordinates."""
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtGui


class TrendShading(pg.GraphicsObject):
    def __init__(self, view, curve, color):
        super().__init__()
        self.view, self.curve, self.color = view, curve, color
        self.setZValue(-110)  # behind grid and line
        view.sigRangeChanged.connect(self._moved)
        view.sigResized.connect(self._moved)

    def _moved(self, *_):
        self.prepareGeometryChange()
        self.update()

    def boundingRect(self):
        return QtCore.QRectF(self.view.viewRect())

    def paint(self, painter, *_):
        if not self.curve.isVisible():
            return
        x, y = self.curve.getData()  # already transformed for logarithmic axes
        if x is None or y is None or len(x) < 2:
            return
        rect = self.boundingRect()
        bottom, top = rect.top(), rect.bottom()  # data coordinates increase upward
        if top <= bottom:
            return
        gradient = QtGui.QLinearGradient(0, bottom, 0, top)
        pale, strong = QtGui.QColor(self.color), QtGui.QColor(self.color)
        pale.setAlpha(0)
        strong.setAlpha(65)
        gradient.setColorAt(0, pale)
        gradient.setColorAt(1, strong)
        painter.save()
        painter.setClipRect(rect)
        painter.setPen(QtCore.Qt.NoPen)
        painter.setBrush(QtGui.QBrush(gradient))
        # Split at missing readings; never shade across a data gap.
        valid = np.isfinite(x) & np.isfinite(y)
        edges = np.flatnonzero(np.diff(np.r_[False, valid, False]))
        for a, b in zip(edges[::2], edges[1::2]):
            if b - a < 2:
                continue
            path = QtGui.QPainterPath(QtCore.QPointF(float(x[a]), bottom))
            for i in range(a, b):
                path.lineTo(float(x[i]), float(y[i]))
            path.lineTo(float(x[b - 1]), bottom)
            path.closeSubpath()
            painter.drawPath(path)
        painter.restore()
