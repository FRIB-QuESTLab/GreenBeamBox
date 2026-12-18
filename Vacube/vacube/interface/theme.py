"""Colours and styling. Series colours are a colour-blind-checked set."""

# Preserve the colors used for publication exports in the previous release.
PRINT_SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]

LIGHT = dict(
    page="#e8edf1", card="#fdfefe", ink="#192b39", soft="#536778",
    grid="#e0e8ee", line="#c5d0d9", accent="#176780", hover="#e0edf2",
    good="#237c65", warn="#9b650c", bad="#b43245", idle="#8293a0",
    header="#f5f5f5", header_line="#d4d4d4", header_hover="#eaeaea", header_card="#ffffff", temp="#176780", pressure="#98621c",
    series=["#156e9c", "#bd682d", "#008970", "#a37b08", "#b54f84", "#258047", "#7662bb", "#ca4950"],
)
DARK = dict(
    page="#111a23", card="#1a2632", ink="#eef4f8", soft="#9bafbe",
    grid="#293a48", line="#344958", accent="#65c7dc", hover="#263a49",
    good="#72d5a9", warn="#f5c26c", bad="#ff8991", idle="#718596",
    header="#202020", header_line="#444444", header_hover="#353535", header_card="#292929", temp="#65c7dc", pressure="#f0b76a",
    series=["#67c9e4", "#ecad69", "#78d3ad", "#e4c86d", "#df96c2", "#9bdc75", "#b8a4ee", "#f28d91"],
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


def font_family(mono=False):
    """Prefer Inter for the interface; keep a fixed-width clock font."""
    from PySide6 import QtGui

    candidates = ("IBM Plex Mono", "Consolas", "DejaVu Sans Mono") if mono else (
        "Inter", "Inter Variable", "Segoe UI", "DejaVu Sans"
    )
    available = set(QtGui.QFontDatabase.families())
    return next((name for name in candidates if name in available),
                QtGui.QFontDatabase.systemFont(QtGui.QFontDatabase.FixedFont if mono else QtGui.QFontDatabase.GeneralFont).family())


def build_stylesheet(c):
    sans, mono = font_family(), font_family(mono=True)
    return f"""
* {{ font-family: "{sans}"; font-size: 12px; color: {c['ink']}; }}
QMainWindow, QWidget#page {{ background: {c['header']}; }}
QDialog, QWidget#dashboard-body {{ background: {c['page']}; }}
QWidget#top-header {{ background: {c['header']}; }}
QFrame#card {{ background: {c['header']}; border: 1px solid {c['header_line']}; border-radius: 4px; }}
QLabel {{ background: transparent; }}
QLabel#title {{ font-size: 19px; font-weight: 700; letter-spacing: 1px; }}
QLabel#mode {{ font-size: 12px; font-weight: 600; color: {c['accent']}; }}
QLabel#clock {{ font-size: 13px; font-family: "{mono}"; color: {c['soft']}; }}
QFrame#toolbar {{ background: {c['header']}; border: 0; border-top: 1px solid {c['header_line']}; border-bottom: 1px solid {c['header_line']}; border-radius: 0; }}
QLabel#temp-heading {{ font-size: 16px; font-weight: 700; color: {c['temp']}; }}
QLabel#pressure-heading {{ font-size: 16px; font-weight: 700; color: {c['pressure']}; }}
QLabel#sensor-source {{ font-size: 10px; color: {c['soft']}; }}
QLabel#reading-status {{ font-size: 10px; font-weight: 600; color: {c['soft']}; }}
QLabel#reading-status[state="recent"] {{ color: {c['good']}; }}
QLabel#reading-status[state="stale"] {{ color: {c['warn']}; }}
QLabel#reading-status[state="unavailable"] {{ color: {c['idle']}; }}
QLabel#unit {{ font-size: 11px; color: {c['soft']}; }}
QLabel#instrument-name {{ font-size: 11px; font-weight: 650; }}
QLabel#instrument-status {{ font-size: 10px; color: {c['soft']}; }}
QLabel#h2 {{ font-size: 15px; font-weight: 600; }}
QLabel#soft {{ color: {c['soft']}; }}
QLabel#group {{ color: {c['soft']}; font-weight: 600; padding: 6px 8px 0 8px; }}
QLabel#value {{ font-size: 26px; font-weight: 500; font-family: "{sans}"; }}
QLabel#value[kind="pressure"] {{ font-size: 23px; }}
QLabel#value[stale="true"] {{ color: {c['soft']}; }}
QLabel#value[unavailable="true"] {{ font-size: 18px; color: {c['soft']}; }}
QLabel#bigvalue {{ font-size: 30px; font-weight: 500; font-family: "{sans}"; }}
QLabel#bigvalue[stale="true"] {{ color: {c['soft']}; font-weight: 400; }}
QLabel#tilename {{ font-weight: 600; }}
QLabel#problem {{ color: {c['bad']}; }}
QFrame#tile {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 4px; }}
QFrame#plain {{ background: {c['card']}; border: 0; }}
QFrame#bigcard {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 10px; }}
QLabel#banner {{ background: {c['warn']}; color: #191919; padding: 3px 10px; border-radius: 4px; }}
QLabel#tip {{ background: {c['card']}; border: 1px solid {c['line']}; border-radius: 4px; padding: 6px; }}
QPushButton, QToolButton, QComboBox, QDateEdit, QLineEdit, QDoubleSpinBox {{
  background: {c['card']}; border: 1px solid {c['line']}; border-radius: 4px;
  padding: 2px 6px; min-height: 16px; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: 0; width: 24px; }}
QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url("{_arrow(c)}"); width: 10px; height: 10px; }}
QPushButton:hover, QToolButton:hover {{ background: {c['hover']}; }}
QPushButton:focus, QToolButton:focus, QLineEdit:focus, QDateEdit:focus, QComboBox:focus {{
  border: 1px solid {c['accent']}; }}
QPushButton:disabled, QLineEdit:disabled {{ color: {c['idle']}; }}
QPushButton:checked {{ background: {c['accent']}; border-color: {c['accent']}; color: {c['page'] if c is DARK else "#ffffff"}; }}
QPushButton#tab {{ font-weight: 600; padding: 2px 8px; border: 0; border-radius: 0;
  background: transparent; color: {c['soft']}; border-bottom: 2px solid transparent; }}
QPushButton#tab:hover {{ color: {c['ink']}; }}
QPushButton#tab:checked {{ color: {c['ink']}; border-bottom: 2px solid {c['accent']}; }}
QLabel#span-value {{ color: {c['soft']}; }}
QLabel#span-value[active="true"] {{ color: {c['accent']}; font-weight: 700; }}
QSlider::groove:horizontal {{ height: 4px; background: {c['line']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {c['accent']}; width: 12px; margin: -4px 0; border-radius: 6px; }}
QWidget#top-header QPushButton, QFrame#toolbar QToolButton, QFrame#toolbar QDateEdit {{ background: {c['header_card']}; border-color: {c['header_line']}; }}
QWidget#top-header QPushButton:hover, QFrame#toolbar QToolButton:hover {{ background: {c['header_hover']}; }}
QFrame#toolbar QSlider::groove:horizontal {{ background: {c['header_line']}; }}
QSplitter::handle:hover {{ background: {c['grid']}; }}
QPushButton#small {{ padding: 0 6px; min-height: 16px; font-size: 11px; }}
QPushButton#chip:checked {{ background: {c['card']}; color: {c['ink']}; border-color: {c['line']}; }}
QPushButton#chip {{ background: {c['page']}; color: {c['idle']}; border-color: {c['grid']}; }}
QPushButton#primary {{ background: {c['accent']}; border-color: {c['accent']}; color: {c['page'] if c is DARK else "#ffffff"}; font-weight: 600; }}
QTableWidget, QTabWidget::pane, QAbstractItemView {{ background: {c['card']}; border: 1px solid {c['grid']}; gridline-color: {c['grid']}; }}
QHeaderView::section {{ background: {c['page']}; border: 0; padding: 6px; color: {c['soft']}; }}
QTableWidget QLineEdit {{ border-radius: 0; padding: 2px 6px; }}
QTabBar::tab {{ padding: 8px 16px; background: transparent; color: {c['soft']}; }}
QTabBar::tab:selected {{ color: {c['ink']}; border-bottom: 2px solid {c['accent']}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: 0; }}
QCalendarWidget QWidget {{ background: {c['card']}; }}
QToolTip {{ background: {c['card']}; color: {c['ink']}; border: 1px solid {c['line']}; }}
"""
