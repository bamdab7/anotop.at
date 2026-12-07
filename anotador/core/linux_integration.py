"""Integrar el AppImage en el escritorio de Linux (GNOME, KDE, XFCE…).

Un AppImage es un único archivo que se puede abrir sin instalar nada, pero así no
aparece en el menú de aplicaciones ni se puede elegir para abrir los PDF. Para
eso basta con dos archivos en la carpeta personal (sin permisos de
administrador), que siguen los estándares de freedesktop.org:

- ``~/.local/share/applications/anotop-at.desktop``: la entrada del menú, con la
  orden para abrir un PDF y los tipos de archivo que admite.
- ``~/.local/share/icons/hicolor/256x256/apps/anotop-at.png``: el icono.

Y una orden, ``xdg-mime default``, para que sea la app predeterminada de los PDF.

Aquí no hay Qt: el icono lo dibuja la interfaz y lo pasa como PNG.
"""

import os
import subprocess
from pathlib import Path

from anotador import APP_NAME
from anotador.core.updates import linux_relaunch_environment

DESKTOP_NAME = "anotop-at"  # nombre de los archivos (sin espacios ni puntos raros)
DESKTOP_FILE = f"{DESKTOP_NAME}.desktop"
PDF_MIME = "application/pdf"


def data_home(environ=os.environ) -> Path:
    """Carpeta de datos del usuario según freedesktop (normalmente ~/.local/share)."""
    custom = environ.get("XDG_DATA_HOME")
    if custom and os.path.isabs(custom):
        return Path(custom)
    return Path(environ.get("HOME", str(Path.home()))) / ".local" / "share"


def desktop_file_path(environ=os.environ) -> Path:
    return data_home(environ) / "applications" / DESKTOP_FILE


def icon_path(environ=os.environ) -> Path:
    return data_home(environ) / "icons" / "hicolor" / "256x256" / "apps" / f"{DESKTOP_NAME}.png"


def exec_argument(path: str) -> str:
    """Ruta del programa escrita como pide la clave ``Exec`` de un .desktop.

    Va entre comillas (por si hay espacios) y con ``\\`` delante de ``"``, `` ` ``,
    ``$`` y ``\\``. Además, ``%`` se escribe ``%%`` y, como el archivo entero
    interpreta ``\\``, las barras se doblan otra vez.
    """
    quoted = "".join("\\" + c if c in '"`$\\' else c for c in path)
    return '"' + quoted.replace("\\", "\\\\").replace("%", "%%") + '"'


def desktop_entry(appimage: str) -> str:
    """Contenido del archivo .desktop para el AppImage que está en ``appimage``."""
    return f"""[Desktop Entry]
Type=Application
Name={APP_NAME}
GenericName=Anotador de PDF
Comment=Abre documentos PDF y anótalos: resaltar, subrayar, notas y dibujo a mano
Exec={exec_argument(appimage)} %F
TryExec={appimage}
Icon={DESKTOP_NAME}
Terminal=false
Categories=Office;Viewer;
MimeType={PDF_MIME};
Keywords=pdf;anotar;resaltar;subrayar;notas;
"""


def installed_command(environ=os.environ) -> str | None:
    """La línea ``Exec`` del .desktop instalado, o ``None`` si no hay ninguno."""
    try:
        text = desktop_file_path(environ).read_text(encoding="utf-8")
    except OSError:
        return None
    for line in text.splitlines():
        if line.startswith("Exec="):
            return line[len("Exec="):]
    return None


def is_installed(appimage: str, environ=os.environ) -> bool:
    """¿Está integrado justo este AppImage (y no otro que estaba en otra carpeta)?"""
    return installed_command(environ) == f"{exec_argument(appimage)} %F"


def install(appimage: str, icon_png: bytes, environ=os.environ, run=subprocess.run) -> None:
    """Crea la entrada del menú y el icono, y pone la app como predeterminada para PDF.

    Si no existe ``xdg-mime`` (escritorios muy mínimos), la app queda en el menú y
    en «Abrir con», pero no como predeterminada; no se considera un error.
    """
    desktop = desktop_file_path(environ)
    icon = icon_path(environ)
    desktop.parent.mkdir(parents=True, exist_ok=True)
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes(icon_png)
    desktop.write_text(desktop_entry(appimage), encoding="utf-8")
    _run_quietly(run, ["update-desktop-database", str(desktop.parent)])
    _run_quietly(run, ["xdg-mime", "default", DESKTOP_FILE, PDF_MIME])


def uninstall(environ=os.environ, run=subprocess.run) -> None:
    """Quita la entrada del menú y el icono. Los PDF vuelven a la app que elija el sistema."""
    desktop = desktop_file_path(environ)
    desktop.unlink(missing_ok=True)
    icon_path(environ).unlink(missing_ok=True)
    _run_quietly(run, ["update-desktop-database", str(desktop.parent)])


def _run_quietly(run, command: list[str]) -> None:
    """Ejecuta una orden opcional: si no está instalada o falla, se sigue igual.

    Sin las variables del AppImage: con su ``LD_LIBRARY_PATH``, las órdenes del
    sistema cargarían las bibliotecas que lleva la app dentro y podrían fallar.
    """
    try:
        run(command, check=False, capture_output=True, timeout=15,
            env=linux_relaunch_environment(os.environ))
    except (OSError, subprocess.SubprocessError):
        pass
