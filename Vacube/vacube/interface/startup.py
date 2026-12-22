"""Transparent, resolution-independent startup logo and laser animation."""
import math
from PySide6 import QtCore, QtGui, QtWidgets


class StartupSplash(QtWidgets.QWidget):
    def __init__(self):
        super().__init__(None, QtCore.Qt.SplashScreen | QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        screen = QtGui.QGuiApplication.primaryScreen()
        geometry = screen.geometry()
        self.setGeometry(geometry)

        shot = screen.grabWindow(0)
        self.backdrop = QtGui.QPixmap()

        if not shot.isNull():
            import numpy as np
            from PIL import Image, ImageFilter

            img = shot.toImage().convertToFormat(
                QtGui.QImage.Format_RGBA8888
            )

            original = Image.frombytes(
                "RGBA", (img.width(), img.height()),
                bytes(img.bits()), "raw", "RGBA",
                img.bytesPerLine()
            )

            w, h = original.size
            dpr = shot.devicePixelRatio()

            x = np.linspace(-1, 1, w, dtype=np.float32)
            y = np.linspace(-1, 1, h, dtype=np.float32)

            distance = (
                (x[None, :] / 0.65)**2
                + (y[:, None] / 0.48)**2
            )

            strength = np.exp(-distance * 1.4)

            result = original.filter(
                ImageFilter.GaussianBlur(2 * dpr)
            )

            for radius, threshold in [(10, 0.0), (25, 0.3), (45, 0.6)]:
                blurred = original.filter(
                    ImageFilter.GaussianBlur(radius * dpr)
                )

                t = np.clip(
                    (strength - threshold) / 0.4, 0, 1
                )
                t = t*t*(3 - 2*t)

                mask = Image.fromarray(
                    np.rint(t * 255).astype(np.uint8)
                )

                result = Image.composite(blurred, result, mask)

            tint = Image.new(
                "RGBA", (w, h), (245, 249, 250, 255)
            )

            light = np.clip(
                0.12 + 0.80 * strength**0.35, 0, 1
            )

            mask = Image.fromarray(
                np.rint(light * 255).astype(np.uint8)
            )

            result = Image.composite(tint, result, mask)

            raw = result.tobytes()
            backdrop = QtGui.QImage(
                raw, w, h, w * 4,
                QtGui.QImage.Format_RGBA8888
            ).copy()

            self.backdrop = QtGui.QPixmap.fromImage(backdrop)
            self.backdrop.setDevicePixelRatio(dpr)

        self.progress = 0.0
        self.status = ""
        self.animation = QtCore.QVariantAnimation(self)
        self.animation.setEasingCurve(QtCore.QEasingCurve.InOutSine)
        self.animation.valueChanged.connect(self._frame)
        self.timer = QtCore.QTimer(self, interval=33, timerType=QtCore.Qt.PreciseTimer)
        self.timer.timeout.connect(self.update)
        self.timer.start()

    def _frame(self, value):
        self.progress = float(value)

    def set_progress(self, fraction, status=""):
        self.progress = max(0.0, min(1.0, float(fraction)))
        self.status = status
        self.update()

    def dismiss(self):
        self.timer.stop()
        self.animation.stop()
        self.close()

    def travel(self):
        """Run one uninterrupted, time-based beam sweep after initialization."""
        self.animation.setEasingCurve(QtCore.QEasingCurve.Linear)
        self.animation.setStartValue(0.0)
        self.animation.setEndValue(1.0)
        self.animation.setDuration(1200)
        loop = QtCore.QEventLoop()
        self.animation.finished.connect(loop.quit)
        self.animation.start()
        loop.exec(QtCore.QEventLoop.ExcludeUserInputEvents)
        self.animation.finished.disconnect(loop.quit)
        self.progress = 1.0
        self.repaint()

    def _fade(self, duration, update_opacity):
        """Ease between visibility states while Qt continues painting."""
        fade = QtCore.QVariantAnimation(self)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.setDuration(duration)
        fade.setEasingCurve(QtCore.QEasingCurve.InOutSine)
        fade.valueChanged.connect(update_opacity)
        loop = QtCore.QEventLoop()
        fade.finished.connect(loop.quit)
        update_opacity(0.0)
        fade.start()
        loop.exec(QtCore.QEventLoop.ExcludeUserInputEvents)
        update_opacity(1.0)
        fade.deleteLater()

    def reveal(self):
        self.setWindowOpacity(0.0)
        self.show()
        self._fade(320, self.setWindowOpacity)

    def finish(self, window):
        """Crossfade the completed logo into the already-built dashboard."""
        self.timer.stop()
        self.repaint()  # Display the completed laser and starburst first.
        window.setWindowOpacity(0.0)
        window.showMaximized()
        self.raise_()

        def crossfade(value):
            window.setWindowOpacity(float(value))
            self.setWindowOpacity(1.0 - float(value))

        self._fade(480, crossfade)
        window.setWindowOpacity(1.0)
        self.close()
        window.raise_()
        window.activateWindow()

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.TextAntialiasing)
        if not self.backdrop.isNull():
            p.drawPixmap(self.rect(), self.backdrop)
        p.translate(
            (self.width() - 840) / 2,
            (self.height() - 300) / 2
        )
        p.scale(840 / 720, 300 / 260)
        navy, teal, red = map(QtGui.QColor, ('#183747', '#86b9bd', '#d54b40'))
        def line(x1,y1,x2,y2,color,width=4):
            pen = QtGui.QPen(color, width)
            pen.setCapStyle(QtCore.Qt.FlatCap)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(x1,y1), QtCore.QPointF(x2,y2))
        def path(points, color, width=4):
            outline = QtGui.QPainterPath(QtCore.QPointF(*points[0]))
            for point in points[1:]:
                outline.lineTo(*point)
            pen = QtGui.QPen(color, width)
            pen.setCapStyle(QtCore.Qt.FlatCap)
            pen.setJoinStyle(QtCore.Qt.MiterJoin)
            p.setPen(pen)
            p.drawPath(outline)
        p.setPen(QtGui.QPen(navy,5))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawEllipse(QtCore.QRectF(83,45,82,82))
        line(124,100,124,145,navy,5)
        # Geometric lettering follows the original logo, without a raster image.
        u = QtGui.QPainterPath(QtCore.QPointF(181,69))
        u.lineTo(181,105); u.cubicTo(181,139,229,139,229,105); u.lineTo(229,69)
        p.setPen(QtGui.QPen(navy,5)); p.drawPath(u)
        for y,end in ((48,308),(88,292)):
            line(254,y,end,y,teal,5)
        s = QtGui.QPainterPath(QtCore.QPointF(367,54))
        s.cubicTo(344,39,315,47,320,66); s.cubicTo(325,83,369,87,369,108); s.cubicTo(369,126,350,130,330,130); s.lineTo(254,130)
        p.setPen(QtGui.QPen(teal,5)); p.drawPath(s)
        line(382,48,448,48,teal,5); line(415,48,415,130,teal,5)
        path([(467,48),(467,130),(511,130)],navy,5)
        b = QtGui.QPainterPath(QtCore.QPointF(516,130))
        b.lineTo(554,48); b.lineTo(592,130); b.lineTo(638,130)
        b.cubicTo(682,130,682,88,638,88)
        b.lineTo(613,88); b.lineTo(638,88)
        b.cubicTo(678,88,678,48,638,48); b.lineTo(602,48)
        pen = QtGui.QPen(navy,5); pen.setJoinStyle(QtCore.Qt.MiterJoin)
        p.setPen(pen); p.drawPath(b)
        p.setPen(QtCore.Qt.NoPen); p.setBrush(navy)
        p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(x,y) for x,y in [(40,146),(155,146),(143,183),(28,183)]]))
        f=QtGui.QFont('Segoe UI'); f.setPixelSize(27); f.setBold(True); f.setItalic(True)
        p.setFont(f); p.setPen(QtGui.QColor('white')); p.drawText(48,174,'WU')
        for x in (119,129,139): line(x,150,x-10,179,teal,3)
        x0,x1,y0,y1=149,554,165,108
        distance=self.progress*(x1-x0+y0-y1)
        line(x0,y0,min(x1,x0+distance),y0,red,3)
        if distance>x1-x0: line(x1,y0,x1,max(y1,y0-distance+x1-x0),red,3)
        line(541,178,567,152,navy,10); line(541,178,567,152,teal,6)
        if self.progress>=0.999:
            for i in range(16):
                a=i*math.pi/8; r=20 if i%2==0 else 12
                line(x1,y1,x1+r*math.cos(a),y1+r*math.sin(a),red,1.3)
        if self.status:
            font = QtGui.QFont("Segoe UI")
            font.setPixelSize(15)
            p.setFont(font)
            p.setPen(navy)
            p.drawText(
                QtCore.QRectF(40, 199, 640, 35),
                QtCore.Qt.AlignCenter,
                self.status,
            )
        p.end()
