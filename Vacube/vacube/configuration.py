"""Settings, stored as JSON so nothing has to be edited in the code."""

import copy
import json
import os
import sys
import tempfile
from pathlib import Path

LOG_ROOT = str(Path.home() / "VacubeData")
XGS_NAMES = ["AUX1", "AUX2", "AUX3", "AUX4", "CNV1", "CNV2", "CNV3", "CNV4"]


class InstrumentDefinition:
    """One instrument's log folder. `recordable` ones also have a serial driver."""

    def __init__(
        self,
        instrument_id,
        label,
        kind,
        unit,
        subdir,
        names,
        recordable=False,
        port="",
        interval=60,
    ):
        self.instrument_id = instrument_id
        self.label = label
        self.kind = kind
        self.unit = unit
        self.subdir = subdir
        self.names = names
        self.recordable = recordable
        self.port = port
        self.interval = interval

    @property
    def n(self):
        return len(self.names)


# Add an instrument here to define its channels and log folder. Keep the
# existing IDs and subdirectories stable so old settings and logs still work.
INSTRUMENT_DEFINITIONS = [
    InstrumentDefinition(
        "lakeshore",
        "Lake Shore 218",
        "temp",
        "K",
        "lakeshore_218",
        [f"Temp {i}" for i in range(1, 9)],
        recordable=True,
        port="",
        interval=30,
    ),
    # Holds the two temperatures that do not fit on the 218. Port not known yet.
    InstrumentDefinition(
        "ls331",
        "Lake Shore 331",
        "temp",
        "K",
        "lakeshore_331",
        ["Temp 9", "Temp 10"],
        recordable=True,
        interval=30,
    ),
    InstrumentDefinition(
        "xgs",
        "Agilent XGS-600",
        "pressure",
        "Torr",
        "agilent_xgs_600",
        XGS_NAMES,
        recordable=True,
        port="",
        interval=60,
    ),
    # Old logs only: listed when the dates on screen contain data from them.
    InstrumentDefinition("mks902b", "MKS 902B", "pressure", "Torr", "mks_902b", ["MKS 902B"]),
    InstrumentDefinition("mks925", "MKS 925", "pressure", "Torr", "mks_925", ["MKS 925"]),
]
SOURCES = {instrument.instrument_id: instrument for instrument in INSTRUMENT_DEFINITIONS}


def application_data_folder():
    base = os.environ.get("VACUBE_HOME") or os.environ.get("GREENBEAM_HOME")
    if base:
        p = Path(base)
    elif sys.platform == "win32":
        p = Path(os.environ.get("APPDATA", Path.home())) / "Vacube"
    else:
        p = Path.home() / ".vacube-monitor"
    p.mkdir(parents=True, exist_ok=True)
    return p


def default_settings():
    channels = {}
    for instrument in SOURCES.values():
        for index, name in enumerate(instrument.names):
            channels[f"{instrument.instrument_id}:{index}"] = {
                "name": name,
                "group": "",
                "show": True,
                "ymin": None,
                "ymax": None,
            }
    return {
        "version": 2,
        "log_root": LOG_ROOT,
        "confirmed_log_root": "",
        "instruments": {
            s.instrument_id: {"port": s.port, "interval": s.interval}
            for s in SOURCES.values()
            if s.recordable
        },
        "channels": channels,
        "theme": "dark",
        "view": "split",  # temp, pressure or split
        "view_only": True,
        "start_on_open": False,
        # Limits for the "all channels" plots and for each panel as a whole.
        "limits": {
            k: {"ymin": None, "ymax": None}
            for k in ("temp", "pressure", "temp_all", "pressure_all")
        },
    }


def _upgrade(saved):
    """Bring settings saved by the first release up to date."""
    if saved.get("version", 1) < 2:
        channels = saved.get("channels", {})
        for key, old in (("ls331:0", "331 A"), ("ls331:1", "331 B")):
            if channels.get(key, {}).get("name") == old:
                del channels[key]["name"]
        for i in (3, 5, 6, 7):  # used to be hidden by default
            channels.get(f"xgs:{i}", {}).pop("show", None)
        saved["version"] = 2
    return saved


def _merge(base, saved):
    for k, v in saved.items():
        if k not in base:
            continue
        if isinstance(base[k], dict) and isinstance(v, dict):
            _merge(base[k], v)
        elif not isinstance(base[k], dict):
            base[k] = v
    return base


def load(path=None):
    path = Path(path or application_data_folder() / "settings.json")
    settings_data = default_settings()
    try:
        return _merge(settings_data, _upgrade(json.loads(path.read_text("utf-8"))))
    except FileNotFoundError:
        return settings_data
    except (ValueError, OSError, AttributeError):
        try:  # keep the unreadable file for inspection
            path.replace(path.with_suffix(".broken.json"))
        except OSError:
            pass
        return default_settings()


def save(settings_data, path=None):
    path = Path(path or application_data_folder() / "settings.json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(copy.deepcopy(settings_data), indent=2), "utf-8")
    tmp.replace(path)


def folder(settings_data, instrument_id):
    return os.path.join(settings_data["log_root"], SOURCES[instrument_id].subdir)


def recording_folder_problem(settings_data, instrument_id):
    """Require an explicitly confirmed absolute destination before acquisition."""
    root = settings_data.get("log_root", "")
    if not root or root != settings_data.get("confirmed_log_root"):
        return "Confirm the recording folder in Settings first."
    path = Path(root)
    if not path.is_absolute() or not path.is_dir():
        return f"Recording folder is unavailable: {root}"
    try:
        target = Path(folder(settings_data, instrument_id))
        target.mkdir(exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=target):
            pass
    except OSError as exc:
        return f"Cannot write to {target}: {exc}"
    return ""
