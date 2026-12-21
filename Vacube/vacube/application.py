"""Start-up, demo data and crash logging."""

import datetime
import logging
import logging.handlers
import os
import random
import sys
import time

from PySide6 import QtGui, QtWidgets

from vacube import configuration
from vacube.data import log_files
from vacube.instruments import SimulatedInstrument


def make_demo(root):
    """Two days of simulated logs, so there is something to look at."""
    now = datetime.datetime.now().replace(microsecond=0)
    start = datetime.datetime.combine(now.date() - datetime.timedelta(days=1), datetime.time())
    random.seed(1)
    for instrument_id, step in (("lakeshore", 30), ("ls331", 30), ("xgs", 60)):
        folder = root / configuration.SOURCES[instrument_id].subdir
        folder.mkdir(parents=True, exist_ok=True)
        for old in folder.glob("*.txt"):
            old.unlink()
        simulator = SimulatedInstrument(instrument_id)
        days = {}
        timestamp = start
        while timestamp < now:
            values = simulator.read(timestamp.timestamp())[0]
            days.setdefault(log_files.daily_filename(timestamp), []).append(
                f"{timestamp:%H:%M:%S}," + ",".join(map(str, values)) + "\n"
            )
            timestamp += datetime.timedelta(seconds=step)
        for name, lines in days.items():
            (folder / name).write_text("".join(lines))


def main(argv=None):
    argv = sys.argv if argv is None else argv
    demo = "--demo" in argv
    handler = logging.handlers.RotatingFileHandler(
        configuration.application_data_folder() / "app.log",
        maxBytes=1_000_000,
        backupCount=2,
        encoding="utf-8",
    )
    logging.basicConfig(
        level=logging.INFO,
        handlers=[handler],
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    for noisy in ("matplotlib", "fontTools", "PIL"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    sys.excepthook = lambda *e: logging.critical("unhandled error", exc_info=e)

    if "--self-test" in argv:
        from vacube.exports.plot_export import self_test

        self_test(configuration.application_data_folder())
        return 0

    app = QtWidgets.QApplication(argv)
    app.setStyle("Fusion")
    from vacube.interface.theme import font_family
    font = QtGui.QFont(font_family())
    font.setPixelSize(12)
    app.setFont(font)
    icon = os.path.join(
        getattr(sys, "_MEIPASS", os.path.dirname(os.path.dirname(__file__))), "assets", "vacube.ico"
    )
    app.setWindowIcon(QtGui.QIcon(icon))
    from vacube.interface.startup import StartupSplash
    splash = StartupSplash()
    splash.reveal()
    from vacube.interface.main_window import MainWindow
    if demo:
        settings_data = configuration.default_settings()
        settings_data["view_only"] = False  # Demo records only simulated readings.
        root = configuration.application_data_folder() / "demo"
        make_demo(root)
        settings_data["log_root"] = str(root)
        for s in settings_data["instruments"].values():
            s["interval"] = 2
        win = MainWindow(settings_data, demo=True, save=lambda c: None)
    else:
        settings_data = configuration.load()
        win = MainWindow(settings_data)
    splash.travel()
    splash.finish(win)
    if demo:
        win.record_all()
    else:
        win.start_if_requested()

        from vacube.updater import is_installed

        if is_installed():
            from vacube.interface.update_controller import UpdateController

            win.update_controller = UpdateController(win)
            win.update_controller.start()

    return app.exec()
