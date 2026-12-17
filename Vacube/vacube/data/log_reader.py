"""Reads logs on a background thread, so a slow network drive cannot freeze
the window."""

import datetime
import logging
import os
import threading
import time

import numpy as np
from PySide6 import QtCore

from vacube import configuration
from vacube.data.log_files import DailyLog, find_log_dates

log = logging.getLogger(__name__)
MAX_DAYS = 31


class Snapshot:
    def __init__(self):
        self.data = {}  # sid -> (t, values) for the dates on screen
        self.latest = {}  # sid -> (t, values, typical interval)
        self.days = {}  # sid -> set of dates that have a file
        self.errors = {}  # sid -> message


class LogReader(QtCore.QThread):
    updated = QtCore.Signal(object)
    POLL_S = 2.0

    def __init__(self, folders):
        super().__init__()
        self._folders = folders
        today = datetime.date.today()
        self._wanted = frozenset([today])
        self._wake, self._quit = threading.Event(), False
        self._logs, self._listing = {}, {}

    def set_days(self, days):
        """Choose which days to load. Plots can be zoomed to different dates."""
        days = frozenset(days)
        if days != self._wanted:
            self._wanted = days
            self._wake.set()

    def shutdown(self):
        self._quit = True
        self._wake.set()
        self.wait(3000)

    def run(self):
        previous = None
        while not self._quit:
            self._wake.clear()
            requested_days = self._wanted
            try:
                snapshot, changed = self.collect(requested_days)
                key = (requested_days, tuple(sorted(snapshot.errors.items())))
                if changed or key != previous:
                    previous = key
                    self.updated.emit(snapshot)
            except Exception:
                log.exception("reading logs failed")
            self._wake.wait(self.POLL_S)

    def collect(self, requested_days):
        snapshot, changed = Snapshot(), False
        for instrument_id, folder in self._folders.items():
            instrument_definition = configuration.SOURCES[instrument_id]
            try:
                days = self._days(instrument_id, folder)
                snapshot.days[instrument_id] = set(days)
                newest = max(days) if days else None
                ts, vs = [], []
                for day in sorted(days):
                    on_screen = day in requested_days
                    if not on_screen and day != newest:
                        continue
                    key = (instrument_id, day)
                    if key not in self._logs:
                        self._logs[key] = DailyLog(
                            days[day], day, instrument_definition.n, instrument_definition.kind
                        )
                    d = self._logs[key]
                    changed |= d.refresh()
                    if on_screen and len(d.t):
                        ts.append(d.t)
                        vs.append(d.v)
                    if day == newest and len(d.t):
                        step = float(np.median(np.diff(d.t[-20:]))) if len(d.t) > 2 else 60.0
                        snapshot.latest[instrument_id] = (d.t[-1], d.v[-1], step)
                if ts:
                    snapshot.data[instrument_id] = (np.concatenate(ts), np.concatenate(vs))
            except FileNotFoundError:
                self._listing.pop(instrument_id, None)
                # No subfolder just means this instrument was never recorded.
                root = os.path.dirname(folder)
                if instrument_definition.recordable and not os.path.isdir(root):
                    snapshot.errors[instrument_id] = f"Log folder not found: {root}"
            except OSError as e:
                self._listing.pop(instrument_id, None)
                if instrument_definition.recordable:
                    snapshot.errors[instrument_id] = (
                        f"Cannot read the log folder: {e.strerror or e}"
                    )
        if len(self._logs) > 250:
            self._logs = {k: v for k, v in self._logs.items() if k[1] in requested_days}
        return snapshot, changed

    def _days(self, instrument_id, folder):
        """Listing hundreds of files over a network is slow, so do it rarely."""
        today = datetime.date.today()
        cached = self._listing.get(instrument_id)
        if cached:
            when, as_of, days = cached
            # Look more often while waiting for today's file to appear.
            waiting = configuration.SOURCES[instrument_id].recordable and today not in days
            if as_of == today and time.monotonic() - when < (5 if waiting else 60):
                return days
        days = {d: p for d, p in find_log_dates(folder).items() if d <= today}
        self._listing[instrument_id] = (time.monotonic(), today, days)
        return days
