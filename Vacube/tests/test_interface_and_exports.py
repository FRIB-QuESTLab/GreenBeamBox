import datetime
import os
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"

if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
import numpy as np
import pytest
from PySide6 import QtCore, QtGui, QtTest, QtWidgets

from vacube import configuration
from vacube.data import log_files
from vacube.exports import plot_export
from vacube.interface import plot_interaction, settings_dialog, main_window


@pytest.fixture(scope="session")
def app():
    a = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    a.setStyle("Fusion")
    return a


def spin(app, until, timeout=8):
    end = time.time() + timeout
    while not until() and time.time() < end:
        app.processEvents()
        time.sleep(0.005)
    assert until()


def pause(app, s):
    end = time.time() + s
    spin(app, lambda: time.time() > end)


@pytest.fixture
def win(app, tmp_path, monkeypatch):
    monkeypatch.setenv("VACUBE_HOME", str(tmp_path / "home"))
    settings_data = configuration.default_settings()
    settings_data["log_root"] = str(tmp_path / "logs")
    settings_data["view"] = "split"
    settings_data["view_only"] = False
    for s in settings_data["instruments"].values():
        s["interval"] = 1
    old = datetime.datetime.now() - datetime.timedelta(days=40)
    for instrument_id in configuration.SOURCES:
        os.makedirs(configuration.folder(settings_data, instrument_id))
        n = configuration.SOURCES[instrument_id].n
        with open(
            os.path.join(
                configuration.folder(settings_data, instrument_id), log_files.daily_filename(old)
            ),
            "w",
        ) as f:
            f.write("".join(f"{h}:0:0," + ",".join(["1.5"] * n) + "\n" for h in range(24)))
    w = main_window.MainWindow(settings_data, demo=True, save=lambda c: None)
    w.old = old.date()
    w.show()
    spin(app, lambda: w.snapshot is not None)
    yield w
    w.close()


def click(b):
    QtTest.QTest.mouseClick(b, QtCore.Qt.LeftButton)


def double_click(tile):
    vp = tile.plot.viewport()
    QtTest.QTest.mouseDClick(vp, QtCore.Qt.LeftButton, pos=vp.rect().center())


def wheel(tile, steps):
    vp = tile.plot.viewport()
    p = QtCore.QPointF(vp.rect().center())
    QtWidgets.QApplication.sendEvent(
        vp,
        QtGui.QWheelEvent(
            p,
            vp.mapToGlobal(p),
            QtCore.QPoint(),
            QtCore.QPoint(0, 120 * steps),
            QtCore.Qt.NoButton,
            QtCore.Qt.NoModifier,
            QtCore.Qt.NoScrollPhase,
            False,
        ),
    )


def pixels(pm):
    i = pm.toImage().convertToFormat(QtGui.QImage.Format_RGB32)
    return (
        np.frombuffer(i.constBits(), np.uint8)
        .reshape(i.height(), i.width(), 4)[..., :3]
        .astype(int)
    )


def test_one_plot_per_channel_plus_all(app, win):
    temp, press = win.panels
    assert [len(p.shown) for p in win.panels] == [10, 8]
    assert len(temp.all.curves) == 10
    assert [t.title for t in press.shown] == configuration.XGS_NAMES


def test_tabs_and_split_screen(app, win):
    temp, press = win.panels
    tab = {b.text(): b for b in win.tabs.buttons()}
    assert temp.isVisible() and press.isVisible()
    click(tab["Temperature"])
    assert temp.isVisible() and not press.isVisible() and temp.columns == 4
    win.go_live(3600)
    click(tab["Pressure"])
    assert press.isVisible() and not temp.isVisible()
    assert abs(press.shown[0].x[1] - press.shown[0].x[0] - 3600) < 1
    click(tab["Split screen"])
    assert temp.isVisible() and press.isVisible() and temp.columns == 3
    assert win.settings_data["view"] == "split"


def test_grid_lines_sit_on_the_numbered_ticks(app, win):
    t = win.panels[0].shown[0]
    pause(app, 0.2)
    img = t.plot.grab().toImage()
    y = (
        t.plot.getPlotItem()
        .getAxis("left")
        .tickValues(*t.view_box.viewRange()[1], t.view_box.height())[0][1][1]
    )
    x = t.x[0] + (t.x[1] - t.x[0]) * 0.93
    at = t.plot.mapFromScene(t.view_box.mapViewToScene(QtCore.QPointF(x, y)))
    near = {img.pixelColor(at.x(), at.y() + d).name() for d in (-1, 0, 1)}
    assert t.colors["grid"] in near and t.colors["card"] in near


def test_crosshair_leaves_nothing_behind(app, win):
    """Compares what is on screen with a clean repaint."""
    win.resize(1500, 900)
    pause(app, 0.3)
    t = win.panels[1].all
    for x in range(80, t.plot.width() - 20, 17):
        t._mouse(QtCore.QPointF(x, 60))
        pause(app, 0.01)
    t._leave()
    pause(app, 0.1)
    at = t.mapTo(win, QtCore.QPoint(0, 0))
    box = (slice(at.y(), at.y() + t.height()), slice(at.x(), at.x() + t.width()))
    screen = pixels(win.screen().grabWindow(win.winId()))[box]
    assert (abs(screen - pixels(win.grab())[box]).sum(2) > 60).sum() == 0
    assert len(t.plot.findChildren(plot_interaction.Crosshair)) == 1


def test_zooming_one_plot_leaves_the_rest_alone(app, win):
    a, b = win.panels[0].shown[:2]
    before = b.view_box.viewRange()[0]
    wheel(a, 5)
    spin(app, lambda: a.state.x is not None and a.reset.isVisible())
    assert a.x[1] - a.x[0] < 80000
    assert np.allclose(b.view_box.viewRange()[0], before, atol=200) and b.state.x is None
    assert win.follow
    click(a.reset)
    assert a.state.x is None and a.x == win.x


def test_double_click_enlarges_and_escape_returns(app, win):
    t = win.panels[0].shown[3]
    double_click(t)
    assert win.big and win.big.tile.title == "Temp 4"
    pause(app, 0.3)
    assert win.big.card.width() > win.width() * 0.7
    wheel(win.big.tile, 5)
    spin(app, lambda: t.state.x is not None)
    QtTest.QTest.keyClick(win.big, QtCore.Qt.Key_Escape)
    assert win.big is None and t.reset.isVisible()
    assert win.centralWidget().updatesEnabled()


def test_enlarged_closes_on_outside_click_and_hides_lines(app, win):
    t = win.panels[0].all
    double_click(t)
    pause(app, 0.3)
    chip = next(b for b in win.big.findChildren(QtWidgets.QPushButton) if b.text() == "Temp 2")
    click(chip)
    assert not t.curves[1][1].isVisible() and t.curves[0][1].isVisible()
    QtTest.QTest.mouseClick(win.big, QtCore.Qt.LeftButton, pos=QtCore.QPoint(5, 5))
    assert win.big is None


def test_top_range_applies_to_every_plot(app, win):
    t = win.panels[0].shown[0]
    t.state.x = (win.x[0], win.x[0] + 100)
    win.go_live(3600)
    assert all(abs((q.x[1] - q.x[0]) - 3600) < 1 for p in win.panels for q in p.shown + [p.all])
    assert t.state.x is None


def test_record_shows_live_values_and_gauge_words_then_stops(app, win):
    win.record_all()
    temp = win.panels[0]
    spin(
        app,
        lambda: temp.shown[0].value.text().startswith(("28.", "29."))
        and temp.shown[8].value.text().startswith("6."),
        12,
    )
    assert temp.shown[8].title == "Temp 9" and temp.shown[9].title == "Temp 10"
    assert win.panels[1].shown[3].value.text() == "No cable"
    assert "Recording every" in win.cards["xgs"].full
    assert win.recorders["xgs"].notes[3] == "NOCBL"
    for c in win.cards.values():
        click(c.button)
    spin(app, lambda: not win.active())
    pause(app, 2.5)  # a late poll must not look like another program
    win.refresh_status()
    assert all(c.full.startswith("Not recording") for c in win.cards.values())


def test_rows_from_another_program_are_recognised(app, win):
    path = os.path.join(
        configuration.folder(win.settings_data, "xgs"),
        log_files.daily_filename(datetime.datetime.now()),
    )
    win.reader._listing.clear()
    for _ in range(2):
        with open(path, "a") as f:
            f.write(f"{datetime.datetime.now():%H:%M:%S}" + ",1e-5" * 8 + "\n")
        pause(app, 2.5)
        win.reader._listing.clear()
    spin(app, lambda: "another program" in win.cards["xgs"].full)


def test_old_day_shows_mks_and_back_to_live(app, win):
    press = win.panels[1]
    win.step_day(-1)
    assert win._shown_day().toPython() == win.old
    spin(app, lambda: len(press.shown) == 10)
    assert not win.follow and win.back.isVisible()
    assert press.grid.rowStretch(3) == 1
    click(win.back)
    assert win.follow and not win.back.isVisible()
    spin(app, lambda: len(press.shown) == 8)


def test_limits(app, win):
    box, t = win.panels[1].box, win.panels[1].shown[0]
    box.boxes[0].setText("abc")
    box.read()
    assert "not a number" in box.problem.text()
    box.boxes[0].setText("1e-8")
    box.boxes[1].setText("1e-3")
    box.read()
    assert np.allclose(t.view_box.viewRange()[1], [-8, -3]) and box.problem.text() == ""
    t.limits["ymax"] = 1e-5
    t.draw()
    assert np.allclose(t.view_box.viewRange()[1], [-8, -5])
    box.auto()
    assert win.settings_data["limits"]["pressure"] == {"ymin": None, "ymax": None}


def test_clicking_controls_never_adds_timers(app, win):
    before = len(win.findChildren(QtCore.QTimer))
    for _ in range(10):
        win.panels[0].box.auto()
        win.show_day(win.old)
        win.go_live(3600)
        win.enlarge(win.panels[0].all)
        win.big.finish()
    QtWidgets.QApplication.sendPostedEvents(None, QtCore.QEvent.DeferredDelete)
    assert len(win.findChildren(QtCore.QTimer)) == before


def test_settings_dialog_groups_and_validation(app, win):
    win.settings_data["instruments"]["xgs"]["port"] = "COM8"
    d = settings_dialog.SettingsDialog(win.settings_data, win, False)
    d.table.item(3, 3).setText("Cube 1")
    d.table.item(0, 4).setText("9")
    d.table.item(0, 5).setText("3")
    d._save()
    assert "Check the Y limits" in d.problem.text()
    d.table.item(0, 4).setText("")
    d._save()
    assert win.settings_data["instruments"]["xgs"]["port"] == "COM8"
    win.build()
    assert win.panels[0].shown[0].title == "Temp 4"


def test_331_without_a_port_asks_for_one(app, win, monkeypatch):
    said = []
    monkeypatch.setattr(
        main_window.QtWidgets.QMessageBox, "information", lambda *a: said.append(a[-1])
    )
    win.demo = False
    click(win.cards["ls331"].button)
    assert "Lake Shore 331" in said[0] and not win.active()


def test_missing_folder_is_reported(app, win, tmp_path):
    win.settings_data["log_root"] = str(tmp_path / "nowhere")
    win.snapshot = None
    win.start_reader()
    spin(app, lambda: win.snapshot is not None)
    assert "not found" in win.cards["xgs"].full


def test_export_matches_the_screen(app, win, tmp_path):
    win.show_day(win.old)
    t = win.panels[0].all
    spin(app, lambda: len(t.lines()) == 10)
    t.state.hidden.add("lakeshore:1")
    t.draw()
    for name, what, magic in (
        ("a.pdf", "single", b"%PDF"),
        ("a.png", "double", b"\x89PNG"),
        ("a.svg", "double", b"<?xml"),
    ):
        t.save(str(tmp_path / name), what)
        assert (tmp_path / name).read_bytes().startswith(magic)
    svg = (tmp_path / "a.svg").read_text()
    assert "Temp 10" in svg and "Temp 2<" not in svg and "Temperature (K)" in svg
    t.save(str(tmp_path / "a.csv"), "csv")
    rows = (tmp_path / "a.csv").read_text("utf-8-sig").splitlines()
    assert len(rows) == 25 and rows[0].count(",") == 9 and rows[1].endswith("1.5")


def test_axis_ticks():
    from vacube.interface.plot_axes import TimeAxis, ValueAxis

    a = ValueAxis("left", "#000")
    spacing, values = a.tickValues(0, 300, 200)[0]
    assert spacing == 100
    assert list(values) == [0, 100, 200, 300]
    assert a.tickStrings(values, 1, spacing) == ["0", "100", "200", "300"]

    spacing, values = a.tickValues(0, 300, 400)[0]
    assert spacing == 50
    assert list(values) == [0, 50, 100, 150, 200, 250, 300]
    assert len(a.tickValues(145, 195, 120)[0][1]) >= 4
    assert a.tickStrings([4.15, 4.2], 1, 0.05) == ["4.15", "4.20"]
    assert all(len(a.tickValues(v, v * 1.1, 80)[0][1]) >= 4 for v in (1.9, 4.2, 29.1, 35.9, 290))
    a.setLogMode(y=True)
    major, minor = a.tickValues(-7.2, -3.1, 200)
    assert a.tickStrings(major[1], 1, 1) == ["1e-7", "1e-6", "1e-5", "1e-4"]
    assert len(minor[1]) > 25
    for lo, hi in [(-7.2, -6.1), (-7.2, -7.1)]:
        spacing, values = a.tickValues(lo, hi, 120)[0]
        assert len(values) >= 4
        assert len(set(a.tickStrings(values, 1, spacing))) == len(values)
    assert a.tickStrings([np.log10(5e-5)], 1, 1) == ["5e-5"]
    t = TimeAxis("bottom", "#000")
    assert t.tickStrings(t.tickValues(0, 86400, 400)[0][1], 1, 21600)[:2] == ["Jan 1", "06:00"]


def test_crosshair_is_quick_on_a_busy_plot(app, win):
    t = win.panels[0].all
    n, now = 20000, log_files.current_time_seconds()
    ts = now - np.arange(n)[::-1] * 4.0
    win.snapshot.data["lakeshore"] = (ts, 20 + np.random.default_rng(0).normal(size=(n, 8)))
    win.redraw()
    win.enlarge(t)
    pause(app, 0.4)
    big, took = win.big.tile, []
    bounds = big.view_box.sceneBoundingRect()
    assert bounds.width() > 0 and bounds.height() > 0
    for k in range(40):
        # Test points are in the actual plot area on any screen or DPI.
        position = QtCore.QPointF(
            bounds.left() + bounds.width() * (0.1 + 0.8 * k / 39),
            bounds.center().y(),
        )
        s = time.perf_counter()
        big._mouse(position)
        app.processEvents()
        took.append(time.perf_counter() - s)
    assert big.line.isVisible() and sorted(took)[20] < 0.03
    win.big.finish()


def test_demo_can_never_write_to_another_folder(app, win, tmp_path, monkeypatch):
    real = tmp_path / "real logs"
    real.mkdir()

    def choose(self):
        assert not self.root.isEnabled()
        self.root.setText(str(real))
        self._save()
        return self.result()

    monkeypatch.setattr(main_window.SettingsDialog, "exec", choose)
    win.settings()
    assert win.settings_data["log_root"] == win.demo_root
    win.settings_data["log_root"] = str(real)  # even if the setting got through
    win.record_all()
    pause(app, 1.5)
    assert not list(real.rglob("*"))


def test_csv_keeps_readings_that_share_a_second(tmp_path):
    t = np.array([10.0, 20.0, 20.0, 30.0])
    plot_export.save_csv(
        tmp_path / "a.csv",
        [
            ("a", "", False, t, np.array([1.0, 2.0, 3.0, 4.0])),
            ("b", "", False, t[:2], np.array([5.0, 6.0])),
        ],
        "K",
        (0, 99),
    )
    rows = (tmp_path / "a.csv").read_text("utf-8-sig").splitlines()[1:]
    assert [r.split(",", 1)[1] for r in rows] == ["1.0,5.0", "2.0,6.0", "3.0,", "4.0,"]


def test_monitor_status_and_controls(app, win):
    from types import SimpleNamespace

    tile = win.panels[0].shown[0]
    now = log_files.current_time_seconds()
    tile.snapshot = SimpleNamespace(latest={"lakeshore": (now, [4.2] * 8, 30)})
    tile.update_value({})
    assert tile.reading_status.text() == "RECENT"
    assert tile.value.text() == "4.200"
    tile.snapshot.latest["lakeshore"] = (now - 400, [4.2] * 8, 30)
    tile.update_value({})
    assert tile.reading_status.text() == "STALE"
    tile.snapshot.latest["lakeshore"] = (now, [float("nan")] * 8, 30)
    tile.update_value({})
    assert tile.reading_status.text() == "NO DATA"
    assert tile.unit_label.isHidden()
    panel = win.panels[0]
    assert panel.box.isHidden()
    click(panel.scale_button)
    assert panel.box.isVisible()
    click(panel.scale_button)
    assert panel.box.isHidden()
    assert "SIMULATED" in win.mode_text.text()


def test_fresh_install_defaults_to_passive_monitoring():
    settings = configuration.default_settings()
    assert settings["view_only"]
    assert not settings["start_on_open"]
    assert all(not item["port"] for item in settings["instruments"].values())
    assert settings["view"] == "split"


@pytest.mark.parametrize("big", [False, True])
def test_pressure_numbers_are_drawn(app, win, monkeypatch, big):
    """pyqtgraph silently leaves out labels that are too wide for the axis."""
    import pyqtgraph as pg

    drawn, original = {}, pg.AxisItem.drawPicture

    def spy(axis, painter, frame, ticks, text):
        drawn[id(axis)] = [t[-1] for t in text]
        return original(axis, painter, frame, ticks, text)

    monkeypatch.setattr(pg.AxisItem, "drawPicture", spy)
    tile = win.panels[1].shown[1]
    if big:
        win.enlarge(tile)
        pause(app, 0.3)
        tile = win.big.tile
    axis = tile.plot.getPlotItem().getAxis("left")
    for lo in np.linspace(-8, 2, 23):
        for span in (0.05, 0.1, 0.3, 0.7, 1.2, 2.5, 4, 8):
            tile.view_box.setYRange(lo, lo + span, padding=0)
            tile.plot.grab()
            labels = drawn[id(axis)]
            assert len(labels) >= 2, (lo, span, labels)
            assert len(set(labels)) == len(labels)


def test_labels_never_overlap():
    from vacube.interface.plot_axes import LABEL_GAP, ValueAxis

    for log_mode, starts, spans in (
        (False, (0, 1.85, 4.2, 29.1, 290), (0.05, 0.2, 3, 60, 300)),
        (True, np.linspace(-8, 2, 23), (0.05, 0.3, 0.7, 1.2, 2.5, 4, 8)),
    ):
        axis = ValueAxis("left", "#000")
        axis.setLogMode(y=log_mode)
        for lo in starts:
            for span in spans:
                for size in (55, 80, 120, 200):
                    marks = axis.tickValues(lo, lo + span, size)[0][1]
                    assert len(marks) >= 2
                    assert min(np.diff(marks)) / span * size >= LABEL_GAP - 2, (lo, span, size)


def test_automatic_recording_waits_for_the_window(app, tmp_path, monkeypatch):
    """Start-up order: splash closed, window open, and only then recording."""
    from types import SimpleNamespace

    from vacube import application
    from vacube.interface import startup

    monkeypatch.setenv("VACUBE_HOME", str(tmp_path))
    settings_data = configuration.default_settings()
    settings_data.update(view_only=False, start_on_open=True)
    configuration.save(settings_data)
    order = []

    class Splash(startup.StartupSplash):
        def __init__(self):
            super().__init__()
            order.append(self)

    def record(win):
        order.append((order[0].isVisible(), win.isVisible()))

    monkeypatch.setattr(startup, "StartupSplash", Splash)
    monkeypatch.setattr(main_window.MainWindow, "record_all", record)
    monkeypatch.setattr(application, "QtWidgets", SimpleNamespace(QApplication=lambda argv: app))
    monkeypatch.setattr(application.sys, "excepthook", application.sys.excepthook)
    monkeypatch.setattr(app, "exec", lambda: 0, raising=False)
    application.main(["vacube"])
    assert order[1:] == [(False, True)]
    for w in app.topLevelWidgets():
        if isinstance(w, main_window.MainWindow) and w.isVisible():
            w.close()
