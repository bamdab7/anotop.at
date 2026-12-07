"""Iconos de la interfaz.

Se dibujan con la fuente de iconos de Windows («Segoe Fluent Icons» en Windows 11,
«Segoe MDL2 Assets» en Windows 10): son los mismos que usan las aplicaciones del
sistema, así la app parece nativa.

Esas fuentes solo están en Windows y no se pueden repartir con la app. En Linux
se usan los mismos iconos sacados de «Fluent UI System Icons» (de Microsoft,
licencia MIT), guardados como SVG en ``fluent_icons/``.
"""

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QGuiApplication, QIcon, QPainter,
                           QPalette, QPen, QPixmap)
from PySide6.QtSvg import QSvgRenderer

from anotador.core.annotations import Color

from . import theme

ICON_PX = 64  # se dibuja grande y Qt lo reduce: nítido también en pantallas escaladas
ICON_FONTS = ("Segoe Fluent Icons", "Segoe MDL2 Assets")
SVG_DIR = Path(__file__).with_name("fluent_icons")  # un <nombre>.svg por cada clave de GLYPHS

# Código de cada símbolo en la fuente (comprobados uno a uno dibujándolos).
GLYPHS = {
    "menu": "\ue700",
    "side_panel": "\ue8a0",
    "open": "\ue838",
    "add": "\ue710",
    "close": "\ue711",
    "save": "\ue74e",
    "save_as": "\ue792",
    "undo": "\ue7a7",
    "redo": "\ue7a6",
    "previous": "\ue76b",
    "next": "\ue76c",
    "zoom_in": "\ue8a3",
    "zoom_out": "\ue71f",
    "fit_width": "\ue799",
    "fit_page": "\ue9a6",
    "find": "\ue721",
    "night": "\ue708",
    "copy": "\ue8c8",
    "highlight": "\ue7e6",
    "underline": "\ue8dc",
    "strikeout": "\uede0",
    "note": "\ue70b",
    "text_box": "\ue8d2",
    "pen": "\uedc6",
    "eraser": "\ue75c",
    "settings": "\ue713",
    "more": "\ue712",
    "markup": "\ue70f",
    "up": "\ue70e",
    "down": "\ue70d",
    "thumbnails": "\ue8a9",
    "outline": "\ue8a4",
    "annotations": "\ue90a",
}


@lru_cache(maxsize=1)
def icon_font_family() -> str | None:
    families = set(QFontDatabase.families())
    return next((f for f in ICON_FONTS if f in families), None)


def _foreground() -> QColor:
    """Color de los iconos: el del tema (gris suave, como en macOS) o el del texto."""
    colors = theme.current()
    if colors is not None:
        return QColor(colors.icon)
    return QGuiApplication.palette().color(QPalette.WindowText)


def _new_pixmap() -> QPixmap:
    pixmap = QPixmap(ICON_PX, ICON_PX)
    pixmap.fill(Qt.transparent)
    return pixmap


def icon(name: str, strip: Color | None = None) -> QIcon:
    """Icono del símbolo ``name``. Con ``strip``, una franja de ese color debajo
    (como el botón de resaltar de Word): así se ve el color que se va a usar."""
    family = icon_font_family()
    pixmap = _new_pixmap()
    glyph_box = QRectF(0, 0, ICON_PX, ICON_PX * 0.8 if strip is not None else ICON_PX)
    if family is None:
        _draw_svg(pixmap, name, glyph_box)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setRenderHint(QPainter.TextAntialiasing)
    if family is not None:
        font = QFont(family)
        font.setPixelSize(round(ICON_PX * (0.68 if strip is not None else 0.8)))
        painter.setFont(font)
        painter.setPen(_foreground())
        painter.drawText(glyph_box, Qt.AlignCenter, GLYPHS[name])
    if strip is not None:
        bar = QRectF(ICON_PX * 0.14, ICON_PX * 0.82, ICON_PX * 0.72, ICON_PX * 0.13)
        painter.setPen(QPen(QColor(0, 0, 0, 70), 2))  # que se vean también los colores claros
        painter.setBrush(QColor.fromRgbF(*strip))
        painter.drawRoundedRect(bar, 4, 4)
    painter.end()
    return QIcon(pixmap)


def _draw_svg(pixmap: QPixmap, name: str, box: QRectF) -> None:
    """Dibuja el SVG del símbolo ``name`` centrado en ``box``, del color del tema.

    Ocupa lo mismo que el símbolo de la fuente (un 80 % del lado), para que los
    botones midan igual en Windows y en Linux.
    """
    renderer = QSvgRenderer(str(SVG_DIR / f"{name}.svg"))
    if not renderer.isValid():
        return
    side = min(box.width(), box.height()) * 0.8
    target = QRectF(box.center().x() - side / 2, box.center().y() - side / 2, side, side)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, target)
    # Los SVG vienen en gris oscuro: se pinta encima el color del tema solo donde hay dibujo.
    painter.setCompositionMode(QPainter.CompositionMode_SourceIn)
    painter.fillRect(target, _foreground())
    painter.end()


def swatch_icon(color: Color) -> QIcon:
    """Círculo de color (paleta, lista de anotaciones)."""
    pixmap = _new_pixmap()
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(QColor(0, 0, 0, 90), 3))
    painter.setBrush(QColor.fromRgbF(*color))
    margin = ICON_PX * 0.14
    painter.drawEllipse(QRectF(margin, margin, ICON_PX - 2 * margin, ICON_PX - 2 * margin))
    painter.end()
    return QIcon(pixmap)


def width_icon(width: float) -> QIcon:
    """Raya horizontal del grosor dado (en puntos PDF)."""
    pixmap = _new_pixmap()
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(QPen(_foreground(), max(3.0, width * 3.2), Qt.SolidLine, Qt.RoundCap))
    painter.drawLine(QPointF(ICON_PX * 0.2, ICON_PX / 2), QPointF(ICON_PX * 0.8, ICON_PX / 2))
    painter.end()
    return QIcon(pixmap)
