"""Informar de errores y sugerencias en las Issues de GitHub. Sin Qt.

La app no envía nada por su cuenta: prepara un enlace a «New issue» con el formulario
ya relleno (las plantillas de ``.github/ISSUE_TEMPLATE``) y lo abre en el navegador.
La persona lo revisa y lo envía con su cuenta de GitHub. Así no hace falta guardar
ningún token dentro del .exe, donde cualquiera podría sacarlo.
"""

import os
import platform
import re
import sys
import traceback
from enum import Enum
from pathlib import Path
from urllib.parse import urlencode

# GitHub corta las URL muy largas: dejamos margen para el resto del enlace.
MAX_DETAILS_CHARS = 5000
MAX_LOG_BYTES = 200_000  # el registro de errores se recorta a lo último
LOG_FILE_NAME = "errores.log"
TRUNCATED_MARK = "[…] (recortado: el registro completo está en "


class ReportKind(Enum):
    BUG = "error.yml"      # nombre de la plantilla en .github/ISSUE_TEMPLATE
    IDEA = "mejora.yml"


TITLE_PREFIX = {ReportKind.BUG: "[Error] ", ReportKind.IDEA: "[Idea] "}


def system_summary(app_version: str, extra: dict[str, str] | None = None) -> str:
    """Versión de la app, de Windows y de las bibliotecas, en líneas «Nombre: valor».
    ``extra`` añade las que solo conoce la interfaz (p. ej. la versión de Qt)."""
    import pymupdf
    if sys.platform == "win32":
        release, build, *_ = platform.win32_ver()
        system = f"Windows {release} (compilación {build})"
    else:
        system = f"{platform.system()} {platform.release()}"
    lines = {
        "Anotop.at": app_version,
        "Sistema": system,
        "Python": platform.python_version(),
        "PyMuPDF": pymupdf.VersionBind,
        **(extra or {}),
    }
    if getattr(sys, "frozen", False):
        lines["Versión"] = "ejecutable (.exe)"
    return "\n".join(f"{name}: {value}" for name, value in lines.items())


def anonymize(text: str, home: str | os.PathLike | None = None) -> str:
    """Quita la carpeta del usuario de las rutas (``C:\\Users\\nerea`` → ``~``): suele
    llevar su nombre. Da igual el tipo de barra y las mayúsculas."""
    home = str(home if home is not None else Path.home())
    if len(home) < 4:  # «C:\» o vacío: no hay nombre que ocultar
        return text
    parts = re.split(r"[\\/]+", home.rstrip("\\/"))
    pattern = r"[\\/]+".join(re.escape(p) for p in parts)
    return re.sub(pattern, "~", text, flags=re.IGNORECASE)


def shorten(text: str, limit: int = MAX_DETAILS_CHARS, where: str = "") -> str:
    """Recorta ``text`` a ``limit`` caracteres quedándose con el final, que en un error
    es lo que dice qué ha pasado."""
    if len(text) <= limit:
        return text
    mark = f"{TRUNCATED_MARK}{where})\n" if where else "[…]\n"
    return mark + text[-(limit - len(mark)):]


def format_error(exc_type, exc, tb) -> str:
    """El error como lo escribe Python (tipo, mensaje y dónde pasó)."""
    return "".join(traceback.format_exception(exc_type, exc, tb)).rstrip()


def issue_url(repo: str, kind: ReportKind, system: str, title: str = "",
              details: str = "") -> str:
    """Enlace a «New issue» con la plantilla elegida y sus campos rellenos. Los nombres
    de los campos (``version``, ``detalles``) son los ``id`` de las plantillas."""
    params = {"template": kind.value, "title": TITLE_PREFIX[kind] + title.strip(),
              "version": system}
    if kind == ReportKind.BUG and details:  # solo la plantilla de errores tiene el campo
        params["detalles"] = shorten(details)
    return f"https://github.com/{repo}/issues/new?{urlencode(params)}"


def report_text(system: str, title: str = "", details: str = "") -> str:
    """Lo mismo que lleva el enlace, como texto para copiar (para quien no tenga cuenta
    de GitHub y quiera mandarlo por otro medio)."""
    parts = [title.strip()] if title.strip() else []
    parts.append(system)
    if details:
        parts.append(details)
    return "\n\n".join(parts)


def append_to_log(folder: str | os.PathLike, text: str, when: str,
                  max_bytes: int = MAX_LOG_BYTES) -> Path:
    """Añade ``text`` al registro de errores de ``folder`` y lo recorta si crece mucho
    (se queda con lo último). Devuelve la ruta del archivo."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / LOG_FILE_NAME
    old = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
    new = f"{old}==== {when} ====\n{text.rstrip()}\n\n"
    if len(new.encode("utf-8")) > max_bytes:
        new = new[-max_bytes // 2:]
        new = new[new.find("==== "):] if "==== " in new else new
    path.write_text(new, encoding="utf-8")
    return path
