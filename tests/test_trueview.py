"""Installer acquisition is tested without distributing or running any installer."""
import io
import zipfile

import pytest

from system_core import trueview as tv


class Response(io.BytesIO):
    status = 200

    def __init__(self, data):
        super().__init__(data)
        self.headers = {"Content-Length": str(len(data))}


class Source:
    def __init__(self):
        self.data = [b"MZ" + bytes(64), b"7z\xbc\xaf\x27\x1c" + bytes(64)]

    def open(self, url, timeout):
        assert url in (tv.BASE + tv.FILES[0], tv.BASE + tv.FILES[1])
        return Response(self.data[tv.FILES.index(url.split("/")[-1])])


@pytest.fixture
def source(monkeypatch):
    source = Source()
    monkeypatch.setattr(tv.urllib.request, "build_opener", lambda *_: source)
    monkeypatch.setattr(tv, "verify_publisher", lambda exe: None)
    return source


def test_destination(tmp_path):
    root = tmp_path / "Image Tools"
    assert tv.destination(root, "") == tmp_path / "Autodesk DWG TrueView 2025"
    assert tv.destination(root, "  ") == tmp_path / "Autodesk DWG TrueView 2025"
    assert tv.destination(root, '"Моя папка"') == root / "Моя папка"


def test_desktop_runtime_needs_matching_core_and_desktop(tmp_path):
    (tmp_path / "dotnet.exe").touch()
    for version in ("8.0.9", "8.0.34", "8.0.99", "10.0.1", "8.0.100-preview"):
        shared = tmp_path / "shared"
        desktop = shared / "Microsoft.WindowsDesktop.App" / version
        desktop.mkdir(parents=True)
        (desktop / "PresentationFramework.dll").touch()
        if version != "8.0.99":
            core = shared / "Microsoft.NETCore.App" / version
            core.mkdir(parents=True)
            (core / "coreclr.dll").touch()
    assert tv.desktop_version(tmp_path) == "8.0.34"
    assert tv.desktop_version(tmp_path / "absent") == ""


def test_pair(tmp_path, source):
    dest = tmp_path / "Папка комплекта"
    updates = []
    files = tv.download(dest, progress=lambda *values: updates.append(values))
    assert [f.read_bytes() for f in files] == source.data
    assert updates[-1] == (2, len(source.data[1]), len(source.data[1]))
    with pytest.raises(FileExistsError):
        tv.download(dest)


@pytest.mark.parametrize("index", [0, 1])
def test_invalid_response(tmp_path, source, index):
    source.data[index] = b"<html>Access denied</html>"
    with pytest.raises(tv.DownloadError):
        tv.download(tmp_path)
    assert not list(tmp_path.iterdir())


def test_bad_signature(tmp_path, source, monkeypatch):
    def reject(_):
        raise tv.DownloadError("signature")
    monkeypatch.setattr(tv, "verify_publisher", reject)
    with pytest.raises(tv.DownloadError, match="signature"):
        tv.download(tmp_path)
    assert not list(tmp_path.iterdir())


def test_cancel(tmp_path, source):
    cancel = tmp_path / "stop"
    with pytest.raises(InterruptedError):
        tv.download(tmp_path, cancel, lambda *_: cancel.touch())
    assert list(tmp_path.iterdir()) == [cancel]


def test_local_zip(tmp_path):
    archive = tmp_path / "свой.zip"
    folder = tmp_path / "result"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("../other.bat", b"unused")
        z.writestr("DeleteTurbo/DeleteTurbo.bat", b"unused")
        z.writestr("DWGTrueView.exe", b"MZ" + bytes(64))
    result = tv.unpack(archive, folder)
    assert list(folder.iterdir()) == result == [folder / "DWGTrueView.exe"]
    assert not (tmp_path / "other.bat").exists()
    with pytest.raises(FileExistsError):
        tv.unpack(archive, folder)


def test_no_launcher(tmp_path):
    archive = tmp_path / "foreign.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr("folder/DWGTrueView.exe", b"MZ" + bytes(64))
    with pytest.raises(tv.DownloadError):
        tv.unpack(archive, tmp_path / "result")


@pytest.mark.parametrize("target", ["http://dl.autodesk.com/file", "https://autodesk.com.example.org/name"])
def test_redirect(target):
    with pytest.raises(tv.DownloadError):
        tv.AutodeskRedirect().redirect_request(None, None, 302, "", {}, target)
