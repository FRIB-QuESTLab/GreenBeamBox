"""Startup-only QuEST lab splash, with a laser showing initialization stages."""
from PySide6 import QtCore, QtGui, QtWidgets


class StartupSplash(QtWidgets.QSplashScreen):
    def __init__(self):
        super().__init__(QtGui.QPixmap(720, 260))
        self.progress = 0.0
        self.status = "Starting Vacube"
        self.setWindowFlag(QtCore.Qt.WindowStaysOnTopHint)
        self.advance(0.0, self.status)

    def advance(self, progress, status):
        self.progress, self.status = progress, status
        image = QtGui.QPixmap(720, 260)
        image.fill(QtGui.QColor('#ffffff'))
        p = QtGui.QPainter(image)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        navy, teal, red = map(QtGui.QColor, ('#183747', '#86b9bd', '#d54b40'))
        def line(x1, y1, x2, y2, color, width=4):
            p.setPen(QtGui.QPen(color, width))
            p.drawLine(QtCore.QPointF(x1,y1), QtCore.QPointF(x2,y2))
        # Reconstruct the original wordmark as clean geometry, not a notebook photo.
        p.setPen(QtGui.QPen(navy, 5))
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawEllipse(QtCore.QRectF(82, 47, 80, 80))
        line(122, 100, 122, 145, navy, 5)
        p.setFont(QtGui.QFont('Segoe UI Light', 56))
        p.setPen(navy)
        p.drawText(170, 127, 'u')
        for y, end in ((53, 300), (88, 285), (123, 300)):
            line(245, y, end, y, teal, 5)
        p.setPen(teal)
        p.drawText(305, 127, 'ST')
        p.setPen(navy)
        p.drawText(425, 127, 'LAB')
        p.setPen(QtCore.Qt.NoPen)
        p.setBrush(navy)
        p.drawPolygon(QtGui.QPolygonF([QtCore.QPointF(40,146),QtCore.QPointF(155,146),QtCore.QPointF(143,183),QtCore.QPointF(28,183)]))
        p.setPen(QtGui.QColor('white'))
        p.setFont(QtGui.QFont('Segoe UI', 21, QtGui.QFont.Bold, True))
        p.drawText(48, 174, 'WU')
        for x in (119,129,139):
            line(x,150,x-10,179,teal,3)
        # Horizontal beam then upward reflection. Progress is stage-based.
        x0, x1, y0, y1 = 149, 565, 165, 108
        distance = progress * (x1-x0+y0-y1)
        line(x0,y0,x1,y0,QtGui.QColor('#e8eeee'),2)
        line(x1,y0,x1,y1,QtGui.QColor('#e8eeee'),2)
        line(x0,y0,min(x1,x0+distance),y0,red,3)
        if distance > x1-x0:
            line(x1,y0,x1,max(y1,y0-(distance-(x1-x0))),red,3)
        line(554,177,579,152,navy,10)
        line(554,177,579,152,teal,6)
        if progress >= 1:
            for dx,dy in ((15,0),(0,15),(10,10),(10,-10)):
                line(x1-dx,y1-dy,x1+dx,y1+dy,red,1)
        p.setPen(navy)
        p.setFont(QtGui.QFont('Segoe UI', 11))
        p.drawText(QtCore.QRect(0,205,720,30), QtCore.Qt.AlignCenter, status)
        p.end()
        self.setPixmap(image)
        self.repaint()
        QtWidgets.QApplication.processEvents(QtCore.QEventLoop.ExcludeUserInputEvents)
