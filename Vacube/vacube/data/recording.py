"""Background recording. A fault is shown and retried; it never ends the run."""

import datetime
import logging
import math
import os
import sys
import threading
import time

from vacube.instruments import NoInstrumentReply
from vacube.data.log_files import daily_filename

log = logging.getLogger(__name__)


def keep_pc_awake(on):
    """Stop Windows from sleeping mid-run. Applies to the calling thread."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if on else 0x80000000)


def explain(exc):
    text = str(exc)
    if "FileNotFoundError" in text or "could not find" in text.lower():
        return "Port not found. Check the cable and the port in Settings."
    if "PermissionError" in text or "Access is denied" in text:
        return "Port is in use by another program."
    return text or type(exc).__name__


class MeasurementRecorder:
    STOPPED, CONNECTING, RECORDING, RETRYING, STOPPING = (
        "stopped",
        "connecting",
        "recording",
        "retrying",
        "stopping",
    )
    MISSES_BEFORE_REOPEN = 3
    RETRY_S = 5

    def __init__(self, instrument_id, connect, folder, interval, padded_time, rescue_dir):
        self.instrument_id, self.connect, self.folder = instrument_id, connect, folder
        self.interval = max(1.0, float(interval))
        self.padded_time, self.rescue_dir = padded_time, rescue_dir
        self.state, self.message, self.notes = self.STOPPED, "", {}
        self.unsaved = []  # (file name, line) waiting for the folder
        self.rescued = None
        self.required_root = None  # real recording sets this to the confirmed root
        self._stop = threading.Event()
        self._thread = None

    @property
    def active(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if not self.active:
            self._stop.clear()
            self.state, self.message = self.CONNECTING, ""
            self._thread = threading.Thread(
                target=self._run, daemon=True, name=f"rec-{self.instrument_id}"
            )
            self._thread.start()

    def stop(self):
        if self.active:
            self.state = self.STOPPING
            self._stop.set()

    def join(self, timeout=None):
        if self._thread:
            self._thread.join(timeout)

    # ---- worker thread ----
    def _set(self, state, message=""):
        if not self._stop.is_set():
            self.state, self.message = state, message

    def _run(self):
        keep_pc_awake(True)
        device, misses = None, 0
        due = time.monotonic()
        try:
            while not self._stop.is_set():
                if device is None:
                    try:
                        device, misses = self.connect(), 0
                    except Exception as e:
                        log.warning("%s: cannot connect: %s", self.instrument_id, e)
                        self._set(self.RETRYING, explain(e))
                        self._flush()
                        self._stop.wait(self.RETRY_S)
                        continue
                    due = time.monotonic()
                try:
                    values, self.notes = device.read()
                    misses = 0
                    self._set(self.RECORDING)
                except NoInstrumentReply as e:
                    values, misses = [math.nan] * device.n, misses + 1
                    log.warning("%s: %s (%d in a row)", self.instrument_id, e, misses)
                    self._set(self.RETRYING, str(e))
                except Exception as e:  # unplugged or port fault
                    log.warning("%s: %s", self.instrument_id, e)
                    self._set(self.RETRYING, explain(e))
                    device = self._close(device)
                    self._stop.wait(self.RETRY_S)
                    continue
                self._save(values)
                if misses >= self.MISSES_BEFORE_REOPEN:
                    device = self._close(device)
                due += self.interval
                wait = due - time.monotonic()
                if wait < 0:  # fell behind: do not burst
                    due, wait = time.monotonic(), 0
                self._stop.wait(wait)
        except Exception:
            log.exception("%s: recorder crashed", self.instrument_id)
            self.message = "Recording stopped by an unexpected error. See app.log."
        finally:
            self._close(device)
            self._flush()
            self._rescue()
            keep_pc_awake(False)
            self.state = self.STOPPED

    @staticmethod
    def _close(device):
        try:
            if device:
                device.close()
        except Exception as e:
            log.warning("close failed: %s", e)

    def _save(self, values):
        # One timestamp for both file and row, so midnight cannot split them.
        now = datetime.datetime.now()
        stamp = f"{now:%H:%M:%S}" if self.padded_time else f"{now.hour}:{now.minute}:{now.second}"
        self.unsaved.append((daily_filename(now), ",".join([stamp, *map(str, values)]) + "\n"))
        self._flush()

    def _write(self, folder):
        os.makedirs(folder, exist_ok=True)
        while self.unsaved:
            name = self.unsaved[0][0]
            batch = [line for n, line in self.unsaved if n == name]
            with open(os.path.join(folder, name), "a", encoding="utf-8") as f:
                f.write("".join(batch))
            self.unsaved = [u for u in self.unsaved if u[0] != name]

    def _flush(self):
        if not self.unsaved:
            return
        try:
            if self.required_root is not None and not os.path.isdir(self.required_root):
                raise OSError(f"Confirmed log root unavailable: {self.required_root}")
            self._write(self.folder)
        except OSError as e:
            log.warning("%s: cannot write to %s: %s", self.instrument_id, self.folder, e)

    def _rescue(self):
        """Folder still unreachable at stop: keep the readings on this PC."""
        if self.unsaved:
            try:
                self._write(self.rescue_dir)
                self.rescued = self.rescue_dir
                self.message = f"Log folder unreachable. Readings saved in {self.rescue_dir}"
            except OSError:
                log.exception("%s: %d readings lost", self.instrument_id, len(self.unsaved))
