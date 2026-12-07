"""Iconos de reserva en SVG (los que se ven en Linux, sin las fuentes de Windows)."""

from PySide6.QtGui import QImage
from PySide6.QtSvg import QSvgRenderer

from anotador.ui import icons


def test_every_glyph_has_a_valid_svg():
    for name in icons.GLYPHS:
        path = icons.SVG_DIR / f"{name}.svg"
        assert path.exists(), f"falta {path.name}"
        assert QSvgRenderer(str(path)).isValid(), f"{path.name} no se puede leer"


def test_icon_without_icon_font_draws_the_svg(qapp, monkeypatch):
    monkeypatch.setattr(icons, "icon_font_family", lambda: None)
    image = icons.icon("save").pixmap(icons.ICON_PX, icons.ICON_PX).toImage()
    image = image.convertToFormat(QImage.Format_ARGB32)
    painted = sum(image.pixelColor(x, y).alpha() > 0
                  for x in range(image.width()) for y in range(image.height()))
    assert painted > 100  # no sale vacío
