import datetime
import math
import threading
import time

import numpy as np
import pytest

from vacube import configuration, instruments
from vacube.data import log_files, plot_sampling, recording


class FakeSerial:
    def __init__(self, replies):
        self.replies, self.sent, self.buf, self.closed = list(replies), [], b"", False

    def reset_input_buffer(self):
        self.buf = b""

    def write(self, b):
        self.sent.append(b)
        self.buf += self.replies.pop(0) if self.replies else b""

    def _take(self, end):
        i = self.buf.find(end)
        i = len(self.buf) if i < 0 else i + len(end)
        out, self.buf = self.buf[:i], self.buf[i:]
        return out

    def readline(self):
        return self._take(b"\n")

    def read_until(self, end):
        return self._take(end)

    def close(self):
        self.closed = True


def dev(cls, replies):
    d = cls.__new__(cls)
    d.ser = FakeSerial(replies)
    return d


# ---- instruments ----
def test_lakeshore_reads_eight_channels_with_original_command():
    d = dev(instruments.Lakeshore218, [b"+%d.5\r\n" % i for i in range(1, 9)])
    assert d.read()[0] == [i + 0.5 for i in range(1, 9)]
    assert d.ser.sent[0] == b"KRDG?1\r\n"


def test_331_matches_front_panel_photo_and_only_ever_queries():
    d = dev(instruments.Lakeshore331, [b"+6.606\r\n", b"+5.513\r\n"])
    assert d.read()[0] == [6.606, 5.513]
    assert d.ser.sent == [b"KRDG? A\r\n", b"KRDG? B\r\n"]


def test_lakeshore_one_missed_reply_is_retried():
    d = dev(instruments.Lakeshore218, [b"", *[b"+4.2\r\n"] * 8])
    assert d.read()[0] == [4.2] * 8


def test_lakeshore_dead_channel_is_nan_and_others_stay_in_place():
    r = [b"+%d.0\r\n" % i for i in range(1, 9)]
    d = dev(instruments.Lakeshore218, r[:2] + [b"", b""] + r[3:])
    v = d.read()[0]
    assert math.isnan(v[2]) and v[3] == 4.0 and v[7] == 8.0


def test_lakeshore_silent_raises():
    with pytest.raises(instruments.NoInstrumentReply):
        dev(instruments.Lakeshore218, []).read()


def test_xgs_matches_front_panel_photo():
    d = dev(
        instruments.XGS600, [b">2.428E-01,4.005E-07,1.400E-07,NOCBL,1.000E-04,OPEN,OPEN,OPEN\r"]
    )
    values, notes = d.read()
    assert values == [0.2428, 4.005e-7, 1.4e-7, 0.0, 1e-4, 0.0, 0.0, 0.0]
    assert notes == {3: "NOCBL", 5: "OPEN", 6: "OPEN", 7: "OPEN"}


def test_xgs_silent_raises_instead_of_logging_zero():
    with pytest.raises(instruments.NoInstrumentReply):
        dev(instruments.XGS600, []).read()


# ---- logs ----
def test_short_and_junk_rows_do_not_break_parsing():
    sec, v = log_files.parse_log_row("09:18:03,0.0\r\n", 8, "pressure")
    assert sec == 9 * 3600 + 18 * 60 + 3 and all(map(math.isnan, v))
    assert math.isnan(log_files.parse_log_row("16:4:49,53ACK925", 1, "pressure")[1][0])
    assert log_files.parse_log_row("", 8, "temp") is None


def test_over_range_is_not_a_temperature():
    assert math.isnan(log_files.parse_log_row("1:2:3,505.0", 1, "temp")[1][0])


def test_days_are_matched_exactly(tmp_path):
    for n in ("2026-12-1", "2026-12-12", "2026-9-7", "20251119"):
        (tmp_path / f"{n}.txt").write_text("")
    d = log_files.find_log_dates(tmp_path)
    assert d[datetime.date(2026, 12, 1)].endswith("2026-12-1.txt")
    assert d[datetime.date(2026, 9, 7)].endswith("2026-9-7.txt") and len(d) == 3


def test_refresh_reads_only_new_complete_lines(tmp_path):
    p = tmp_path / "2026-1-2.txt"
    p.write_bytes(b"0:0:1,1.0\r\n0:0:2,2.")
    d = log_files.DailyLog(str(p), datetime.date(2026, 1, 2), 1, "temp")
    assert d.refresh() and len(d.t) == 1
    with open(p, "ab") as f:
        f.write(b"5\r\n")
    assert d.refresh() and d.v[:, 0].tolist() == [1.0, 2.5]
    assert not d.refresh()


def test_thin_keeps_spike_and_breaks_at_gap():
    t = np.arange(50000.0) * 15
    t[30000:] += 7200
    y = np.ones(50000)
    y[12345] = 99
    tt, yy = plot_sampling.reduce_plot_points(t, y)
    assert len(tt) < 3000 and np.nanmax(yy) == 99
    assert np.isnan(yy[(tt > t[29999]) & (tt < t[30000])]).all()
    assert np.isnan(yy).sum() == 1 and (np.diff(tt) > 0).all()


def test_thin_never_hides_missing_readings():
    random_generator = np.random.default_rng(3)
    t = np.arange(6000.0) * 15
    y = random_generator.normal(size=6000)
    for a in random_generator.choice(5900, 60, replace=False):
        y[a : a + random_generator.integers(1, 5)] = np.nan
    for bins in (50, 400, 1200):
        tt, yy = plot_sampling.reduce_plot_points(t, y, bins)
        for when in t[np.isnan(y)]:
            k = np.searchsorted(tt, when)
            assert np.isnan(yy[max(k - 1, 0) : k + 2]).any()
        # every line segment joins readings with nothing missing between them
        for a, b in zip(
            *(np.flatnonzero(np.isfinite(yy[:-1]) & np.isfinite(yy[1:])) + d for d in (0, 1))
        ):
            assert not np.isnan(y[(t >= tt[a]) & (t <= tt[b])]).any()


def test_short_gaps_show_at_any_interval():
    t = np.arange(100.0) * 15
    t[50:] += 45  # three missed readings
    assert plot_sampling.find_time_gaps(t).tolist() == [49]
    slow = np.concatenate([np.arange(20.0) * 30, 570 + np.arange(1.0, 20) * 180])
    assert not len(plot_sampling.find_time_gaps(slow))  # a changed interval is not a gap


def test_single_readings_between_gaps_are_still_shown():
    t = np.arange(7.0) * 30
    y = np.array([1, 1, np.nan, 5, np.nan, 2, 2.0])
    assert plot_sampling.isolated_readings(t, y)[1].tolist() == [5]


# ---- recorder ----
class Dev:
    n = 2

    def __init__(self, script):
        self.script = script

    def read(self):
        x = self.script.pop(0) if self.script else [1.0, 2.0]
        if isinstance(x, Exception):
            raise x
        return x, {}

    def close(self):
        pass


def run(recording_worker, until, timeout=5):
    recording_worker.interval = 0.01
    recording_worker.start()
    end = time.time() + timeout
    while not until() and time.time() < end:
        time.sleep(0.01)
    ok = until()
    recording_worker.stop()
    recording_worker.join(5)
    assert ok


def make(tmp_path, connect, folder=None):
    r = recording.MeasurementRecorder(
        "x", connect, str(folder or tmp_path / "log"), 1, True, str(tmp_path / "rescue")
    )
    r.RETRY_S = 0.02
    return r


def rows(folder):
    return [l for p in sorted(folder.glob("*.txt")) for l in p.read_text().splitlines()]


def test_recording_survives_missed_replies_and_unplugging(tmp_path):
    opens = []

    def connect():
        opens.append(1)
        if len(opens) == 2:
            raise OSError("could not open port: FileNotFoundError")
        return Dev(
            [[1.0, 2.0], instruments.NoInstrumentReply("x"), OSError("gone")]
            if len(opens) == 1
            else []
        )

    r = make(tmp_path, connect)
    run(r, lambda: len(opens) >= 3 and r.state == r.RECORDING)
    out = rows(tmp_path / "log")
    assert out[0].endswith(",1.0,2.0") and out[1].endswith(",nan,nan")
    assert out[-1].endswith(",1.0,2.0") and r.state == r.STOPPED


def test_port_reopened_after_repeated_silence(tmp_path):
    opens = []

    def connect():
        opens.append(1)
        return Dev([instruments.NoInstrumentReply("x")] * 3 if len(opens) == 1 else [])

    run(make(tmp_path, connect), lambda: len(opens) == 2)


def test_readings_kept_while_folder_is_unreachable(tmp_path):
    blocker = tmp_path / "log"
    blocker.write_text("a file where the folder should be")
    r = make(tmp_path, lambda: Dev([]))
    r.interval = 0.01
    r.start()
    time.sleep(0.2)
    held = len(r.unsaved)
    blocker.unlink()
    time.sleep(0.2)
    r.stop()
    r.join(5)
    assert held > 2 and not r.unsaved and len(rows(tmp_path / "log")) > held


def test_readings_rescued_if_folder_never_returns(tmp_path):
    (tmp_path / "log").write_text("")
    r = make(tmp_path, lambda: Dev([]))
    run(r, lambda: len(r.unsaved) > 2)
    assert r.rescued and len(rows(tmp_path / "rescue")) > 2


# ---- config ----
def test_first_release_settings_are_upgraded(tmp_path):
    p = tmp_path / "s.json"
    c = configuration.default_settings()
    del c["version"]
    c["channels"]["ls331:0"]["name"] = "331 A"
    c["channels"]["ls331:1"]["name"] = "Cold head"
    c["channels"]["xgs:3"]["show"] = False
    c["instruments"]["xgs"]["port"] = "COM3"
    configuration.save(c, p)
    n = configuration.load(p)
    assert n["channels"]["ls331:0"]["name"] == "Temp 9"
    assert n["channels"]["ls331:1"]["name"] == "Cold head"
    assert n["channels"]["xgs:3"]["show"] and n["instruments"]["xgs"]["port"] == "COM3"


def test_settings_round_trip_and_bad_file(tmp_path):
    p = tmp_path / "s.json"
    c = configuration.default_settings()
    c["channels"]["xgs:0"]["name"] = "Cube 1"
    configuration.save(c, p)
    assert configuration.load(p) == c
    p.write_text("{oops")
    assert configuration.load(p) == configuration.default_settings()
