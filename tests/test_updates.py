"""Actualizaciones: versiones, respuesta de GitHub y script de sustitución."""

import sys
import time
from pathlib import Path

import pytest

from anotador import __version__
from anotador.core.updates import (ASSET_NAME, LEGACY_ASSET_NAME, LINUX_ASSET_NAME, is_newer,
                                   linux_relaunch_environment, looks_like_exe, relaunch_command,
                                   replace_appimage,
                                   parse_release, parse_version, updater_environment,
                                   updater_script)


def test_parse_version():
    assert parse_version("v1.10.2") == (1, 10, 2)
    assert parse_version("2.0") == (2, 0)
    with pytest.raises(ValueError):
        parse_version("sin números")


@pytest.mark.parametrize("candidate, current, newer", [
    ("1.0.1", "1.0.0", True),
    ("1.10.0", "1.9.0", True),   # se compara como número, no como texto
    ("v2.0.0", "1.9.9", True),
    ("1.0.0", "1.0.0", False),
    ("1.0", "1.0.0", False),     # 1.0 es lo mismo que 1.0.0
    ("0.9.0", "1.0.0", False),
])
def test_is_newer(candidate, current, newer):
    assert is_newer(candidate, current) is newer


def test_current_version_is_valid():
    assert parse_version(__version__)


RELEASE = {
    "tag_name": "v1.2.0",
    "body": "## Novedades\n- Imprimir",
    "html_url": "https://github.com/x/y/releases/tag/v1.2.0",
    "assets": [
        {"name": "fuentes.tar.gz", "browser_download_url": "https://x/fuentes.tar.gz",
         "size": 10},
        {"name": "AnotadorPDF-1.0.0-windows.zip",  # formato antiguo (carpeta): se ignora
         "browser_download_url": "https://x/AnotadorPDF-1.0.0-windows.zip", "size": 9},
        {"name": "AnotadorPDF.exe",  # copia para las versiones antiguas
         "browser_download_url": "https://x/AnotadorPDF.exe", "size": 5000},
        {"name": "Anotop.at.exe",
         "browser_download_url": "https://x/Anotop.at.exe", "size": 5000},
    ],
}


def test_parse_release_picks_windows_exe():
    release = parse_release(RELEASE)
    assert release.version == "1.2.0"
    assert release.download_url == "https://x/Anotop.at.exe"
    assert release.size == 5000
    assert "Imprimir" in release.notes
    assert ASSET_NAME == "Anotop.at.exe"  # tools/build_exe.py y release.yml usan este nombre


def test_release_with_only_the_old_name_still_works():
    data = {"tag_name": "v1.1.0", "assets": [
        {"name": LEGACY_ASSET_NAME, "browser_download_url": "https://x/viejo.exe", "size": 7}]}
    assert parse_release(data).download_url == "https://x/viejo.exe"


def test_release_publishes_the_old_name_for_old_versions():
    # Las versiones hasta la 1.1.0 solo buscan AnotadorPDF.exe: release.yml debe subirlo.
    workflow = (Path(__file__).parent.parent / ".github/workflows/release.yml").read_text(
        encoding="utf-8")
    assert LEGACY_ASSET_NAME == "AnotadorPDF.exe"
    assert f"dist/{ASSET_NAME}" in workflow and f"dist/{LEGACY_ASSET_NAME}" in workflow


def test_release_without_exe():
    release = parse_release({"tag_name": "v1.3.0", "assets": []})
    assert release.download_url is None and release.notes == ""


def test_updater_script_only_touches_the_exe():
    script = updater_script(r"C:\Users\ana\Desktop\Anotador.exe",
                            r"C:\Temp\upd\AnotadorPDF.exe", pids=[1234, 99])
    assert "Wait-Process -Id 1234,99" in script
    assert r"$exe = 'C:\Users\ana\Desktop\Anotador.exe'" in script  # respeta el nombre
    # Solo se aparta el .exe, nunca la carpeta donde está (aquí, el Escritorio).
    assert script.count("Move-Item -LiteralPath $exe ") == 1
    assert "Desktop'" not in script and "Split-Path $exe" not in script
    assert "[System.Diagnostics.Process]::Start($exe)" in script


def test_updater_script_quotes_paths():
    script = updater_script(r"C:\Users\O'Brien\Anotador [PDF]\AnotadorPDF.exe",
                            r"C:\Temp\nuevo.exe", pids=[1])
    assert r"$exe = 'C:\Users\O''Brien\Anotador [PDF]\AnotadorPDF.exe'" in script
    assert "if ($false)" in updater_script("C:\a.exe", "C:\b.exe", pids=[1], relaunch=False)


def test_looks_like_exe(tmp_path):
    exe = tmp_path / "a.exe"
    exe.write_bytes(b"MZ" + b"\0" * 98)
    assert looks_like_exe(exe)
    assert looks_like_exe(exe, expected_size=100)
    assert not looks_like_exe(exe, expected_size=200)  # descarga cortada
    html = tmp_path / "b.exe"
    html.write_bytes(b"<html>error</html>")
    assert not looks_like_exe(html)
    assert not looks_like_exe(tmp_path / "no-existe.exe")


def test_updater_environment_drops_pyinstaller_variables():
    # Lo que hereda el script de una app «onefile»: con esto, el .exe que vuelve a
    # abrir se cree parte de la app ya cerrada y no arranca.
    env = updater_environment({"PATH": "C:/Windows", "_PYI_ARCHIVE_FILE": "C:/x.exe",
                               "_PYI_APPLICATION_HOME_DIR": "C:/Temp/_MEI123",
                               "_PYI_PARENT_PROCESS_LEVEL": "1", "_MEIPASS2": "C:/Temp/_MEI"})
    assert env == {"PATH": "C:/Windows", "PYINSTALLER_RESET_ENVIRONMENT": "1"}


def test_updater_script_clears_pyinstaller_variables_before_relaunch():
    script = updater_script(r"C:\a.exe", r"C:\b.exe", pids=[1])
    clear = script.index("_PYI_*")
    assert script.index("$env:PYINSTALLER_RESET_ENVIRONMENT = '1'") > clear
    assert script.index("[System.Diagnostics.Process]::Start($exe)") > clear


def test_updater_script_signals_that_it_started_before_waiting():
    script = updater_script(r"C:\a.exe", r"C:\b.exe", pids=[1], started=r"C:\Temp\upd\iniciado")
    mark = script.index(r"New-Item -ItemType File -Force -Path 'C:\Temp\upd\iniciado'")
    assert mark < script.index("Wait-Process")  # antes de esperar a que se cierre la app
    assert "New-Item" not in updater_script(r"C:\a.exe", r"C:\b.exe", pids=[1])


@pytest.mark.skipif(sys.platform != "win32", reason="el actualizador es de Windows")
def test_launch_updater_really_runs_the_script(tmp_path):
    # Lanza PowerShell igual que al actualizar. Con DETACHED_PROCESS (hasta la 1.2.2)
    # PowerShell se cerraba sin ejecutar nada y la app nunca se actualizaba.
    from anotador.ui.update_dialog import launch_updater

    done = tmp_path / "hecho.txt"
    script = tmp_path / "prueba.ps1"
    script.write_text(f"Set-Content -LiteralPath '{done}' -Value 'ok'", encoding="utf-8-sig")
    launch_updater(script)
    deadline = time.monotonic() + 30
    while not done.exists() and time.monotonic() < deadline:
        time.sleep(0.1)
    assert done.exists(), "el script de actualización no llegó a ejecutarse"


# ---- Linux (AppImage)

def test_parse_release_picks_the_file_for_each_system():
    data = dict(RELEASE, assets=RELEASE["assets"] + [
        {"name": "Anotop.at-x86_64.AppImage",
         "browser_download_url": "https://x/Anotop.at-x86_64.AppImage", "size": 7000}])
    assert parse_release(data, platform="win32").download_url == "https://x/Anotop.at.exe"
    linux = parse_release(data, platform="linux")
    assert linux.download_url == "https://x/Anotop.at-x86_64.AppImage"
    assert linux.size == 7000
    # Una versión sin AppImage no ofrece en Linux el .exe de Windows.
    assert parse_release(RELEASE, platform="linux").download_url is None


def test_looks_like_exe_checks_the_format_of_each_system(tmp_path):
    elf = tmp_path / "Anotop.at-x86_64.AppImage"
    elf.write_bytes(b"\x7fELF" + b"\0" * 96)
    exe = tmp_path / "Anotop.at.exe"
    exe.write_bytes(b"MZ" + b"\0" * 98)
    assert looks_like_exe(elf, 100, platform="linux")
    assert not looks_like_exe(exe, platform="linux")
    assert looks_like_exe(exe, platform="win32")
    assert not looks_like_exe(elf, platform="win32")


def test_replace_appimage_keeps_name_and_makes_it_executable(tmp_path):
    current = tmp_path / "MiAnotop.AppImage"
    current.write_bytes(b"viejo")
    new = tmp_path / "descarga" / LINUX_ASSET_NAME
    new.parent.mkdir()
    new.write_bytes(b"nuevo")
    replace_appimage(current, new)
    assert current.read_bytes() == b"nuevo"
    assert not current.with_name(current.name + ".nuevo").exists()
    if sys.platform != "win32":
        assert current.stat().st_mode & 0o111


def test_replace_appimage_failing_leaves_the_current_one(tmp_path):
    current = tmp_path / "Anotop.AppImage"
    current.write_bytes(b"viejo")
    with pytest.raises(OSError):
        replace_appimage(current, tmp_path / "no-existe")
    assert current.read_bytes() == b"viejo"
    assert list(tmp_path.iterdir()) == [current]


def test_relaunch_command_waits_for_the_app():
    command = relaunch_command("/home/ana/Apps/Anotop.at.AppImage", 1234)
    assert command[:2] == ["/bin/sh", "-c"]
    assert command[-2:] == ["1234", "/home/ana/Apps/Anotop.at.AppImage"]  # sin comillas que escapar


def test_linux_relaunch_environment_restores_the_original():
    env = linux_relaunch_environment({
        "HOME": "/home/ana", "APPIMAGE": "/a.AppImage", "APPDIR": "/tmp/.mount_x",
        "LD_LIBRARY_PATH": "/tmp/.mount_x/usr/bin/_internal", "LD_LIBRARY_PATH_ORIG": "/opt/lib",
        "_PYI_APPLICATION_HOME_DIR": "/tmp/.mount_x"})
    assert env["HOME"] == "/home/ana"
    assert env["LD_LIBRARY_PATH"] == "/opt/lib"
    assert not {"APPIMAGE", "APPDIR", "LD_LIBRARY_PATH_ORIG", "_PYI_APPLICATION_HOME_DIR"} & set(env)
    assert "LD_LIBRARY_PATH" not in linux_relaunch_environment({"LD_LIBRARY_PATH": "/x"})
