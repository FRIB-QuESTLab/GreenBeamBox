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

        self.downloader = UpdateDownloader(update, self)
        self.downloader.ready.connect(self.download_ready)
        self.downloader.failed.connect(self.download_failed)
        self.downloader.finished.connect(self.offer_installation)
        self.downloader.start()

    def download_ready(self, installer):
        self.installer = installer

    def offer_installation(self):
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
        QtWidgets.QMessageBox.warning(
            self.window,
            "Update failed",
            message,
        )