"""Enlarge a plot over a blurred snapshot of the dashboard."""

import logging
from PySide6 import QtCore, QtGui, QtWidgets
from vacube.data import log_files
from vacube.interface.sensor_plot import SensorPlot
from vacube.interface.axis_limits import AxisLimitControls
from vacube.interface.shared_widgets import label


def blurred(widget):
    """A soft-focus picture of a widget."""
    shot = widget.grab()
    small = shot.scaled(shot.size() / 3, QtCore.Qt.KeepAspectRatio, QtCore.Qt.SmoothTransformation)
    small.setDevicePixelRatio(1)
    scene = QtWidgets.QGraphicsScene()
    item = scene.addPixmap(small)
    effect = QtWidgets.QGraphicsBlurEffect()
    effect.setBlurRadius(7)
    item.setGraphicsEffect(effect)
    out = QtGui.QPixmap(small.size())
    out.fill(widget.palette().window().color())
    p = QtGui.QPainter(out)
    area = QtCore.QRectF(small.rect())
    scene.render(p, area, area)
    p.end()
    return out


class EnlargedPlot(QtWidgets.QWidget):
    """One plot brought forward over a blurred window. Esc, the close button or
    a click outside puts it back."""

    closed = QtCore.Signal()
    limits_changed = QtCore.Signal()

    def __init__(self, source, window):
        super().__init__(window)
        self.source, self.page = source, window.centralWidget()
        self.backdrop = blurred(self.page)
        c = source.colors
        self.tint = QtGui.QColor(c["page"])
        self.tint.setAlpha(70)
        self.card = QtWidgets.QFrame(self)
        self.card.setObjectName("bigcard")
        self.tile = SensorPlot(
            source.channels,
            source.title,
            source.kind,
            c,
            source.state,
            source.limits,
            source.fallback,
            big=True,
            parent=self.card,
        )
        self.tile.setObjectName("plain")
        self.tile.zoomed.connect(source.draw)
        self.tile.zoomed.connect(source.zoomed)
        self.tile.enlarge.connect(lambda _: self.finish())
        self.limits = AxisLimitControls(source.limits, lambda: source.state.log_y, "Y axis")
        self.limits.changed.connect(self._redraw)
        self.limits.changed.connect(self.limits_changed)
        log_btn = QtWidgets.QPushButton("Log scale")
        log_btn.setCheckable(True)
        log_btn.setChecked(source.state.log_y)
        log_btn.toggled.connect(self._log)
        self.save_btn = QtWidgets.QPushButton("Save")
        menu = QtWidgets.QMenu(self.save_btn)
        for text, what in (
            ("Figure, single column (3.4 in)…", "single"),
            ("Figure, double column (7 in)…", "double"),
            ("Data as CSV…", "csv"),
        ):
            menu.addAction(text, lambda w=what: self.save(w))
        self.save_btn.setMenu(menu)
        close = QtWidgets.QPushButton("Close")
        close.setToolTip("Esc also closes this")
        close.clicked.connect(self.finish)
        bar = QtWidgets.QHBoxLayout()
        bar.addWidget(label("Scroll to zoom, drag to move", "soft"))
        bar.addStretch()
        for w in (self.limits, log_btn, self.save_btn, close):
            bar.addWidget(w)
        v = QtWidgets.QVBoxLayout(self.card)
        v.setContentsMargins(14, 12, 14, 10)
        v.addLayout(bar)
        if not self.tile.single:
            v.addLayout(self._legend())
        v.addWidget(self.tile, 1)
        self.setFocusPolicy(QtCore.Qt.StrongFocus)
        self.setAttribute(QtCore.Qt.WA_OpaquePaintEvent)
        self.page.setUpdatesEnabled(False)  # nothing behind this needs drawing
        self.setGeometry(self.page.geometry())
        start = QtCore.QRect(source.mapTo(self.page, QtCore.QPoint(0, 0)), source.size())
        self.card.setGeometry(start)
        self.tile.show_data(source.snapshot, source.shared_x)
        self.show()
        self.raise_()
        self.setFocus()
        self.grow = QtCore.QPropertyAnimation(self.card, b"geometry", self)
        self.grow.setDuration(140)
        self.grow.setEasingCurve(QtCore.QEasingCurve.OutCubic)
        self.grow.setStartValue(start)
        self.grow.setEndValue(self._target())
        self.grow.start()

    def _legend(self):
        row = QtWidgets.QHBoxLayout()
        row.setSpacing(6)
        row.addWidget(label("Lines", "soft"))
        for channel in self.tile.channels:
            b = QtWidgets.QPushButton(channel.name)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setChecked(channel.key not in self.tile.state.hidden)
            b.setToolTip("Show or hide this line")
            pm = QtGui.QPixmap(12, 12)
            pm.fill(QtGui.QColor(channel.color))
            b.setIcon(QtGui.QIcon(pm))
            b.toggled.connect(lambda on, k=channel.key: self._toggle(k, on))
            row.addWidget(b)
        row.addStretch()
        return row

    def _toggle(self, key, on):
        (self.tile.state.hidden.discard if on else self.tile.state.hidden.add)(key)
        self._redraw()

    def _log(self, on):
        self.tile.state.log_y = on
        self.tile.apply_log()
        self.source.apply_log()
        self._redraw()

    def save(self, what):
        if not self.tile.lines():
            QtWidgets.QMessageBox.information(self, "Nothing to save", "This plot has no readings.")
            return
        day = log_files.seconds_to_time(self.tile.x[0])
        name = f"{self.tile.title} {day:%Y-%m-%d}"
        kinds = (
            "CSV (*.csv)"
            if what == "csv"
            else "PDF, best for papers (*.pdf);;SVG, editable (*.svg);;PNG, 600 dpi (*.png)"
        )
        start = QtCore.QStandardPaths.writableLocation(QtCore.QStandardPaths.DocumentsLocation)
        path, chosen = QtWidgets.QFileDialog.getSaveFileName(self, "Save", f"{start}/{name}", kinds)
        if not path:
            return
        ext = chosen.split("*")[1].rstrip(")")
        if not path.lower().endswith((".pdf", ".svg", ".png", ".csv")):
            path += ext
        self.setCursor(QtCore.Qt.WaitCursor)
        try:
            self.tile.save(path, what)
        except Exception as e:
            logging.getLogger(__name__).exception("saving failed")
            QtWidgets.QMessageBox.warning(self, "Not saved", f"Could not save {path}\n{e}")
        finally:
            self.unsetCursor()

    def _redraw(self):
        self.tile.draw()
        self.source.draw()

    def _target(self):
        w, h = int(self.width() * 0.78), int(self.height() * 0.78)
        return QtCore.QRect((self.width() - w) // 2, (self.height() - h) // 2, w, h)

    def follow_window(self):
        self.grow.stop()
        self.setGeometry(self.page.geometry())
        self.card.setGeometry(self._target())

    def paintEvent(self, _):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.SmoothPixmapTransform)
        if not self.backdrop.isNull():
            p.drawPixmap(self.rect(), self.backdrop)
        p.fillRect(self.rect(), self.tint)

    def mousePressEvent(self, e):
        if not self.card.geometry().contains(e.position().toPoint()):
            self.finish()

    def keyPressEvent(self, e):
        if e.key() == QtCore.Qt.Key_Escape:
            self.finish()

    def finish(self):
        self.grow.stop()
        self.hide()
        self.page.setUpdatesEnabled(True)
        if self.tile.settle.isActive():  # closed in the middle of a zoom
            self.tile.settle.stop()
            self.tile._settled()
        self.closed.emit()
        self.backdrop = QtGui.QPixmap()
        self.deleteLater()
