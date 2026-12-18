"""Transparent, resolution-independent startup logo and laser animation."""
import math
from PySide6 import QtCore, QtGui, QtWidgets


class StartupSplash(QtWidgets.QWidget):
    def __init__(self):
        super().__init__(None, QtCore.Qt.SplashScreen | QtCore.Qt.FramelessWindowHint | QtCore.Qt.WindowStaysOnTopHint)
        self.setAttribute(QtCore.Qt.WA_TranslucentBackground)
        self.resize(840, 300)
        self.move(QtGui.QGuiApplication.primaryScreen().availableGeometry().center() - self.rect().center())
        # Capture before showing the splash, so the desktop is not recursively captured.
        screen = QtGui.QGuiApplication.primaryScreen()
        origin = self.pos() - screen.geometry().topLeft()
        shot = screen.grabWindow(0, origin.x(), origin.y(), self.width(), self.height())
        self.backdrop = QtGui.QPixmap()
        if not shot.isNull():
            from PIL import Image, ImageFilter
            img = shot.toImage().convertToFormat(QtGui.QImage.Format_RGBA8888)
            pixels = Image.frombytes("RGBA", (img.width(), img.height()), bytes(img.bits()), "raw", "RGBA", img.bytesPerLine())
            pixels = pixels.filter(ImageFilter.GaussianBlur(7 * shot.devicePixelRatio()))
            pixels = Image.blend(pixels, Image.new("RGBA", pixels.size, (245, 249, 250, 255)), 0.25)
            raw = pixels.tobytes()
            blurred = QtGui.QImage(raw, pixels.width, pixels.height, pixels.width * 4, QtGui.QImage.Format_RGBA8888).copy()
            self.backdrop = QtGui.QPixmap.fromImage(blurred).scaled(self.size(), QtCore.Qt.IgnoreAspectRatio, QtCore.Qt.SmoothTransformation)
            self.backdrop.setDevicePixelRatio(1)
            # Feather all four edges, leaving no visible rectangular frame.
            painter = QtGui.QPainter(self.backdrop)
            painter.setCompositionMode(QtGui.QPainter.CompositionMode_DestinationIn)
            for horizontal in (True, False):
                length = self.width() if horizontal else self.height()
                gradient = QtGui.QLinearGradient(0, 0, length if horizontal else 0, 0 if horizontal else length)
                for stop, alpha in ((0, 0), (0.06, 255), (0.94, 255), (1, 0)):
                    gradient.setColorAt(stop, QtGui.QColor(255, 255, 255, alpha))
                painter.fillRect(self.rect(), gradient)
            painter.end()
        self.progress = 0.0
        self.status = 'Starting Vacube'
        self.animation = QtCore.QVariantAnimation(self)
        self.animation.setEasingCurve(QtCore.QEasingCurve.InOutSine)
        self.animation.valueChanged.connect(self._frame)
        self.timer = QtCore.QTimer(self, interval=33, timerType=QtCore.Qt.PreciseTimer)
        self.timer.timeout.connect(self.update)
        self.timer.start()

    def _frame(self, value):
        self.progress = float(value)

    def advance(self, progress, status):
        self.status = status
        self.animation.stop()
        self.animation.setStartValue(self.progress)
        self.animation.setEndValue(float(progress))
        self.animation.setDuration(260)
        # A local event loop allows the beam to animate between real stages.
        loop = QtCore.QEventLoop()
        self.animation.finished.connect(loop.quit)
        self.animation.start()
        loop.exec(QtCore.QEventLoop.ExcludeUserInputEvents)
        self.animation.finished.disconnect(loop.quit)
        self.update()

    def finish(self, window):
        self.timer.stop()
        self.close()

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHints(QtGui.QPainter.Antialiasing | QtGui.QPainter.TextAntialiasing)
        if not self.backdrop.isNull():
            p.drawPixmap(self.rect(), self.backdrop)
        p.scale(self.width()/720, self.height()/260)
        navy, teal, red = map(QtGui.QColor, ('#183747', '#86b9bd', '#d54b40'))
        def line(x1,y1,x2,y2,color,width=4):
            pen = QtGui.QPen(color, width)
            pen.setCapStyle(QtCore.Qt.FlatCap)
            p.setPen(pen)
            p.drawLine(QtCore.QPointF(x1,y1), QtCore.QPointF(x2,y2))
        def path(points, color, width=4):
            for a,b in zip(points, points[1:]):
                line(*a,*b,color,width)
        p.setPen(QtGui.QPen(navy,5))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawEllipse(QtCore.QRectF(83,45,82,82))
        line(124,100,124,145,navy,5)
        # Geometric lettering follows the original logo, without a raster image.
        u = QtGui.QPainterPath(QtCore.QPointF(181,69))
        u.lineTo(181,105); u.cubicTo(181,139,229,139,229,105); u.lineTo(229,69)
        p.setPen(QtGui.QPen(navy,5)); p.drawPath(u)
        for y,end in ((48,308),(88,292),(130,330)):
            line(254,y,end,y,teal,5)
        s = QtGui.QPainterPath(QtCore.QPointF(367,54))
        s.cubicTo(344,39,315,47,320,66); s.cubicTo(325,83,369,87,369,108); s.cubicTo(369,126,350,130,330,130)
        p.setPen(QtGui.QPen(teal,5)); p.drawPath(s)
        line(382,48,448,48,teal,5); line(415,48,415,130,teal,5)
        path([(467,48),(467,130),(511,130)],navy,5)
        path([(516,130),(554,48),(592,130)],navy,5)
        b = QtGui.QPainterPath(QtCore.QPointF(602,48)); b.lineTo(638,48)
        b.cubicTo(678,48,678,88,638,88); b.lineTo(613,88); b.lineTo(638,88)
        b.cubicTo(682,88,682,130,638,130); b.lineTo(592,130)
        p.setPen(QtGui.QPen(navy,5)); p.drawPath(b)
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
        p.end()
