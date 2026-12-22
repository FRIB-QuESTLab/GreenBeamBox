"""Check for Vacube releases and verify installer integrity."""

import hashlib
import json
import re
import urllib.request
import tempfile
import os
import sys
import logging
from PySide6 import QtCore
from pathlib import Path
from vacube import __version__


REPOSITORY = "FRIB-QuESTLab/GreenBeamBox"
RELEASES_URL = (
    f"https://api.github.com/repos/{REPOSITORY}/releases"
)


def version_tuple(version):
    """Convert a stable version string into comparable integers."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError(f"Invalid version: {version}")

    return tuple(map(int, version.split(".")))


def check_for_update():
    """Find the newest published stable Vacube installer."""
    releases = []
    page = 1

    while True:
        request = urllib.request.Request(
            f"{RELEASES_URL}?per_page=100&page={page}",
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": f"Vacube/{__version__}",
            },
        )

        with urllib.request.urlopen(request, timeout=10) as response:
            batch = json.load(response)

        releases.extend(batch)

        if len(batch) < 100:
            break

        page += 1

    candidates = []

    for release in releases:
        if release["draft"] or release["prerelease"]:
            continue

        tag = release["tag_name"]

        if not re.fullmatch(r"vacube-v\d+\.\d+\.\d+", tag):
            continue

        version = tag.removeprefix("vacube-v")

        if version_tuple(version) <= version_tuple(__version__):
            continue

        assets = {
            asset["name"]: asset
            for asset in release["assets"]
        }

        installer = f"Vacube-Setup-{version}.exe"
        checksum = installer + ".sha256"

        if installer not in assets or checksum not in assets:
            continue

        candidates.append({
            "version": version,
            "installer_url": assets[installer]["browser_download_url"],
            "checksum_url": assets[checksum]["browser_download_url"],
            "filename": installer,
        })

    return max(
        candidates,
        key=lambda item: version_tuple(item["version"]),
        default=None,
    )


def sha256_file(path):
    """Calculate a file's SHA-256 checksum."""
    digest = hashlib.sha256()

    with open(path, "rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()


def recording_blocks_update(window):
    """Never permit installation while recording threads exist."""
    return bool(window.active())
def download_update(update, progress=None):
    """Download an installer and verify its SHA-256 checksum."""

    folder = Path(tempfile.mkdtemp(prefix="Vacube-update-"))
    installer = folder / update["filename"]

    try:
        with urllib.request.urlopen(
            update["checksum_url"], timeout=30
        ) as response:
            expected = response.read(4096).decode("ascii").split()[0].lower()

        if not re.fullmatch(r"[0-9a-f]{64}", expected):
            raise ValueError("Invalid SHA-256 checksum.")

        with urllib.request.urlopen(
            update["installer_url"], timeout=60
        ) as response:
            total = int(response.headers.get("Content-Length", 0)) if hasattr(response, "headers") else 0
            received = 0

            with installer.open("wb") as file:
                while chunk := response.read(1024 * 1024):
                    file.write(chunk)
                    received += len(chunk)

                    if progress is not None:
                        progress(received, total, "downloading")

        if progress is not None:
            progress(received, total, "verifying")

        if sha256_file(installer) != expected:
            raise ValueError("Installer checksum mismatch.")

        return installer, expected

    except Exception:
        try:
            installer.unlink(missing_ok=True)
            folder.rmdir()
        except OSError:
            logging.getLogger(__name__).exception(
                "Failed to clean up incomplete update"
            )
        raise
def is_installed():
    """Only enable updates for the standard Windows installation."""

    if sys.platform != "win32":
        return False

    if not getattr(sys, "frozen", False):
        return False

    local = os.environ.get("LOCALAPPDATA")

    if not local:
        return False

    expected = Path(local) / "Programs" / "Vacube"
    executable = Path(sys.executable).resolve()

    return (
        executable == (expected / "Vacube.exe").resolve()
        and (expected / "Uninstall.exe").is_file()
    )
class UpdateChecker(QtCore.QThread):
    """Check for updates without blocking the GUI."""

    available = QtCore.Signal(object)

    def run(self):
        try:
            update = check_for_update()

            if update is not None:
                self.available.emit(update)

        except Exception:
            logging.getLogger(__name__).exception(
                "Update check failed"
            )
class UpdateDownloader(QtCore.QThread):
    """Download and verify an installer without freezing the GUI."""

    progress = QtCore.Signal(object, object, str)
    ready = QtCore.Signal(object)
    failed = QtCore.Signal(str)

    def __init__(self, update, parent=None):
        super().__init__(parent)
        self.update = update

    def run(self):
        try:
            installer = download_update(self.update, self.progress.emit)
            self.ready.emit(installer)

        except Exception as exc:
            logging.getLogger(__name__).exception(
                "Update download failed"
            )
            self.failed.emit(str(exc))


def launch_installer_after_exit(download):
    """Wait for Vacube processes to exit before opening the installer."""
    import subprocess

    installer, expected = download
    installer = Path(installer).resolve(strict=True)
    if not re.fullmatch(r'[0-9a-f]{64}', expected):
        raise ValueError('Invalid installer checksum.')
    escaped = str(installer).replace("'", "''")

    log_path = installer.parent / "installation.log"
    log_escaped = str(log_path).replace("'", "''")

    command = (
        "$ErrorActionPreference = 'Stop'; "
        f"$log = '{log_escaped}'; "
        "try { "
        "Add-Content -LiteralPath $log -Value 'Waiting for Vacube to exit'; "
        "$deadline = (Get-Date).AddSeconds(60); "
        "while (Get-Process -Name Vacube -ErrorAction SilentlyContinue) { "
        "if ((Get-Date) -gt $deadline) { throw 'Shutdown timed out' }; "
        "Start-Sleep -Milliseconds 500 }; "
        f"$actual = (Get-FileHash -LiteralPath '{escaped}' -Algorithm SHA256).Hash; "
        f"if ($actual -ne '{expected}') {{ throw 'Checksum mismatch' }}; "
        "Add-Content -LiteralPath $log -Value 'Checksum verified'; "
        f"$process = Start-Process -FilePath '{escaped}' -Wait -PassThru; "
        "Add-Content -LiteralPath $log -Value ('Installer exit code: ' + $process.ExitCode); "
        "if ($process.ExitCode -eq 0) { "
        f"Remove-Item -LiteralPath '{escaped}' -Force; "
        "Add-Content -LiteralPath $log -Value 'Installer cleaned up'; "
        "} else { throw 'Installer did not complete successfully' }; "
        "} catch { "
        "Add-Content -LiteralPath $log -Value $_.Exception.Message; "
        "exit 1 "
        "}"
    )

    subprocess.Popen(
        [
            str(Path(os.environ["SystemRoot"]) / "System32"
                / "WindowsPowerShell" / "v1.0" / "powershell.exe"),
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            command,
        ],
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
