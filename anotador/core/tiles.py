"""Teselas: trozos cuadrados de una página para renderizar solo la zona visible.

Con mucho zoom, la imagen de una página entera ocupa cientos de MB (un A4 al
800 % son 171 MB). Entonces se renderizan solo los trozos que se ven. Todas las
medidas de este módulo están en píxeles físicos de la imagen de la página
entera: (0, 0) es su esquina superior izquierda.
"""

TILE_PX = 1024  # lado de una tesela

Tile = tuple[int, int]  # columna y fila


def tiles_in_view(page_width_px: int, page_height_px: int,
                  view: tuple[float, float, float, float],
                  tile: int = TILE_PX) -> list[Tile]:
    """Teselas de la página que se solapan con ``view`` (x0, y0, x1, y1), por filas."""
    x0, y0, x1, y1 = view
    x0, y0 = max(x0, 0.0), max(y0, 0.0)
    x1, y1 = min(x1, page_width_px), min(y1, page_height_px)
    if x1 <= x0 or y1 <= y0:
        return []
    columns = range(int(x0 // tile), int((x1 - 1e-9) // tile) + 1)
    rows = range(int(y0 // tile), int((y1 - 1e-9) // tile) + 1)
    return [(c, r) for r in rows for c in columns]


def tile_rect(tile_index: Tile, page_width_px: int, page_height_px: int,
              tile: int = TILE_PX) -> tuple[int, int, int, int]:
    """Zona (x0, y0, x1, y1) de una tesela; las del borde derecho e inferior, recortadas."""
    column, row = tile_index
    x0, y0 = column * tile, row * tile
    return x0, y0, min(x0 + tile, page_width_px), min(y0 + tile, page_height_px)
