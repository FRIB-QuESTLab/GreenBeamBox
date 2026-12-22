import hashlib
from types import SimpleNamespace

import pytest

from vacube import updater


def test_version_ordering():
    assert updater.version_tuple("0.2.21") > updater.version_tuple("0.2.20")
    assert updater.version_tuple("0.10.0") > updater.version_tuple("0.9.0")


@pytest.mark.parametrize("version", ["invalid", "0.2", "0.2.21-beta"])
def test_invalid_version(version):
    with pytest.raises(ValueError):
        updater.version_tuple(version)


def test_sha256(tmp_path):
    path = tmp_path / "installer.exe"
    data = b"test installer contents"
    path.write_bytes(data)
    assert updater.sha256_file(path) == hashlib.sha256(data).hexdigest()


def test_active_recording_blocks_update():
    window = SimpleNamespace(active=lambda: [object()])
    assert updater.recording_blocks_update(window)


def test_inactive_recording_allows_update():
    window = SimpleNamespace(active=lambda: [])
    assert not updater.recording_blocks_update(window)


def test_source_execution_is_not_installed(monkeypatch):
    monkeypatch.setattr(updater.sys, "frozen", False, raising=False)
    assert not updater.is_installed()


import io
import json


def fake_release(version, draft=False, prerelease=False):
    name = f"Vacube-Setup-{version}.exe"
    return {
        "tag_name": f"vacube-v{version}",
        "draft": draft,
        "prerelease": prerelease,
        "assets": [
            {"name": name, "browser_download_url": "https://example.com/installer"},
            {"name": name + ".sha256", "browser_download_url": "https://example.com/checksum"},
        ],
    }


def test_release_selection(monkeypatch):
    monkeypatch.setattr(updater, "__version__", "0.2.20")

    incomplete = fake_release("9.0.0")
    incomplete["assets"].pop()

    unrelated = fake_release("8.0.0")
    unrelated["tag_name"] = "v8.0.0"

    releases = [
        fake_release("0.2.19"),
        fake_release("0.2.20"),
        fake_release("0.2.21"),
        fake_release("0.10.0"),
        fake_release("2.0.0", draft=True),
        fake_release("3.0.0", prerelease=True),
        incomplete,
        unrelated,
    ]

    monkeypatch.setattr(
        updater.urllib.request,
        "urlopen",
        lambda *a, **k: io.BytesIO(json.dumps(releases).encode()),
    )

    result = updater.check_for_update()
    assert result["version"] == "0.10.0"


def test_no_new_release(monkeypatch):
    monkeypatch.setattr(updater, "__version__", "0.2.20")
    releases = [fake_release("0.2.19"), fake_release("0.2.20")]

    monkeypatch.setattr(
        updater.urllib.request,
        "urlopen",
        lambda *a, **k: io.BytesIO(json.dumps(releases).encode()),
    )

    assert updater.check_for_update() is None


@pytest.mark.parametrize("valid", [True, False])
def test_download_integrity(monkeypatch, tmp_path, valid):
    data = b"simulated installer"
    expected = hashlib.sha256(data).hexdigest()
    checksum = expected if valid else "0" * 64

    folder = tmp_path / "download"
    folder.mkdir()

    monkeypatch.setattr(
        updater.tempfile, "mkdtemp", lambda **kwargs: str(folder)
    )

    def fake_urlopen(url, **kwargs):
        if url.endswith("checksum"):
            return io.BytesIO(checksum.encode())
        return io.BytesIO(data)

    monkeypatch.setattr(updater.urllib.request, "urlopen", fake_urlopen)

    update = {
        "filename": "Vacube-Setup-0.2.21.exe",
        "installer_url": "https://example.com/installer",
        "checksum_url": "https://example.com/checksum",
    }

    if valid:
        installer, verified_hash = updater.download_update(update)
        assert installer.read_bytes() == data
        assert verified_hash == expected
    else:
        with pytest.raises(ValueError, match="checksum mismatch"):
            updater.download_update(update)
        assert not folder.exists()


def test_release_pagination(monkeypatch):
    monkeypatch.setattr(updater, "__version__", "0.2.20")

    pages = [
        [fake_release("0.2.19") for _ in range(100)],
        [fake_release("0.2.21")],
    ]

    requests = []

    def fake_urlopen(request, **kwargs):
        requests.append(request.full_url)
        return io.BytesIO(json.dumps(pages.pop(0)).encode())

    monkeypatch.setattr(updater.urllib.request, "urlopen", fake_urlopen)

    assert updater.check_for_update()["version"] == "0.2.21"
    assert len(requests) == 2
    assert requests[0].endswith("page=1")
    assert requests[1].endswith("page=2")


@pytest.mark.parametrize("active, closes, should_launch", [
    (True, True, False),
    (False, False, False),
    (False, True, True),
])
def test_installation_guard(monkeypatch, active, closes, should_launch):
    from vacube.interface import update_controller as module

    calls = []

    window = SimpleNamespace(
        active=lambda: [object()] if active else [],
        close=lambda: calls.append("close") or closes,
    )

    controller = SimpleNamespace(
        window=window,
        installer=("installer.exe", "0" * 64),
        busy=lambda: False,
    )

    box = module.QtWidgets.QMessageBox

    monkeypatch.setattr(box, "information", lambda *a: None)
    monkeypatch.setattr(box, "question", lambda *a: box.Yes)

    monkeypatch.setattr(
        module,
        "launch_installer_after_exit",
        lambda *a: calls.append("launch"),
    )

    module.UpdateController.offer_installation(controller)

    assert ("launch" in calls) == should_launch

    if active:
        assert "close" not in calls


@pytest.mark.parametrize("cleanup_fails", [True, False])
def test_interrupted_download(monkeypatch, tmp_path, cleanup_fails):
    folder = tmp_path / "download"
    folder.mkdir()

    monkeypatch.setattr(
        updater.tempfile, "mkdtemp", lambda **kwargs: str(folder)
    )

    def failed_download(*args, **kwargs):
        raise TimeoutError("Download interrupted")

    monkeypatch.setattr(
        updater.urllib.request, "urlopen", failed_download
    )

    if cleanup_fails:
        def failed_cleanup(*args, **kwargs):
            raise PermissionError("File locked")

        monkeypatch.setattr(updater.Path, "unlink", failed_cleanup)

    update = {
        "filename": "installer.exe",
        "installer_url": "https://example.com/installer",
        "checksum_url": "https://example.com/checksum",
    }

    with pytest.raises(TimeoutError, match="Download interrupted"):
        updater.download_update(update)

    assert folder.exists() == cleanup_fails


def test_installer_handoff_command(monkeypatch, tmp_path):
    import subprocess

    installer = tmp_path / "installer.exe"
    installer.write_bytes(b"test")
    expected = updater.sha256_file(installer)

    calls = []

    monkeypatch.setenv("SystemRoot", r"C:\Windows")
    monkeypatch.setattr(
        subprocess, "CREATE_NO_WINDOW", 0, raising=False
    )
    monkeypatch.setattr(
        subprocess, "Popen",
        lambda args, **kwargs: calls.append(args)
    )

    updater.launch_installer_after_exit((installer, expected))

    assert len(calls) == 1

    command = calls[0][-1]

    assert "Get-Process -Name Vacube" in command
    assert "Get-FileHash" in command
    assert expected in command
    assert "installation.log" in command
    assert "-Wait -PassThru" in command
    assert "$process.ExitCode -eq 0" in command
    assert "Remove-Item" in command
    assert "catch" in command
    assert command.index("Get-FileHash") < command.index("Start-Process")
    assert command.index("$process.ExitCode -eq 0") < command.index("Remove-Item")


@pytest.mark.parametrize("checksum", ["invalid", "0" * 63])
def test_handoff_rejects_invalid_checksum(tmp_path, checksum):
    installer = tmp_path / "installer.exe"
    installer.write_bytes(b"test")

    with pytest.raises(ValueError, match="Invalid installer checksum"):
        updater.launch_installer_after_exit((installer, checksum))


@pytest.mark.parametrize("known_size", [True, False])
def test_download_progress(monkeypatch, tmp_path, known_size):
    data = b"x" * (2 * 1024 * 1024 + 100)
    checksum = hashlib.sha256(data).hexdigest()
    folder = tmp_path / "download"
    folder.mkdir()

    monkeypatch.setattr(
        updater.tempfile, "mkdtemp",
        lambda **kwargs: str(folder)
    )

    def fake_urlopen(url, **kwargs):
        if url.endswith("checksum"):
            return io.BytesIO(checksum.encode())

        response = io.BytesIO(data)
        response.headers = (
            {"Content-Length": str(len(data))}
            if known_size else {}
        )
        return response

    monkeypatch.setattr(
        updater.urllib.request, "urlopen", fake_urlopen
    )

    events = []

    update = {
        "filename": "installer.exe",
        "installer_url": "https://example.com/installer",
        "checksum_url": "https://example.com/checksum",
    }

    installer, verified = updater.download_update(
        update, lambda *args: events.append(args)
    )

    total = len(data) if known_size else 0

    assert events == [
        (1048576, total, "downloading"),
        (2097152, total, "downloading"),
        (len(data), total, "downloading"),
        (len(data), total, "verifying"),
    ]

    assert verified == checksum
    assert installer.read_bytes() == data
