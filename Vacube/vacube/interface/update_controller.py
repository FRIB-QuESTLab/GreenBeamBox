"""Coordinate update notifications and downloads."""

from PySide6 import QtCore, QtWidgets

from vacube.updater import (
    UpdateChecker,
    UpdateDownloader,
    recording_blocks_update,
    launch_installer_after_exit,
)


class UpdateController(QtCore.QObject):

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.checker = None
        self.downloader = None
        self.installer = None
        self.splash = None

    def start(self):
        self.checker = UpdateChecker(self)
        self.checker.available.connect(self.offer_update)
        self.checker.start()

    def busy(self):
        return any(
            worker is not None and worker.isRunning()
            for worker in (self.checker, self.downloader)
        )

    def offer_update(self, update):
        if recording_blocks_update(self.window):
            return

        answer = QtWidgets.QMessageBox.question(
            self.window,
            "Vacube update available",
            f"Vacube {update['version']} is available.\n"
            "Download the update?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )

        if answer != QtWidgets.QMessageBox.Yes:
            return

        if recording_blocks_update(self.window):
            return

        from vacube.interface.startup import StartupSplash

        self.splash = StartupSplash()
        self.splash.set_progress(
            0.0, f"Downloading Vacube {update['version']}..."
        )
        self.splash.show()

        self.downloader = UpdateDownloader(update, self)
        self.downloader.progress.connect(self.update_progress)
        self.downloader.ready.connect(self.download_ready)
        self.downloader.failed.connect(self.download_failed)
        self.downloader.finished.connect(self.offer_installation)
        self.downloader.start()

    def update_progress(self, received, total, stage):
        if self.splash is None:
            return

        if stage == "verifying":
            self.splash.set_progress(0.99, "Verifying installer...")
        elif total > 0:
            fraction = min(received / total, 1.0)
            self.splash.set_progress(
                fraction * 0.99,
                f"Downloading update... {fraction:.0%}"
            )
        else:
            self.splash.set_progress(
                0.0,
                f"Downloading update... {received / 1048576:.1f} MB"
            )

    def dismiss_splash(self):
        splash = getattr(self, "splash", None)
        if splash is not None:
            splash.dismiss()
            splash.deleteLater()
            self.splash = None

    def download_ready(self, installer):
        self.installer = installer
        if self.splash is not None:
            self.splash.set_progress(1.0, "Installer verified")
            self.splash.repaint()

    def offer_installation(self):
        if getattr(self, "splash", None) is not None:
            self.dismiss_splash()
        if self.installer is None:
            return
        if recording_blocks_update(self.window):
            QtWidgets.QMessageBox.information(
                self.window,
                "Installation deferred",
                "Recording is active. No update will be installed.",
            )
            return

        answer = QtWidgets.QMessageBox.question(
            self.window,
            "Install Vacube update",
            "The update has been verified. Close Vacube and install?",
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No,
            QtWidgets.QMessageBox.No,
        )

        if answer != QtWidgets.QMessageBox.Yes:
            return

        if recording_blocks_update(self.window) or self.busy():
            return

        if not self.window.close():
            return

        try:
            launch_installer_after_exit(self.installer)
        except Exception as exc:
            QtWidgets.QMessageBox.warning(
                self.window, "Installation failed", str(exc)
            )
            return


    def download_failed(self, message):
        self.dismiss_splash()
        QtWidgets.QMessageBox.warning(
            self.window,
            "Update failed",
            message,
        )