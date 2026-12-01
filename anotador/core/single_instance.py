"""Una sola ventana: si la app ya está abierta, los PDF se abren en ella.

Al hacer doble clic en un PDF, Windows arranca otra copia de la app. Esa copia
le pasa los archivos a la que ya estaba abierta (por un canal local) y se
cierra. Aquí solo va lo que no necesita Qt: el nombre del canal y el formato
del mensaje.
"""

import getpass
import hashlib
import json
import os

_PREFIX = "AnotadorPDF"  # interno: no cambia con el nombre de la app
ACK = b"ok\n"  # respuesta de la ventana principal: ya tiene los archivos


def channel_name(settings_dir: str | None = None) -> str:
    """Nombre del canal: uno por usuario de Windows. Con ``ANOTADOR_SETTINGS_DIR``
    (pruebas), otro distinto, para no mezclarse con la app que se esté usando."""
    try:
        user = getpass.getuser()
    except Exception:  # sin usuario conocido: un canal común basta
        user = ""
    key = f"{user}|{settings_dir or ''}"
    return f"{_PREFIX}-{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}"


def encode_paths(paths, cwd: str | None = None) -> bytes:
    """Mensaje con los archivos que hay que abrir, en rutas completas: la otra copia
    puede estar en otra carpeta. Termina en salto de línea."""
    base = cwd or os.getcwd()
    full = [os.path.abspath(os.path.join(base, str(p))) for p in paths]
    return json.dumps({"open": full}).encode("utf-8") + b"\n"


def decode_paths(data: bytes) -> list[str] | None:
    """Rutas de un mensaje, o None si no se entiende (otro programa, datos rotos)."""
    try:
        message = json.loads(data.decode("utf-8"))
        paths = message["open"]
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
        return None
    return paths
