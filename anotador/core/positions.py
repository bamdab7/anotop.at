"""Página en la que se quedó cada documento, para seguir por ahí al volver a abrirlo.

Funciones puras, como ``recent``: reciben la lista y devuelven una nueva. Cada
elemento es un texto «página<TAB>ruta» (fácil de guardar en las preferencias); el
más reciente va primero y se guardan como mucho ``MAX_POSITIONS``.
"""

import os

MAX_POSITIONS = 100
_SEPARATOR = "\t"


def _key(path) -> str:
    """Forma de comparar rutas: en Windows no importan mayúsculas ni el tipo de barra."""
    return os.path.normcase(os.path.abspath(str(path)))


def _parse(entry: str) -> tuple[int, str] | None:
    page, sep, path = str(entry).partition(_SEPARATOR)
    if not sep or not page.isdigit() or not path:
        return None  # dato estropeado: se ignora
    return int(page), path


def remember_page(entries: list[str], path, page: int,
                  limit: int = MAX_POSITIONS) -> list[str]:
    """Apunta que ``path`` se quedó en ``page`` (empezando en 0). En la primera página
    no hace falta apuntar nada: se quita de la lista."""
    key = _key(path)
    rest = [e for e in entries if (p := _parse(e)) is not None and _key(p[1]) != key]
    if page <= 0:
        return rest[:limit]
    return [f"{page}{_SEPARATOR}{os.path.abspath(str(path))}"] + rest[:limit - 1]


def last_page(entries: list[str], path) -> int:
    """Página en la que se quedó ``path`` (0 si no se sabe)."""
    key = _key(path)
    for entry in entries:
        parsed = _parse(entry)
        if parsed is not None and _key(parsed[1]) == key:
            return parsed[0]
    return 0
