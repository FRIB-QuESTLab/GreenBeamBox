"""Mouse double-click handling and the crosshair drawn over a cached plot image."""

import pyqtgraph as pg
from PySide6 import QtCore, QtGui, QtWidgets


class InteractivePlot(pg.PlotWidget):
    double_clicked = QtCore.Signal()
    left = QtCore.Signal()

    def __init__(self, **kw):
        super().__init__(**kw)
        # Partial repaints can leave stray marks behind on screen.
        self.setViewportUpdateMode(QtWidgets.QGraphicsView.FullViewportUpdate)

    def mouseDoubleClickEvent(self, e):
        self.double_clicked.emit()
        e.accept()

    def leaveEvent(self, e):
        super().leaveEvent(e)
        self.left.emit()


class Crosshair(QtWidgets.QWidget):
    """Shows a picture of the plot with a line on it while the mouse is over it.
    Moving the line then costs almost nothing, however busy the plot is."""

    def __init__(self, plot, color):
        super().__init__(plot)
        self.plot, self.color, self.at, self.picture = plot, QtGui.QColor(color), 0.0, None
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.setAttribute(QtCore.Qt.WA_OpaquePaintEvent)
        self.hide()

    def point(self, x, top, bottom):
        if self.isHidden():
            self.retake()
            self.show()
        self.at, self.top, self.bottom = x, top, bottom
        self.update()

    def retake(self):
        view = self.plot.viewport()
        self.setGeometry(view.geometry())
        self.picture = view.grab()
        self.update()

    def hideEvent(self, e):
        self.picture = None

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        if self.picture:
            p.drawPixmap(0, 0, self.picture)
        p.setPen(self.color)
        p.drawLine(QtCore.QPointF(self.at, self.top), QtCore.QPointF(self.at, self.bottom))
