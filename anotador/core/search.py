"""Resultados de una búsqueda de texto y navegación entre ellos.

Las coincidencias se guardan en orden de documento (página y posición). La
búsqueda se puede ir alimentando página a página con ``add`` mientras avanza.
"""

import unicodedata
from array import array
from dataclasses import dataclass
from functools import lru_cache

# Letras que no se igualan a su versión sin tilde: en español la ñ es otra letra
# («año» no es «ano»).
_KEEP = {"ñ"}


def fold(text: str) -> str:
    """Forma de comparar al buscar: sin mayúsculas ni tildes ni diéresis («Canción» →
    «cancion»), con las ligaduras separadas («ﬁ» → «fi»). La ñ se conserva."""
    return "".join(_fold_char(char) for char in text.casefold())


@lru_cache(maxsize=4096)  # un texto repite pocas letras distintas: se calculan una vez
def _fold_char(char: str) -> str:
    if char in _KEEP:
        return char
    return "".join(part for part in unicodedata.normalize("NFKD", char)
                   if not unicodedata.combining(part))


def _folded_with_origin(chars: list[str]) -> tuple[str, array]:
    """Texto de ``chars`` preparado con ``fold`` y, para cada carácter resultante, el
    índice del carácter original. Los espacios seguidos cuentan como uno."""
    text, origin = [], array("i")  # array: mucho menos memoria que una lista
    for i, char in enumerate(chars):
        for part in fold(char):
            if part.isspace():
                if not text or text[-1] == " ":
                    continue
                part = " "
            text.append(part)
            origin.append(i)
    return "".join(text), origin


class FoldedText:
    """Texto de una página preparado para buscar en él muchas veces (se prepara una vez)."""

    def __init__(self, chars: list[str]):
        self._text, self._origin = _folded_with_origin(chars)

    def find(self, query: str) -> list[tuple[int, int]]:
        """Dónde aparece ``query``, sin distinguir mayúsculas ni tildes. Devuelve pares
        (primero, último + 1) de índices del texto original, en orden y sin solaparse."""
        needle = " ".join(fold(query).split())
        if not needle:
            return []
        text, origin = self._text, self._origin
        matches, start = [], 0
        while (found := text.find(needle, start)) >= 0:
            end = found + len(needle)
            matches.append((origin[found], origin[end - 1] + 1))
            start = end
        return matches


def find_matches(chars: list[str], query: str) -> list[tuple[int, int]]:
    """Como ``FoldedText(chars).find(query)``, para buscar una sola vez."""
    return FoldedText(chars).find(query)


@dataclass(frozen=True)
class SearchHit:
    """Una coincidencia: rectángulo en puntos PDF, tal como se ve la página (ya rotada)."""

    page: int
    x0: float
    y0: float
    x1: float
    y1: float


class SearchResults:
    def __init__(self, query: str = ""):
        self.query = query
        self.hits: list[SearchHit] = []
        self.current = -1  # índice en ``hits`` de la coincidencia seleccionada
        self.finished = False
        self._by_page: dict[int, list[int]] = {}

    def __len__(self) -> int:
        return len(self.hits)

    @property
    def current_hit(self) -> SearchHit | None:
        return self.hits[self.current] if self.current >= 0 else None

    def add(self, hits) -> None:
        for hit in hits:
            self._by_page.setdefault(hit.page, []).append(len(self.hits))
            self.hits.append(hit)

    def hits_on_page(self, page: int) -> list[tuple[int, SearchHit]]:
        """Pares (índice, coincidencia) de una página."""
        return [(i, self.hits[i]) for i in self._by_page.get(page, [])]

    def select(self, index: int) -> SearchHit | None:
        if not self.hits:
            self.current = -1
            return None
        self.current = index % len(self.hits)
        return self.hits[self.current]

    def select_first_from(self, page: int) -> SearchHit | None:
        """Selecciona la primera coincidencia en ``page`` o después (si no hay, la primera)."""
        for i, hit in enumerate(self.hits):
            if hit.page >= page:
                return self.select(i)
        return self.select(0)

    def next(self) -> SearchHit | None:
        return self.select(self.current + 1)

    def previous(self) -> SearchHit | None:
        # Sin selección, "anterior" lleva a la última coincidencia.
        return self.select(self.current - 1 if self.current >= 0 else -1)

    def status_text(self) -> str:
        """Texto para el contador, por ejemplo «3 de 12»."""
        if not self.query:
            return ""
        total = len(self.hits)
        if total == 0:
            return "Sin resultados" if self.finished else "Buscando…"
        suffix = "" if self.finished else "…"
        position = self.current + 1 if self.current >= 0 else 0
        return f"{position} de {total}{suffix}"
