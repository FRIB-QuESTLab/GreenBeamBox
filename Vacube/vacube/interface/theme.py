"""Colours and styling. Series colours are a colour-blind-checked set."""

LIGHT = dict(
    page="#f9f9f9",
    card="#ffffff",
    ink="#191919",
    soft="#666666",
    grid="#e7e7e7",
    line="#c2c2c2",
    accent="#257de0",
    hover="#eef4fc",
    good="#0aac23",
    warn="#fbb315",
    bad="#dc3c3d",
    idle="#9c9c9c",
    series=["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
)
DARK = dict(
    page="#0b0b0b",
    card="#191919",
    ink="#efefef",
    soft="#9c9c9c",
    grid="#303030",
    line="#474747",
    accent="#338ced",
    hover="#23303f",
    good="#0aac23",
    warn="#fbb315",
    bad="#dc3c3d",
    idle="#666666",
    series=["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
)


def get(name):
    return DARK if name == "dark" else LIGHT


def _arrow(c):
    """Style sheets can only use an image file for a drop-down arrow."""
    from PySide6 import QtCore, QtGui
    from vacube.configuration import application_data_folder

    path = application_data_folder() / f"arrow-{c['soft'][1:]}.png"
    if not path.exists():
        img = QtGui.QPixmap(20, 20)
        img.fill(QtCore.Qt.transparent)
        p = QtGui.QPainter(img)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setPen(QtGui.QPen(QtGui.QColor(c["soft"]), 2.5))
        p.drawPolyline([QtCore.QPoint(4, 7), QtCore.QPoint(10, 13), QtCore.QPoint(16, 7)])
        p.end()
        img.save(str(path))
    return path.as_posix()


def build_stylesheet(c):
    return f"""
* {{ font-family: "Segoe UI", "Inter", sans-serif; font-size: 13px; color: {c['ink']}; }}
QMainWindow, QDialog, QWidget#page {{ background: {c['page']}; }}
QFrame#card {{ background: {c['card']}; border: 1px solid {c['grid']}; border-radius: 8px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 18px; font-weight: 600; }}
QLabel#h2 {{ font-size: 15px; font-weight: 600; }}
QLabel#soft {{ color: {c['soft']}; }}
QLabel#group {{ color: {c['soft']}; font-weight: 600; padding: 6px 8px 0 8px; }}
QLabel#value {{ font-size: 16px; font-weight: 600; }}
QLabel#value[stale="true"] {{ color: {c['soft']}; font-weight: 400; }}
QLabel#bigvalue {{ font-size: 30px; font-weight: 600; }}
QLabel#bigvalue[stale="true"] {{ color: {c['soft']}; font-weight: 400; }}
QLabel#tilename {{ font-weight: 600; }}
QLabel#problem {{ color: {c['bad']}; }}
QFrame#tile {{ background: {c['card']}; border: 1px solid {c['grid']}; border-radius: 6px; }}
QFrame#plain {{ background: {c['card']}; border: 0; }}
QFrame#bigcard {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 10px; }}
QLabel#banner {{ background: {c['warn']}; color: #191919; padding: 3px 10px; border-radius: 6px; }}
QLabel#tip {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 6px; padding: 6px; }}
QPushButton, QToolButton, QComboBox, QDateEdit, QLineEdit, QDoubleSpinBox {{
  background: {c['card']}; border: 1px solid {c['line']}; border-radius: 6px;
  padding: 3px 9px; min-height: 18px; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: 0; width: 24px; }}
QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url("{_arrow(c)}"); width: 10px; height: 10px; }}
QPushButton:hover, QToolButton:hover {{ background: {c['hover']}; }}
QPushButton:focus, QToolButton:focus, QLineEdit:focus, QDateEdit:focus, QComboBox:focus {{
  border: 1px solid {c['accent']}; }}
QPushButton:disabled, QLineEdit:disabled {{ color: {c['idle']}; }}
QPushButton:checked {{ background: {c['accent']}; border-color: {c['accent']}; color: white; }}
QPushButton#tab {{ font-weight: 600; padding: 4px 14px; border: 0; border-radius: 0;
  background: transparent; color: {c['soft']}; border-bottom: 2px solid transparent; }}
QPushButton#tab:hover {{ color: {c['ink']}; }}
QPushButton#tab:checked {{ color: {c['ink']}; border-bottom: 2px solid {c['accent']}; }}
QSplitter::handle:hover {{ background: {c['grid']}; }}
QPushButton#small {{ padding: 0 6px; min-height: 16px; font-size: 11px; }}
QPushButton#chip:checked {{ background: {c['card']}; color: {c['ink']}; border-color: {c['line']}; }}
QPushButton#chip {{ background: {c['page']}; color: {c['idle']}; border-color: {c['grid']}; }}
QPushButton#primary {{ background: {c['accent']}; border-color: {c['accent']}; color: white; font-weight: 600; }}
QTableWidget, QTabWidget::pane, QAbstractItemView {{ background: {c['card']}; border: 1px solid {c['grid']}; gridline-color: {c['grid']}; }}
QHeaderView::section {{ background: {c['page']}; border: 0; padding: 6px; color: {c['soft']}; }}
QTableWidget QLineEdit {{ border-radius: 0; padding: 2px 6px; }}
QTabBar::tab {{ padding: 8px 16px; background: transparent; color: {c['soft']}; }}
QTabBar::tab:selected {{ color: {c['ink']}; border-bottom: 2px solid {c['accent']}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}
QCalendarWidget QWidget {{ background: {c['card']}; }}
QToolTip {{ background: {c['card']}; color: {c['ink']}; border: 1px solid {c['line']}; }}
"""
