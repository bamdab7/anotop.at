"""Crea la versión para Linux de Anotop.at: un AppImage.

Uso (en Linux, desde la carpeta del proyecto, con el entorno ya instalado):
    .venv/bin/python tools/build_appimage.py

Resultado: dist/Anotop.at-x86_64.AppImage, un único archivo que funciona en casi
cualquier Linux de 64 bits (Ubuntu, Debian, Fedora, Arch, Mint…) sin instalar
nada. Es lo que se sube a las Releases de GitHub y lo que descarga la app al
actualizarse en Linux.

Cómo se hace:
1. PyInstaller junta la app, Python y las bibliotecas en una carpeta («onedir»:
   arranca más rápido que un solo archivo, y el AppImage ya lo empaqueta).
2. Se monta la carpeta AppDir que pide el formato AppImage: el programa, el
   lanzador ``AppRun``, la entrada del menú (.desktop) y el icono.
3. ``appimagetool`` lo comprime todo en un único archivo ejecutable. Si no está
   instalado, se descarga (es otro AppImage).

No se puede crear desde Windows: PyInstaller solo empaqueta para el sistema en el
que se ejecuta. Lo crea GitHub al publicar (release.yml); también vale WSL.
"""

import os
import shutil
import stat
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "appimage"
DIST = ROOT / "dist"

sys.path.insert(0, str(ROOT))

from anotador.core.linux_integration import DESKTOP_NAME, desktop_entry  # noqa: E402
from anotador.core.updates import LINUX_ASSET_NAME  # noqa: E402

APPIMAGETOOL_URL = ("https://github.com/AppImage/appimagetool/releases/download/"
                    "continuous/appimagetool-x86_64.AppImage")

# Partes de Qt que PyInstaller incluye y la app no usa (como UNUSED en build_exe.py).
UNUSED = [
    "PySide6/Qt/lib/libQt6Quick*", "PySide6/Qt/lib/libQt6Qml*",
    "PySide6/Qt/lib/libQt6Pdf*", "PySide6/Qt/lib/libQt6VirtualKeyboard*",
    "PySide6/Qt/translations", "PySide6/Qt/plugins/platforminputcontexts/libqtvirtualkeyboard*",
    "PySide6/Qt/plugins/imageformats/libqpdf*", "PySide6/Qt/plugins/tls",
    "PySide6/Qt/plugins/networkinformation", "pymupdf/layout", "pymupdf/mupdf-devel",
]

APPRUN = """#!/bin/sh
# Lanzador del AppImage: abre el programa que hay dentro con los PDF que reciba.
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/{name}/{name}" "$@"
"""


def run_pyinstaller() -> Path:
    import PyInstaller.__main__

    work = BUILD / "pyinstaller"
    PyInstaller.__main__.run([
        str(ROOT / "main.py"),
        "--name", DESKTOP_NAME,
        "--onedir", "--windowed", "--noconfirm", "--clean",
        "--paths", str(ROOT),
        "--add-data", f"{ROOT / 'anotador' / 'ui' / 'fluent_icons'}:anotador/ui/fluent_icons",
        "--exclude-module", "tkinter", "--exclude-module", "pytest",
        "--exclude-module", "PyInstaller", "--exclude-module", "yaml",
        "--distpath", str(work / "dist"),
        "--workpath", str(work / "build"),
        "--specpath", str(work),
    ])
    return work / "dist" / DESKTOP_NAME


def remove_unused(program: Path) -> int:
    """Borra lo que no usa la app. Devuelve los bytes ahorrados."""
    internal = program / "_internal"
    saved = 0
    for pattern in UNUSED:
        for path in internal.glob(pattern):
            if path.is_dir():
                saved += sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
                shutil.rmtree(path)
            else:
                saved += path.stat().st_size
                path.unlink()
    return saved


def make_icon(path: Path) -> None:
    from PySide6.QtGui import QGuiApplication

    from anotador.ui.app_icon import draw_icon

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication.instance() or QGuiApplication([])  # noqa: F841 (Qt lo necesita)
    draw_icon(256).save(str(path), "PNG")


def make_appdir(program: Path) -> Path:
    appdir = BUILD / "AppDir"
    shutil.rmtree(appdir, ignore_errors=True)
    (appdir / "usr" / "bin").mkdir(parents=True)
    shutil.copytree(program, appdir / "usr" / "bin" / DESKTOP_NAME, symlinks=True)

    apprun = appdir / "AppRun"
    apprun.write_text(APPRUN.format(name=DESKTOP_NAME), encoding="utf-8")
    apprun.chmod(apprun.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    # Dentro del AppImage, la orden es el nombre del programa (sin ruta).
    entry = desktop_entry(DESKTOP_NAME).replace(f'"{DESKTOP_NAME}"', DESKTOP_NAME)
    entry = "\n".join(line for line in entry.splitlines() if not line.startswith("TryExec="))
    (appdir / f"{DESKTOP_NAME}.desktop").write_text(entry + "\n", encoding="utf-8")

    icon = appdir / f"{DESKTOP_NAME}.png"
    make_icon(icon)
    (appdir / ".DirIcon").symlink_to(icon.name)
    return appdir


def appimagetool() -> list[str]:
    """La orden de appimagetool: la instalada o una descargada en build/."""
    installed = shutil.which("appimagetool")
    if installed:
        return [installed]
    tool = BUILD / "appimagetool-x86_64.AppImage"
    if not tool.exists():
        print(f"Descargando appimagetool de {APPIMAGETOOL_URL}")
        urllib.request.urlretrieve(APPIMAGETOOL_URL, tool)
        tool.chmod(0o755)
    # Sin FUSE (contenedores, WSL, GitHub Actions) un AppImage no se puede montar:
    # con esta opción se descomprime y se ejecuta igual.
    return [str(tool), "--appimage-extract-and-run"]


def main() -> int:
    if not sys.platform.startswith("linux"):
        print("El AppImage solo se puede crear en Linux (o en WSL). Ver docs/PUBLICAR.md.")
        return 1
    BUILD.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(exist_ok=True)

    program = run_pyinstaller()
    saved = remove_unused(program)
    appdir = make_appdir(program)

    output = DIST / LINUX_ASSET_NAME
    output.unlink(missing_ok=True)
    env = dict(os.environ, ARCH="x86_64")
    subprocess.run([*appimagetool(), "--no-appstream", str(appdir), str(output)],
                   check=True, env=env)
    if not output.exists():
        print("No se ha generado el AppImage; mira los mensajes de arriba.")
        return 1

    print()
    print(f"Listo: {output} ({output.stat().st_size / 1e6:.0f} MB, un solo archivo)")
    print(f"Se han dejado fuera {saved / 1e6:.0f} MB que la app no usa.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
