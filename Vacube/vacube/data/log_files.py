"""Reading the daily text log files.

Times are "local seconds": local wall-clock time treated as if it were UTC.
That keeps plots lined up with the times written in the files.
"""

import datetime
import math
import os
import re

import numpy as np

EPOCH = datetime.datetime(1970, 1, 1)
GAP_S = 300  # always a break in the line, whatever the logging interval
OVER_RANGE_K = 500  # the 218 reports 505 K on inputs with no usable sensor
_NAME = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})\.txt$")


def time_to_seconds(when):
    return (when - EPOCH).total_seconds()


def seconds_to_time(seconds):
    return EPOCH + datetime.timedelta(seconds=float(seconds))


def current_time_seconds():
    return time_to_seconds(datetime.datetime.now())


def daily_filename(day):
    """Existing logs are not zero padded (2026-9-7.txt); keep it that way."""
    return f"{day.year}-{day.month}-{day.day}.txt"


def find_log_dates(folder):
    """{date: path} for every daily log. Raises OSError if unreachable."""
    out = {}
    for name in os.listdir(folder):
        m = _NAME.match(name)
        if m:
            try:
                out[datetime.date(*map(int, m.groups()))] = os.path.join(folder, name)
            except ValueError:
                pass
    return out


def parse_log_row(line, channel_count, kind):
    """Return (seconds since midnight, readings), or None for an invalid time.

    Each row has a time followed by one reading per channel. Invalid or
    missing measurements are represented by NaN rather than fabricated data.
    """
    parts = line.strip().split(",")
    try:
        hours, minutes, seconds = parts[0].split(":")
        time_of_day = int(hours) * 3600 + int(minutes) * 60 + float(seconds)
    except ValueError:
        return None

    values = [math.nan] * channel_count
    for index, field in enumerate(parts[1 : channel_count + 1]):
        try:
            value = float(field)
        except ValueError:
            continue
        if not math.isfinite(value):
            continue
        # Existing pressure logs use zero for "open" or "no cable".
        if kind == "pressure" and value <= 0:
            continue
        if kind == "temp" and (value >= OVER_RANGE_K or value <= 0):
            continue
        values[index] = value
    return time_of_day, values


class DailyLog:
    """One daily file. Each refresh reads only what was added since the last."""

    def __init__(self, path, day, n, kind):
        self.path = path
        self.n = n
        self.kind = kind
        self.base = time_to_seconds(datetime.datetime.combine(day, datetime.time()))
        self._reset()

    def _reset(self):
        self.offset = 0
        self._tail = b""  # Unfinished line from the last read.
        self._t = []  # All timestamps read from this file.
        self._v = []  # All measurement rows read from this file.
        self.t, self.v = np.empty(0), np.empty((0, self.n))

    def refresh(self):
        """Returns True if anything new was read."""
        size = os.path.getsize(self.path)
        if size == self.offset:
            return False
        if size < self.offset:  # replaced by a shorter file
            self._reset()
        with open(self.path, "rb") as f:
            f.seek(self.offset)
            chunk = f.read()
        self.offset += len(chunk)
        lines = (self._tail + chunk).split(b"\n")
        self._tail = lines.pop()  # possibly half-written; finish next time
        before = len(self._t)
        for line in lines:
            row = parse_log_row(line.decode("utf-8", "replace"), self.n, self.kind)
            if row:
                self._t.append(self.base + row[0])
                self._v.append(row[1])
        if len(self._t) == before:
            return False
        t, v = np.array(self._t), np.array(self._v)
        if np.any(np.diff(t) < 0):  # clock moved back, e.g. daylight saving
            order = np.argsort(t, kind="stable")
            t, v = t[order], v[order]
        self.t, self.v = t, v
        return True
