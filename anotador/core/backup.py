"""Copias de seguridad de las anotaciones sin guardar.

Mientras un documento tiene cambios sin guardar, la app escribe de vez en cuando una
copia completa del PDF (con las anotaciones) en una carpeta de AppData, nunca encima
del original. Al guardar o al cerrar descartando los cambios, la copia se borra. Si
la app se cierra de golpe, la copia se queda, y al volver a abrir ese PDF se ofrece
recuperarla.

Por cada PDF hay dos archivos con el mismo nombre (un resumen de su ruta):
``<clave>.pdf`` (la copia) y ``<clave>.json`` (de qué archivo es y cuándo se hizo).
"""

import hashlib
import json
import os
import shutil
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

from .document import TEMP_SUFFIX

MAX_AGE = timedelta(days=30)  # las copias más viejas se borran al arrancar


@dataclass(frozen=True)
class Backup:
    original: Path        # el PDF del que es copia
    copy: Path            # la copia, en la carpeta de copias
    saved_at: datetime    # cuándo se hizo
    original_changed: bool  # el PDF ha cambiado desde entonces (otro programa, etc.)


def backup_key(path) -> str:
    """Nombre de los archivos de la copia: el mismo para la misma ruta, escrita como
    se escriba (Windows no distingue mayúsculas en las rutas)."""
    normalized = os.path.normcase(os.path.abspath(path))
    return hashlib.sha1(normalized.encode("utf-8")).hexdigest()[:20]


def _files(folder: Path, original) -> tuple[Path, Path]:
    key = backup_key(original)
    return folder / f"{key}.pdf", folder / f"{key}.json"


def _stamp(path: Path) -> dict | None:
    """Tamaño y fecha del archivo, para saber si alguien lo ha cambiado."""
    try:
        stat = path.stat()
    except OSError:
        return None
    return {"size": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def _write_replacing(target: Path, write) -> None:
    """Escribe en un temporal y lo pone en su sitio de golpe: si la app se cierra a
    mitad, la copia anterior sigue entera."""
    temp = target.with_name(target.name + ".tmp")
    try:
        write(temp)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def write_backup(folder: Path, original, write_copy, now: datetime) -> Path:
    """Guarda la copia de ``original``. ``write_copy(ruta)`` escribe el PDF con sus
    anotaciones en esa ruta (``PdfDocument.save_copy``). Devuelve la ruta de la copia."""
    original = Path(original)
    folder.mkdir(parents=True, exist_ok=True)
    copy, info = _files(folder, original)
    _write_replacing(copy, write_copy)
    data = {"original": str(original), "saved_at": now.isoformat(timespec="seconds"),
            "stamp": _stamp(original)}
    _write_replacing(info, lambda p: p.write_text(json.dumps(data, ensure_ascii=False),
                                                  encoding="utf-8"))
    return copy


def find_backup(folder: Path, original) -> Backup | None:
    """La copia que haya de ``original``, o None."""
    original = Path(original)
    copy, info = _files(folder, original)
    try:
        data = json.loads(info.read_text(encoding="utf-8"))
        saved_at = datetime.fromisoformat(data["saved_at"])
        same_file = backup_key(data["original"]) == backup_key(original)
    except (OSError, ValueError, KeyError, TypeError):
        return None
    if not same_file or not copy.is_file():
        return None
    return Backup(original, copy, saved_at, _stamp(original) != data.get("stamp"))


def delete_backup(folder: Path, original) -> None:
    for path in _files(folder, original):
        try:
            path.unlink(missing_ok=True)
        except OSError:
            pass  # p. ej. abierta por otro programa: se borrará la próxima vez


def working_copy(backup: Backup) -> Path:
    """Copia de trabajo para abrir lo recuperado. La copia de seguridad queda intacta
    (por si la app vuelve a cerrarse antes de guardar) y se puede seguir
    sobrescribiendo. El nombre acaba en ``TEMP_SUFFIX``, así que ``PdfDocument`` la
    borra al guardar o al cerrar."""
    target = backup.copy.with_name(backup.copy.stem + ".recuperado" + TEMP_SUFFIX)
    shutil.copyfile(backup.copy, target)
    return target


def remove_old_backups(folder: Path, now: datetime, max_age: timedelta = MAX_AGE) -> None:
    """Borra las copias que nadie ha recuperado en ``max_age`` (p. ej. de un PDF que
    ya no existe) y los restos de copias de trabajo que hayan quedado."""
    if not folder.is_dir():
        return
    limit = (now - max_age).timestamp()
    for path in folder.iterdir():
        try:
            if path.is_file() and path.stat().st_mtime < limit:
                path.unlink()
        except OSError:
            pass
