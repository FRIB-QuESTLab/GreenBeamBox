"""Settings window."""

import os

from PySide6 import QtCore, QtWidgets

from vacube import configuration
from vacube.interface.shared_widgets import label


class SettingsDialog(QtWidgets.QDialog):
    def __init__(self, settings_data, parent, busy, demo=False):
        super().__init__(parent)
        self.settings_data = settings_data
        self.setWindowTitle("Settings")
        self.resize(760, 620)
        tabs = QtWidgets.QTabWidget()
        tabs.addTab(self._general(busy, demo), "General")
        tabs.addTab(self._channels(), "Channels")
        self.problem = label("")
        buttons = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Cancel)
        ok = buttons.addButton("Save settings", QtWidgets.QDialogButtonBox.AcceptRole)
        ok.setObjectName("primary")
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        v = QtWidgets.QVBoxLayout(self)
        v.addWidget(tabs, 1)
        v.addWidget(self.problem)
        v.addWidget(buttons)

    def _general(self, busy, demo):
        from serial.tools import list_ports

        page, form = QtWidgets.QWidget(), QtWidgets.QFormLayout()
        page.setLayout(form)
        form.setVerticalSpacing(12)
        form.setContentsMargins(16, 16, 16, 16)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.AllNonFixedFieldsGrow)
        if busy:
            form.addRow(label("Stop recording to change the folder, ports or intervals.", "soft"))
        self.root = QtWidgets.QLineEdit(self.settings_data["log_root"])
        browse = QtWidgets.QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        h = QtWidgets.QHBoxLayout()
        h.addWidget(self.root, 1)
        h.addWidget(browse)
        form.addRow("Log folder", h)
        self.confirm_root = QtWidgets.QCheckBox("Confirm this folder as the recording destination")
        self.confirm_root.setChecked(bool(self.root.text()) and self.root.text() == self.settings_data.get("confirmed_log_root"))
        self.root.textChanged.connect(lambda: self.confirm_root.setChecked(False))
        form.addRow("", self.confirm_root)
        locked = [self.root, browse, self.confirm_root]
        ports = [(p.device, p.description) for p in list_ports.comports()]
        self.inst = {}
        for instrument_id, s in self.settings_data["instruments"].items():
            port = QtWidgets.QComboBox()
            port.setEditable(True)
            for device, desc in ports:
                port.addItem(f"{device}  ({desc})" if desc not in ("", "n/a") else device, device)
            port.setEditText(s["port"])
            port.lineEdit().setPlaceholderText("Not set")
            every = QtWidgets.QDoubleSpinBox()
            every.setRange(1, 3600)
            every.setDecimals(0)
            every.setButtonSymbols(QtWidgets.QAbstractSpinBox.NoButtons)
            every.setSuffix(" s")
            every.setValue(s["interval"])
            h = QtWidgets.QHBoxLayout()
            h.addWidget(label("Port", "soft"))
            h.addWidget(port, 1)
            h.addWidget(label("Read every", "soft"))
            h.addWidget(every)
            form.addRow(configuration.SOURCES[instrument_id].label, h)
            self.inst[instrument_id] = (port, every)
            locked += [port, every]
        for w in locked:
            w.setDisabled(busy)
        if demo:
            for w in (self.root, browse, self.confirm_root):
                w.setDisabled(True)
                w.setToolTip("Locked in demo mode, so simulated readings never reach real logs")
        self.view_only = QtWidgets.QCheckBox(
            "View only: hide the recording buttons on this computer"
        )
        self.view_only.setChecked(self.settings_data["view_only"])
        self.view_only.setDisabled(busy)
        self.auto = QtWidgets.QCheckBox("Start recording when the app opens")
        self.auto.setChecked(self.settings_data["start_on_open"])
        self.dark = QtWidgets.QCheckBox("Dark theme")
        self.dark.setChecked(self.settings_data["theme"] == "dark")
        for w in (self.view_only, self.auto, self.dark):
            form.addRow("", w)
        return page

    def _browse(self):
        d = QtWidgets.QFileDialog.getExistingDirectory(
            self, "Folder that holds the logs", self.root.text()
        )
        if d:
            self.root.setText(os.path.normpath(d))

    def _channels(self):
        page, v = QtWidgets.QWidget(), QtWidgets.QVBoxLayout()
        page.setLayout(v)
        note = label(
            "Channels with the same group, such as “Cube 1”, are placed together. "
            "Y limits fix one plot's scale; blank is automatic.",
            "soft",
        )
        note.setWordWrap(True)
        v.addWidget(note)
        keys = list(self.settings_data["channels"])
        t = self.table = QtWidgets.QTableWidget(len(keys), 6)
        t.setHorizontalHeaderLabels(["Show", "Instrument input", "Name", "Group", "Y min", "Y max"])
        t.verticalHeader().hide()
        t.setSelectionMode(QtWidgets.QAbstractItemView.NoSelection)
        for r, key in enumerate(keys):
            c = self.settings_data["channels"][key]
            instrument_id, i = key.split(":")
            instrument_definition = configuration.SOURCES[instrument_id]
            show = QtWidgets.QTableWidgetItem()
            show.setFlags(QtCore.Qt.ItemIsUserCheckable | QtCore.Qt.ItemIsEnabled)
            show.setCheckState(QtCore.Qt.Checked if c["show"] else QtCore.Qt.Unchecked)
            t.setItem(r, 0, show)
            where = QtWidgets.QTableWidgetItem(
                instrument_definition.label
                if instrument_definition.n == 1
                else f"{instrument_definition.label}, "
                + (
                    instrument_definition.names[int(i)]
                    if instrument_id == "xgs"
                    else f"input {'AB'[int(i)] if instrument_id == 'ls331' else int(i) + 1}"
                )
            )
            where.setFlags(QtCore.Qt.ItemIsEnabled)
            t.setItem(r, 1, where)
            for col, k in ((2, "name"), (3, "group"), (4, "ymin"), (5, "ymax")):
                t.setItem(r, col, QtWidgets.QTableWidgetItem("" if c[k] is None else str(c[k])))
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QtWidgets.QHeaderView.Stretch)
        hh.setSectionResizeMode(3, QtWidgets.QHeaderView.Stretch)
        v.addWidget(t, 1)
        return page

    def _save(self):
        new = {}
        for r, key in enumerate(self.settings_data["channels"]):
            cell = [self.table.item(r, c).text().strip() for c in range(6)]
            try:
                lo, hi = (float(x) if x else None for x in cell[4:6])
                if lo is not None and hi is not None and lo >= hi:
                    raise ValueError
            except ValueError:
                self.problem.setText(
                    f"Check the Y limits for {cell[1]}: " "use numbers, with min below max."
                )
                return
            new[key] = {
                "name": cell[2] or cell[1],
                "group": cell[3],
                "ymin": lo,
                "ymax": hi,
                "show": self.table.item(r, 0).checkState() == QtCore.Qt.Checked,
            }
        used = {}
        for instrument_id, (port, every) in self.inst.items():
            text = port.currentText().strip()
            k = port.findText(text)
            name = (port.itemData(k) if k >= 0 else text).strip()
            if name and name in used:
                self.problem.setText(f"Two instruments are set to {name}. Give each its own port.")
                return
            if name:
                used[name] = instrument_id
            self.settings_data["instruments"][instrument_id] = {
                "port": name,
                "interval": every.value(),
            }
        self.settings_data["channels"] = new
        self.settings_data["log_root"] = self.root.text().strip()
        self.settings_data["confirmed_log_root"] = self.root.text().strip() if self.confirm_root.isChecked() else ""
        self.settings_data["view_only"] = self.view_only.isChecked()
        self.settings_data["start_on_open"] = self.auto.isChecked()
        self.settings_data["theme"] = "dark" if self.dark.isChecked() else "light"
        self.accept()
