"""Main window."""

import copy
import datetime

from PySide6 import QtCore, QtGui, QtWidgets

from vacube import configuration
from vacube.data import log_files
from vacube.interface import theme
from vacube.instruments import DRIVERS, SimulatedInstrument
from vacube.interface.enlarged_plot import EnlargedPlot
from vacube.interface.plot_panel import PlotPanel
from vacube.data.log_reader import LogReader
from vacube.data.recording import MeasurementRecorder
from vacube.interface.settings_dialog import SettingsDialog
from vacube.interface.shared_widgets import Channel, label
from vacube.interface.instrument_status import InstrumentStatus

VIEWS = [("Temperature", "temp"), ("Pressure", "pressure"), ("Split screen", "split")]


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, settings_data, demo=False, save=configuration.save):
        super().__init__()
        self.settings_data, self.demo, self._save_cfg = settings_data, demo, save
        # Simulated readings only ever go here, whatever the settings say.
        self.demo_root = settings_data["log_root"] if demo else None
        self.snapshot, self.reader, self.recorders = None, None, {}
        self.states, self.big = {}, None
        self.elsewhere, self.stopped_at = {}, {}
        self.span, self.follow = 86400, True
        now = log_files.current_time_seconds()
        self.x = (now - self.span, now)
        self.setWindowTitle("Vacube" + (" (demo)" if demo else ""))
        self.resize(1600, 940)
        self.build()
        self.start_reader()
        self.clock = QtCore.QTimer(self, interval=1000, timeout=self.tick)
        self.clock.start()

    def start_if_requested(self):
        """Automatic recording. Called once the window is open and the splash is
        gone, so a warning can never be hidden behind it."""
        if self.settings_data["start_on_open"] and not self.settings_data["view_only"]:
            self.record_all()

    def record_all(self):
        for instrument_id in DRIVERS:
            if self.demo or self.settings_data["instruments"][instrument_id]["port"]:
                self.toggle(instrument_id)

    # ---- layout ----
    def build(self):
        if self.big:
            self.big.finish()
        c = self.colors = theme.get(self.settings_data["theme"])
        QtWidgets.QApplication.instance().setStyleSheet(theme.build_stylesheet(c))
        page = QtWidgets.QWidget(self)
        page.setObjectName("page")
        v = QtWidgets.QVBoxLayout(page)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        # The header identifies the mode at a glance; no simulated value
        # can be mistaken for a physical instrument reading.
        top_header = QtWidgets.QWidget(page)
        top_header.setObjectName("top-header")
        header = QtWidgets.QHBoxLayout(top_header)
        header.setContentsMargins(10, 0, 10, 0)
        header.addWidget(label("VACUBE", "title"))
        header.addSpacing(12)
        self.mode_text = label("", "banner" if self.demo else "mode")
        header.addWidget(self.mode_text)
        self.range_text = label("", "soft")
        self.destination = label("", "soft")
        self.destination.setWordWrap(False)
        self.destination.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
        header.addWidget(self.range_text)
        header.addSpacing(16)
        self.clock_text = label("", "clock")
        header.addWidget(self.clock_text)
        for text, fn in (("Log folder", self.open_folder), ("Settings", self.settings)):
            button = QtWidgets.QPushButton(text)
            button.clicked.connect(fn)
            header.addWidget(button)
        line = QtWidgets.QHBoxLayout()
        line.setSpacing(4)
        self.cards = {}
        for instrument_id in DRIVERS:
            card = InstrumentStatus(configuration.SOURCES[instrument_id], c, self.settings_data)
            card.clicked.connect(self.toggle)
            self.cards[instrument_id] = card
            line.addWidget(card, 1)
        header.insertLayout(3, line, 1)
        header_area = QtWidgets.QWidget(page)
        header_layout = QtWidgets.QVBoxLayout(header_area)
        header_layout.setContentsMargins(0, 4, 0, 0)
        header_layout.setSpacing(4)
        header_layout.addWidget(top_header)
        v.addWidget(header_area)
        self._update_header()

        toolbar = QtWidgets.QFrame()
        toolbar.setObjectName("toolbar")
        bar = QtWidgets.QHBoxLayout(toolbar)
        bar.setContentsMargins(13, 1, 13, 1)
        bar.setSpacing(5)
        self.tabs = QtWidgets.QButtonGroup(self)
        for k, (text, view) in enumerate(VIEWS):
            b = QtWidgets.QPushButton(text)
            b.setObjectName("tab")
            b.setCheckable(True)
            b.setChecked(view == self.settings_data["view"])
            b.setShortcut(f"Ctrl+{k + 1}")
            b.setToolTip(f"Ctrl+{k + 1}")
            b.clicked.connect(lambda _=0, v=view: self.set_view(v))
            self.tabs.addButton(b, k)
            bar.addWidget(b)
        bar.addSpacing(5)
        self.span_sliders = {}
        self.span_labels = {}
        for unit, low, high, seconds in (("h", 1, 24, 3600), ("d", 2, 7, 86400)):
            slider = QtWidgets.QSlider(QtCore.Qt.Horizontal)
            slider.setRange(low, high)
            slider.setSingleStep(1)
            slider.setPageStep(1)
            slider.setTracking(False)
            slider.setFixedWidth(110)
            slider.setAccessibleName("Hours" if unit == "h" else "Days")
            slider.setToolTip(f"Show the last {low}–{high} {unit} of data")
            slider.setValue(max(low, min(high, self.span // seconds)))
            value = label("", "span-value")
            value.setMinimumWidth(34)
            self.span_sliders[unit] = slider
            self.span_labels[unit] = value
            slider.sliderMoved.connect(lambda n, u=unit: self.span_labels[u].setText(f"{n} {u}"))
            slider.valueChanged.connect(lambda n, k=seconds: self.go_live(n * k))
            # Clicking/releasing an unchanged thumb also selects that range.
            slider.sliderReleased.connect(lambda u=unit, k=seconds: self._select_span(u, k))
            bar.addWidget(slider)
            bar.addWidget(value)
        self.back = QtWidgets.QPushButton("Back to live")
        self.back.setObjectName("primary")
        self.back.clicked.connect(lambda: self.go_live(self.span))
        bar.addWidget(self.back)
        bar.addWidget(self.destination, 1)
        prev, nxt = QtWidgets.QToolButton(text="‹"), QtWidgets.QToolButton(text="›")
        prev.setToolTip("Previous day with data")
        nxt.setToolTip("Next day with data")
        prev.clicked.connect(lambda: self.step_day(-1))
        nxt.clicked.connect(lambda: self.step_day(1))
        self.date = QtWidgets.QDateEdit(QtCore.QDate.currentDate(), calendarPopup=True)
        self.date.setDisplayFormat("MMM d, yyyy")
        self.date.setMinimumWidth(135)
        self.date.setToolTip("Days with data are bold in the calendar")
        cal = self.date.calendarWidget()
        cal.setVerticalHeaderFormat(QtWidgets.QCalendarWidget.NoVerticalHeader)
        cal.clicked.connect(lambda *_: self.show_day())
        self.date.editingFinished.connect(self._date_typed)
        for w in (prev, self.date, nxt):
            bar.addWidget(w)
        header_layout.addWidget(toolbar)

        dashboard = QtWidgets.QWidget(page)
        dashboard.setObjectName("dashboard-body")
        dashboard_layout = QtWidgets.QVBoxLayout(dashboard)
        dashboard_layout.setContentsMargins(8, 4, 8, 6)
        dashboard_layout.setSpacing(4)
        channels = [
            Channel(s, i, self.settings_data, c)
            for s in configuration.SOURCES.values()
            for i in range(s.n)
        ]
        body = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        body.setHandleWidth(12)
        body.setChildrenCollapsible(False)
        self.panels = []
        for kind, title in (("temp", "Temperatures"), ("pressure", "Pressures")):
            mine = [
                channel
                for channel in channels
                if channel.instrument_definition.kind == kind and channel.channel_settings["show"]
            ]
            if not mine:
                continue
            p = PlotPanel(kind, title, mine, 3, c, self.settings_data, self.states, parent=body)
            p.enlarge.connect(self.enlarge)
            p.zoomed.connect(self._load_days)
            p.limits_changed.connect(self._limits_changed)
            p.renamed.connect(self.rename_channel)
            body.addWidget(p)
            self.panels.append(p)
        body.setSizes([1000] * len(self.panels))
        dashboard_layout.addWidget(body, 1)
        self.nothing = label(
            "Every channel here is hidden. Turn some on under Settings > Channels.", "soft"
        )
        self.nothing.setAlignment(QtCore.Qt.AlignCenter)
        dashboard_layout.addWidget(self.nothing, 1)
        v.addWidget(dashboard, 1)
        self._show_panels()
        self.setCentralWidget(page)
        page.setFocusPolicy(QtCore.Qt.ClickFocus)
        page.setFocus()
        self._mark()

    def set_view(self, view):
        self.settings_data["view"] = view
        for k, (_, v) in enumerate(VIEWS):
            self.tabs.button(k).setChecked(v == view)
        self._store()
        self._show_panels()
        self.redraw()
        self.refresh_status()

    def _show_panels(self):
        view = self.settings_data["view"]
        for p in self.panels:
            p.setVisible(view in (p.kind, "split"))
            p.set_columns(4 if view == "temp" else 3)
            p.arrange(self.snapshot)
        # The chosen kind may have every channel hidden in Settings.
        self.nothing.setVisible(all(p.isHidden() for p in self.panels))

    # ---- enlarged plot ----
    def enlarge(self, tile):
        if self.big:
            return
        tile._leave()
        self.big = EnlargedPlot(tile, self)
        self.big.closed.connect(self._unlarge)
        self.big.limits_changed.connect(self._store)
        self.big.tile.renamed.connect(self.rename_channel)
        self.refresh_status()

    def rename_channel(self, channel, text):
        channel.channel_settings["name"] = text
        channel.name = text
        tiles = [tile for panel in self.panels for tile in panel.tiles]
        if self.big:
            tiles.append(self.big.tile)
        for tile in tiles:
            if tile.single and tile.channels[0].key == channel.key:
                tile.title = text
                tile.name_widget.setText(text)
            if hasattr(tile, "legend"):
                for i, c in enumerate(tile.channels, 1):
                    if c.key == channel.key:
                        tile.legend.setItemText(i, text)
        self._store()

    def _unlarge(self):
        self.big = None

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.big:
            QtCore.QTimer.singleShot(0, lambda: self.big and self.big.follow_window())

    def _store(self):
        try:
            self._save_cfg(self.settings_data)
        except OSError:
            pass

    def _limits_changed(self):
        self._store()
        self.redraw()

    # ---- time range ----
    def _select_span(self, unit, seconds):
        span = self.span_sliders[unit].value() * seconds
        if not self.follow or span != self.span:
            self.go_live(span)

    def _mark(self):
        for unit, seconds in (("h", 3600), ("d", 86400)):
            slider = self.span_sliders[unit]
            active = self.follow and ((self.span <= 86400) == (unit == "h"))
            if active:
                with QtCore.QSignalBlocker(slider):
                    slider.setValue(self.span // seconds)
            self.span_labels[unit].setText(f"{slider.value()} {unit}")
            self.span_labels[unit].setProperty("active", active)
            self.span_labels[unit].style().unpolish(self.span_labels[unit])
            self.span_labels[unit].style().polish(self.span_labels[unit])
        self.back.setVisible(not self.follow)
        self._update_header()

    def _set_shared(self, lo, hi):
        """Choosing a range at the top applies to every plot."""
        for s in self.states.values():
            s.x = None
        self.x = (lo, hi)
        self._mark()
        self.redraw()
        self._load_days()

    def go_live(self, span):
        self.span, self.follow = span, True
        self.date.setDate(QtCore.QDate.currentDate())
        now = log_files.current_time_seconds()
        self._set_shared(now - span, now)

    def _date_typed(self):
        # Also fires on focus loss, so act only if the date really changed.
        if self.date.hasFocus() and self.date.date() != self._shown_day():
            self.show_day()

    def _shown_day(self):
        d = log_files.seconds_to_time(self.x[1] - 1)
        return QtCore.QDate(d.year, d.month, d.day)

    def show_day(self, day=None):
        if day:
            self.date.setDate(QtCore.QDate(day.year, day.month, day.day))
        d = self.date.date()
        lo = log_files.time_to_seconds(datetime.datetime(d.year(), d.month(), d.day()))
        self.follow = False
        self._set_shared(lo, lo + 86400)

    def step_day(self, direction):
        have = set().union(*self.snapshot.days.values()) if self.snapshot else set()
        cur = self.date.date().toPython()
        there = [x for x in have if (x > cur if direction > 0 else x < cur)]
        if there:
            self.show_day(min(there) if direction > 0 else max(there))

    def redraw(self):
        for p in self.panels:
            if not p.isHidden():
                p.show_data(self.snapshot, self.x)
        if self.big:
            self.big.tile.show_data(self.snapshot, self.x)

    def _load_days(self):
        days = set()
        for lo, hi in {self.x, *(s.x for s in self.states.values() if s.x)}:
            d, last = log_files.seconds_to_time(lo).date(), log_files.seconds_to_time(hi - 1).date()
            while d <= last:
                days.add(d)
                d += datetime.timedelta(days=1)
        self.reader.set_days(days)

    # ---- data ----
    def start_reader(self):
        if self.reader:
            self.reader.shutdown()
        self.reader = LogReader(
            {
                instrument_id: configuration.folder(self.settings_data, instrument_id)
                for instrument_id in configuration.SOURCES
            }
        )
        self.reader.updated.connect(self.on_snapshot)
        self._load_days()
        self.reader.start()

    def on_snapshot(self, snapshot):
        old, self.snapshot = self.snapshot, snapshot
        for instrument_id in DRIVERS:
            recording_worker = self.recorders.get(instrument_id)
            new = snapshot.latest.get(instrument_id)
            was = old.latest.get(instrument_id) if old else None
            if recording_worker and recording_worker.active:
                self.stopped_at[instrument_id] = log_files.current_time_seconds()
                self.elsewhere.pop(instrument_id, None)
            elif new and was and new[0] > max(was[0], self.stopped_at.get(instrument_id, 0)):
                # Rows are arriving that this app did not write.
                self.elsewhere[instrument_id] = (log_files.current_time_seconds(), new[2])
        if self.follow:
            now = log_files.current_time_seconds()
            self.x = (now - self.span, now)
        self.redraw()
        if not old or snapshot.days != old.days:
            self._bold_days()
        self.refresh_status()

    def _bold_days(self):
        cal, bold = self.date.calendarWidget(), QtGui.QTextCharFormat()
        bold.setFontWeight(QtGui.QFont.Bold)
        bold.setForeground(QtGui.QColor(self.colors["accent"]))
        for days in self.snapshot.days.values():
            for d in days:
                cal.setDateTextFormat(QtCore.QDate(d.year, d.month, d.day), bold)

    def _update_header(self):
        """Display operating mode separately from the plotted date range."""
        mode = "DEMO · SIMULATED" if self.demo else (
            "VIEW ONLY" if self.settings_data["view_only"] else "MONITOR"
        )
        self.mode_text.setText(mode)
        root = self.settings_data["log_root"]
        confirmed = root == self.settings_data.get("confirmed_log_root")
        destination = ("Simulated logs: " if self.demo else "Logs: " if confirmed else "Unconfirmed logs: ") + root
        self.destination.setToolTip(destination)
        self.destination.setText(self.destination.fontMetrics().elidedText(destination, QtCore.Qt.ElideMiddle, max(40, self.destination.width())))
        self.range_text.setText("LIVE WINDOW" if self.follow else "HISTORICAL VIEW")
        self.clock_text.setText(datetime.datetime.now().strftime("%H:%M:%S"))

    def tick(self):
        self._update_header()
        if self.follow:
            now = log_files.current_time_seconds()
            # Redraw only when the window has moved by about a pixel.
            if now - self.x[1] > max(2, self.span / 600):
                self.x = (now - self.span, now)
                self.redraw()
                self._load_days()
        self.refresh_status()

    def refresh_status(self):
        now = log_files.current_time_seconds()
        for instrument_id, card in self.cards.items():
            seen = self.elsewhere.get(instrument_id)
            card.refresh(
                self.recorders.get(instrument_id),
                self.snapshot,
                bool(seen) and now - seen[0] < max(3 * seen[1], 15),
            )
        for p in self.panels:
            p.update_values(self.recorders)
        if self.big:
            self.big.tile.update_value(self.recorders)

    # ---- actions ----
    def toggle(self, instrument_id):
        recording_worker = self.recorders.get(instrument_id)
        if recording_worker and recording_worker.active:
            recording_worker.stop()
        else:
            s = self.settings_data["instruments"][instrument_id]
            if not self.demo and not s["port"]:
                QtWidgets.QMessageBox.information(
                    self,
                    "Choose a port",
                    f"Choose the port for the {configuration.SOURCES[instrument_id].label} in Settings first.",
                )
                return
            if not self.demo:
                if self.settings_data["view_only"]:
                    QtWidgets.QMessageBox.warning(self, "View only", "Disable view-only mode before recording.")
                    return
                problem = configuration.recording_folder_problem(self.settings_data, instrument_id)
                if problem:
                    QtWidgets.QMessageBox.warning(self, "Recording blocked", problem)
                    return
            folder = configuration.folder(self.settings_data, instrument_id)
            if self.demo:
                folder = configuration.folder({"log_root": self.demo_root}, instrument_id)
                connect = lambda: SimulatedInstrument(instrument_id)
            else:
                connect = lambda port=s["port"]: DRIVERS[instrument_id](port)
            recording_worker = MeasurementRecorder(
                instrument_id,
                connect,
                folder,
                s["interval"],
                padded_time=instrument_id != "lakeshore",
                rescue_dir=str(
                    configuration.application_data_folder()
                    / ("demo-unsaved" if self.demo else "unsaved")
                    / configuration.SOURCES[instrument_id].subdir
                ),
            )
            if not self.demo:
                recording_worker.required_root = self.settings_data["log_root"]
            self.recorders[instrument_id] = recording_worker
            recording_worker.start()
        self.stopped_at[instrument_id] = log_files.current_time_seconds()
        self.elsewhere.pop(instrument_id, None)
        self.refresh_status()

    def active(self):
        return [r for r in self.recorders.values() if r.active]

    def open_folder(self):
        path = self.settings_data["log_root"]
        if not QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(path)):
            QtWidgets.QMessageBox.warning(self, "Log folder", f"Could not open {path}")

    def settings(self):
        draft = copy.deepcopy(self.settings_data)
        if (
            SettingsDialog(draft, self, bool(self.active()), self.demo).exec()
            != QtWidgets.QDialog.Accepted
        ):
            return
        if self.demo:
            draft["log_root"] = self.demo_root
        moved = draft["log_root"] != self.settings_data["log_root"]
        self.settings_data = draft
        try:
            self._save_cfg(draft)
        except OSError as e:
            QtWidgets.QMessageBox.warning(self, "Settings", f"Settings could not be saved: {e}")
        shown = self._shown_day()
        self.build()
        if not self.follow:
            self.date.setDate(shown)
        if moved:
            self.snapshot = None
            self.start_reader()
        elif self.snapshot:
            self._bold_days()
        self.redraw()
        self.refresh_status()

    def closeEvent(self, e):
        updater = getattr(self, "update_controller", None)

        if updater is not None and updater.busy():
            QtWidgets.QMessageBox.information(
                self,
                "Update in progress",
                "Please wait for the update operation to finish."
            )
            e.ignore()
            return

        busy = self.active()
        if busy and not self.demo:
            names = " and ".join(
                configuration.SOURCES[r.instrument_id].label
                for r in busy
            )
            box = QtWidgets.QMessageBox(
                QtWidgets.QMessageBox.Question,
                "Stop recording?",
                f"{names} will stop recording if you close the app.",
                parent=self,
            )
            stop = box.addButton(
                "Stop and close", QtWidgets.QMessageBox.AcceptRole
            )
            keep = box.addButton(
                "Keep recording", QtWidgets.QMessageBox.RejectRole
            )
            box.setDefaultButton(keep)
            box.exec()
            if box.clickedButton() is not stop:
                e.ignore()
                return
        if busy:
            self.setCursor(QtCore.Qt.WaitCursor)
            for r in busy:
                r.stop()
            for r in busy:
                r.join(15)
        self.clock.stop()
        self.reader.shutdown()
        e.accept()
