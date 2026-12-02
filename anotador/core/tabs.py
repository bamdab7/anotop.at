"""Pestañas de documentos: funciones puras, sin Qt.

La ventana guarda las pestañas; aquí solo se decide si un archivo ya está abierto
y qué texto lleva cada pestaña.
"""

import os
from pathlib import Path

MODIFIED_MARK = "• "  # delante del nombre si hay cambios sin guardar


def same_file(a, b) -> bool:
    """¿Son el mismo archivo? En Windows no importan mayúsculas ni el tipo de barra,
    y los enlaces o rutas distintas al mismo archivo también cuentan."""
    try:
        return os.path.samefile(a, b)
    except OSError:  # alguno no existe (p. ej. se ha borrado): comparamos el texto
        return (os.path.normcase(os.path.abspath(a))
                == os.path.normcase(os.path.abspath(b)))


def find_open(paths, path) -> int | None:
    """Posición de ``path`` entre los archivos abiertos, o None si no está."""
    return next((i for i, p in enumerate(paths) if same_file(p, path)), None)


def tab_title(path, modified: bool) -> str:
    """Texto de la pestaña: el nombre del archivo, marcado si hay cambios sin guardar.
    Los «&» se doblan: Qt los usaría como atajo de teclado y no se verían."""
    name = Path(path).name.replace("&", "&&")
    return f"{MODIFIED_MARK}{name}" if modified else name


def tabs_to_restore(paths, active: int, exists=os.path.isfile) -> tuple[list[str], int]:
    """Pestañas de la última sesión que se pueden volver a abrir: sin las que ya no
    existen ni las repetidas, en el mismo orden. Devuelve también la posición de la
    que estaba activa entre las que quedan (o la más cercana anterior si ya no está)."""
    kept: list[str] = []
    new_active = 0
    for i, path in enumerate(paths):
        path = str(path)
        if exists(path) and find_open(kept, path) is None:
            kept.append(path)
        if i == active and kept:
            new_active = len(kept) - 1
    return kept, new_active
