"""Widget que muestra el documento en scroll continuo.

Solo se renderizan las páginas visibles (más una de margen arriba y abajo).
El renderizado se hace fuera del ``paintEvent``, de una imagen en una, para
que el scroll siga siendo fluido; mientras tanto se pinta la página en blanco
o, si se acaba de cambiar el zoom, la imagen anterior reescalada.

PyMuPDF no deja hacer nada más mientras dibuja una página (ni siquiera en otro
hilo), así que una página pesada (un escaneo, un plano) congela la ventana un
momento. Para que el scroll no dé tirones, la vista mide cuánto tarda cada
página: mientras se hace scroll, las lentas esperan a que se pare.

Con mucho zoom, la imagen de una página entera ocuparía cientos de MB. Si pasa
de ``FULL_PAGE_MAX_PIXELS``, de la página se guarda solo una vista previa de
baja resolución y, encima, se pintan teselas nítidas de la zona visible (ver
``anotador.core.tiles``). Lo que se guarda en memoria se limita en MB.
"""

import time
from collections import OrderedDict
from enum import Enum

from PySide6.QtCore import QElapsedTimer, QEvent, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QGuiApplication, QImage, QKeySequence, QPainter,
                           QPainterPath, QPalette, QPen, QPixmap, QPointingDevice)
from PySide6.QtWidgets import QAbstractScrollArea, QMenu, QToolTip

from anotador.core.annotations import (MARKUP_COLORS, PEN_WIDTHS, TEXT_BOX_FONT_SIZES,
                                       AnnotationInfo, Color, Selection)
from anotador.core.document import PdfDocument
from anotador.core.geometry import (clamp_zoom, page_pixels, pixels_to_points,
                                    points_to_pixels, zoom_for_pixels, zoom_in, zoom_out,
                                    zoom_to_fit_page, zoom_to_fit_width)
from anotador.core.layout import MARGIN_PX, DocumentPoint, PageLayout
from anotador.core.night import NIGHT_DARK, night_color
from anotador.core.tiles import TILE_PX, tile_rect, tiles_in_view

from . import theme
from .icons import swatch_icon
from anotador.core.search import SearchHit, SearchResults

CACHE_BYTES = 320 * 1024 * 1024  # imágenes que se guardan en memoria, como mucho
FULL_PAGE_MAX_PIXELS = 16_000_000  # hasta aquí (~48 MB) la página va en una sola imagen
PREVIEW_PIXELS = 4_000_000  # vista previa de una página que va por teselas (~12 MB)
TILE_MARGIN_PX = 256  # teselas que se preparan algo antes de que entren en la vista
RERENDER_DELAY_MS = 120  # espera tras un cambio de zoom antes de re-renderizar
SCROLL_IDLE_MS = 150  # tras este tiempo sin scroll, se considera que se ha parado
SLOW_RENDER_MS = 50  # una página que tarda más que esto espera a que pare el scroll
WHEEL_ZOOM_FACTOR = 1.15  # zoom por cada "clic" de la rueda con Ctrl
# Fondo alrededor de las páginas: gris claro como Papers o Edge; oscuro si Windows
# usa el tema oscuro o está el modo noche. Las páginas llevan una sombra suave.
BACKGROUND = QColor("#e4e4e7")
DARK_BACKGROUND = QColor("#202020")
BORDER = QColor(0, 0, 0, 45)
NIGHT_BACKGROUND = QColor("#161616")
NIGHT_BORDER = QColor(255, 255, 255, 40)
SHADOW = ((1, 40), (2, 26), (4, 16), (6, 9), (9, 4))  # (separación en px, opacidad) de cada capa
SELECTION_BAR_GAP = 8  # px entre el texto seleccionado y la mini barra
NIGHT_PAPER = QColor(NIGHT_DARK, NIGHT_DARK, NIGHT_DARK)
# Resaltado de búsqueda: solo se pinta en pantalla, nunca se guarda en el PDF.
HIT_FILL = QColor(255, 220, 0, 90)
CURRENT_HIT_FILL = QColor(255, 120, 0, 120)
CURRENT_HIT_BORDER = QColor(220, 80, 0)
SELECTION_FILL = QColor(40, 110, 230, 80)
DRAG_THRESHOLD_PX = 3  # lo que hay que mover el ratón para que cuente como arrastre
AUTOSCROLL_STEP_PX = 30
ANNOT_OUTLINE = QColor(30, 100, 220)
ANNOT_GHOST_FILL = QColor(30, 100, 220, 40)
RESIZE_HANDLE_PX = 9  # cuadradito de la esquina para cambiar el tamaño de un cuadro
INK_MIN_STEP_PX = 0.75  # puntos más juntos que esto no se añaden al trazo
ERASER_RADIUS_PX = 8    # tamaño de la goma en pantalla (igual con cualquier zoom)
TABLET_EVENTS = (QEvent.TabletPress, QEvent.TabletMove, QEvent.TabletRelease)


class Tool(Enum):
    """Qué hace el ratón en la página."""

    SELECT = "select"      # seleccionar texto; mover y editar notas y cuadros
    NOTE = "note"          # clic: nueva nota adhesiva
    TEXT_BOX = "text_box"  # arrastrar: nuevo cuadro de texto
    PEN = "pen"            # dibujar a mano alzada
    ERASER = "eraser"      # borrar trazos enteros de dibujo


class _Drag(Enum):
    NONE = 0
    TEXT = 1         # seleccionando texto
    MOVE_ANNOT = 2   # moviendo una nota o cuadro
    NEW_BOX = 3      # dibujando un cuadro de texto nuevo
    NEW_NOTE = 4     # clic con la herramienta de nota
    INK = 5          # dibujando un trazo
    ERASE = 6        # pasando la goma
    RESIZE_ANNOT = 7  # cambiando el tamaño de un cuadro de texto


class _Stroke:
    """Trazo que se pinta en pantalla: el que se está dibujando o uno recién terminado."""

    __slots__ = ("page", "points", "color", "width")

    def __init__(self, page: int, points: list[tuple[float, float]], color: Color,
                 width: float):
        self.page, self.points, self.color, self.width = page, points, color, width


def _eraser_cursor() -> QCursor:
    """Círculo del tamaño de la goma: se ve exactamente qué va a tocar."""
    size = 2 * ERASER_RADIUS_PX + 3
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    circle = QRectF(1.5, 1.5, 2 * ERASER_RADIUS_PX, 2 * ERASER_RADIUS_PX)
    painter.setPen(QPen(QColor(255, 255, 255, 220), 3))
    painter.drawEllipse(circle)
    painter.setPen(QPen(QColor(40, 40, 40), 1.2))
    painter.setBrush(QColor(255, 255, 255, 60))
    painter.drawEllipse(circle)
    painter.end()
    return QCursor(pixmap, size // 2, size // 2)


class FitMode(Enum):
    """Zoom que se recalcula solo al cambiar el tamaño de la ventana."""

    NONE = "none"    # zoom fijo, elegido por el usuario
    WIDTH = "width"  # la página ocupa todo el ancho
    PAGE = "page"    # la página se ve entera (ancho y alto)


class _CachedImage:
    """Imagen renderizada: una página entera (o su vista previa) o una tesela.

    ``stale`` marca que la página ha cambiado (anotación, modo noche): se sigue
    pintando hasta que llega la nueva, así no parpadea.
    """

    __slots__ = ("zoom", "dpr", "image", "x", "y", "stale")

    def __init__(self, zoom, dpr, image, x=0, y=0):
        self.zoom, self.dpr, self.image, self.x, self.y = zoom, dpr, image, x, y
        self.stale = False

    @property
    def size_bytes(self) -> int:
        return self.image.sizeInBytes()


# Clave de la caché: (página, None) para la página entera, (página, (col, fila)) para teselas.
PAGE_IMAGE = None


class PageView(QAbstractScrollArea):
    currentPageChanged = Signal(int)
    zoomChanged = Signal(float)
    fitModeChanged = Signal(object)  # FitMode
    selectionChanged = Signal(bool)  # True si hay texto seleccionado
    toolChanged = Signal(object)  # Tool
    annotationSelected = Signal(object)  # AnnotationInfo o None
    # La vista no modifica el documento: pide los cambios y la ventana los hace.
    noteRequested = Signal(int, float, float)        # página, x, y (puntos)
    textBoxRequested = Signal(int, object)           # página, (x0, y0, x1, y1) en puntos
    moveRequested = Signal(int, int, float, float)   # página, xref, dx, dy (puntos)
    editRequested = Signal(int, int)                 # página, xref
    deleteRequested = Signal(int, int)               # página, xref
    colorRequested = Signal(int, int, object)        # página, xref, Color
    commentRequested = Signal(int, int)              # página, xref
    fontSizeRequested = Signal(int, int, float)      # página, xref, tamaño en puntos
    resizeRequested = Signal(int, int, object)       # página, xref, (x0, y0, x1, y1) en puntos
    inkRequested = Signal(int, object)               # página, [(x, y), …] en puntos
    eraseRequested = Signal(int, object, object, float)  # página, desde, hasta, radio (puntos)
    # Una pasada de goma entera: lo que borre entre las dos señales se deshace de una vez.
    eraseStarted = Signal()
    eraseFinished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._doc: PdfDocument | None = None
        self._zoom = 1.0
        self._fit = FitMode.NONE
        self._layout = PageLayout([], self._zoom)
        self._cache: OrderedDict[tuple, _CachedImage] = OrderedDict()  # el más usado, al final
        self._cache_bytes = 0
        self._current_page = -1
        self._search: SearchResults | None = None
        self._selection: Selection | None = None
        # Doble clic reciente (momento y posición): un clic más ahí es triple clic.
        self._double_click_timer = QElapsedTimer()
        self._double_click_pos: QPointF | None = None
        self._press_page = -1
        self._press_content: QPointF | None = None  # en coordenadas del contenido
        self._drag_content: QPointF | None = None   # posición actual del arrastre
        self._drag = _Drag.NONE
        self._tool = Tool.SELECT
        self._selected_annot: AnnotationInfo | None = None
        self._pen_color: Color = MARKUP_COLORS[0][1]
        self._pen_width = PEN_WIDTHS[0][1]
        self._stroke: _Stroke | None = None          # trazo en curso
        self._pending_strokes: list[_Stroke] = []    # terminados, esperando al renderizado
        self._erase_last: QPointF | None = None      # última posición de la goma (contenido)
        self._tablet_active = False  # hay un trazo o borrado hecho con el lápiz táctil
        self._eraser_cursor: QCursor | None = None
        self._night = False
        self._selection_bar = None  # mini barra flotante (la pone la ventana)

        # Cuánto tardó cada página en dibujarse la última vez (ms), para no dibujar
        # las lentas mientras se hace scroll. Las aún no medidas se suponen tan
        # lentas como la más lenta medida.
        self._render_ms: dict[int, float] = {}
        self._slowest_render_ms = 0.0
        self._scroll_clock = QElapsedTimer()  # desde el último movimiento de scroll

        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.timeout.connect(self._render_next)

        # Barra vertical siempre visible: así "ajustar al ancho" no cambia el
        # ancho disponible al aparecer o desaparecer la barra.
        self.setFrameShape(QAbstractScrollArea.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOn)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.verticalScrollBar().setSingleStep(40)
        self.horizontalScrollBar().setSingleStep(40)
        self.setFocusPolicy(Qt.StrongFocus)
        self.viewport().setCursor(Qt.IBeamCursor)
        self.viewport().setMouseTracking(True)  # para cambiar el cursor al pasar por encima
        # Pellizcar con dos dedos en la pantalla táctil hace zoom. Un solo dedo sigue
        # funcionando como el ratón (Qt lo convierte en clics y arrastres).
        self.viewport().setAttribute(Qt.WA_AcceptTouchEvents)
        self.viewport().grabGesture(Qt.PinchGesture)
        self._pinch_start_zoom: float | None = None

    # ---- API pública -------------------------------------------------------

    @property
    def zoom(self) -> float:
        return self._zoom

    @property
    def page_count(self) -> int:
        return self._doc.page_count if self._doc else 0

    @property
    def current_page(self) -> int:
        return self._current_page

    @property
    def fit_mode(self) -> FitMode:
        return self._fit

    @property
    def document(self) -> PdfDocument | None:
        return self._doc

    def release_hidden_images(self) -> None:
        """Libera memoria al pasar a otra pestaña: solo se quedan las páginas que se
        ven (sin las teselas de zoom alto), para que al volver se vean al instante."""
        self._render_timer.stop()
        visible = set(self._visible_pages())
        for key in [k for k in self._cache if k[0] not in visible or k[1] is not PAGE_IMAGE]:
            self._drop(key)

    def set_document(self, doc: PdfDocument | None) -> None:
        self._doc = doc
        self._search = None
        self._press_page = -1
        self._drag = _Drag.NONE
        self._stroke = None
        self._pending_strokes.clear()
        self._tablet_active = False
        self.clear_selection()
        self.select_annotation(None)
        self.set_tool(Tool.SELECT)
        self._cache.clear()
        self._cache_bytes = 0
        self._render_ms.clear()
        self._slowest_render_ms = 0.0
        self._scroll_clock.invalidate()
        self._render_timer.stop()
        if doc is not None and self._fit != FitMode.NONE:
            self._zoom = self._fit_zoom()
            self.zoomChanged.emit(self._zoom)
        self._relayout()
        self.verticalScrollBar().setValue(0)
        self.horizontalScrollBar().setValue(0)
        self._update_current_page()
        self.viewport().update()

    def set_zoom(self, zoom: float, anchor: QPointF | None = None) -> None:
        """Cambia el zoom manteniendo fijo el punto del documento bajo ``anchor``."""
        self._set_fit(FitMode.NONE)
        self._apply_zoom(zoom, anchor)

    def zoom_in(self) -> None:
        self.set_zoom(zoom_in(self._zoom))

    def zoom_out(self) -> None:
        self.set_zoom(zoom_out(self._zoom))

    def set_fit_mode(self, mode: FitMode) -> None:
        self._set_fit(mode)
        if mode != FitMode.NONE and self._doc is not None:
            page = self._current_page
            self._apply_zoom(self._fit_zoom())
            if mode == FitMode.PAGE:
                self.go_to_page(page)  # que la página quede entera, no a caballo entre dos

    def go_to_page(self, index: int) -> None:
        if not 0 <= index < len(self._layout):
            return
        self.verticalScrollBar().setValue(round(self._layout.rects[index].y - MARGIN_PX))

    def go_to_point(self, page: int, y_pt: float) -> None:
        """Coloca arriba de la vista la altura ``y_pt`` (puntos PDF) de la página."""
        if not 0 <= page < len(self._layout):
            return
        if y_pt <= 0:
            self.go_to_page(page)
            return
        _, y = self._layout.from_document(DocumentPoint(page, 0, y_pt))
        self.verticalScrollBar().setValue(round(y - MARGIN_PX))

    @property
    def selection(self) -> Selection | None:
        return self._selection

    def clear_selection(self) -> None:
        if self._selection is not None:
            self._selection = None
            self.viewport().update()
            self.selectionChanged.emit(False)
        self._place_selection_bar()

    def set_selection_bar(self, bar) -> None:
        """Widget que aparece junto al texto seleccionado al soltar el ratón."""
        bar.setParent(self.viewport())
        bar.hide()
        self._selection_bar = bar

    def _place_selection_bar(self) -> None:
        """Debajo de la selección (o encima, si abajo no cabe); oculta si no se ve."""
        bar = self._selection_bar
        if bar is None:
            return
        sel = self._selection
        visible = self._visible_pages()
        parts = [part for part in sel.parts if part.page in visible] if sel else []
        if not parts or self._drag == _Drag.TEXT or self._tool != Tool.SELECT:
            bar.hide()
            return
        origin = self._origin()
        area = None
        for part in parts:
            for rect in part.rects:
                r = self._hit_rect(SearchHit(part.page, *rect), origin)
                area = r if area is None else area.united(r)
        bar.adjustSize()
        vw, vh = self.viewport().width(), self.viewport().height()
        x = min(max(area.center().x() - bar.width() / 2, 4), vw - bar.width() - 4)
        y = area.bottom() + SELECTION_BAR_GAP
        if y + bar.height() > vh - 4:
            y = area.top() - SELECTION_BAR_GAP - bar.height()
        if y < 4:  # la selección ocupa toda la vista o está fuera
            bar.hide()
            return
        bar.move(round(x), round(y))
        bar.show()
        bar.raise_()

    def _background(self) -> QColor:
        if self._night:
            return NIGHT_BACKGROUND
        colors = theme.current()
        if colors is not None:
            return QColor(colors.content)
        dark_theme = self.palette().color(QPalette.Window).lightness() < 128
        return DARK_BACKGROUND if dark_theme else BACKGROUND

    def copy_selection(self) -> None:
        if self._selection is not None:
            QGuiApplication.clipboard().setText(self._selection.text)

    def refresh_page(self, index: int) -> None:
        """Vuelve a renderizar una página (p. ej. tras añadirle una anotación).

        Mientras tanto se sigue viendo la imagen anterior, así no parpadea.
        """
        for (page, _), cached in self._cache.items():
            if page == index:
                cached.stale = True  # deja de estar al día
        self.viewport().update()
        self._schedule_render()

    # ---- Herramientas y anotaciones ---------------------------------------

    @property
    def tool(self) -> Tool:
        return self._tool

    def set_tool(self, tool: Tool) -> None:
        if tool == self._tool:
            return
        self._tool = tool
        self._stop_erasing()
        self._drag = _Drag.NONE
        self._stroke = None  # Esc a medio trazo lo descarta
        self._erase_last = None
        self._tablet_active = False
        if tool != Tool.SELECT:
            self.clear_selection()
            self.select_annotation(None)
        self.viewport().setCursor(self._cursor_for_tool(tool))
        self.viewport().update()
        self.toolChanged.emit(tool)

    def _cursor_for_tool(self, tool: Tool):
        if tool == Tool.SELECT:
            return Qt.IBeamCursor
        if tool == Tool.ERASER:
            if self._eraser_cursor is None:
                self._eraser_cursor = _eraser_cursor()
            return self._eraser_cursor
        return Qt.CrossCursor

    @property
    def night_mode(self) -> bool:
        return self._night

    def set_night_mode(self, night: bool) -> None:
        """Modo noche: página oscura y texto claro (solo en pantalla)."""
        if night == self._night:
            return
        self._night = night
        for cached in self._cache.values():
            cached.stale = True  # se ve la imagen anterior hasta que llega la nueva
        self.viewport().update()
        self._schedule_render()

    @property
    def is_busy(self) -> bool:
        """Hay un gesto a medias (trazo, goma, arrastre): mejor no deshacer ahora."""
        return self._drag != _Drag.NONE

    def set_pen(self, color: Color, width: float) -> None:
        """Color y grosor (en puntos PDF) con que se pinta el trazo mientras se dibuja."""
        self._pen_color, self._pen_width = color, width

    @property
    def selected_annotation(self) -> AnnotationInfo | None:
        return self._selected_annot

    def select_annotation(self, info: AnnotationInfo | None) -> None:
        """Marca una anotación (contorno discontinuo); ``None`` la desmarca."""
        if info == self._selected_annot:
            return
        self._selected_annot = info
        self.viewport().update()
        self.annotationSelected.emit(info)

    def reselect_annotation(self, page: int, xref: int) -> None:
        """Vuelve a leer del documento la anotación (p. ej. después de moverla)."""
        if self._doc is None:
            return
        found = next((a for a in self._doc.annotations(page) if a.xref == xref), None)
        self.select_annotation(found)

    def show_annotation(self, info: AnnotationInfo) -> None:
        """Lleva la vista hasta la anotación y la marca."""
        self._ensure_visible(SearchHit(info.page, *info.rect))
        self.select_annotation(info)

    def set_search_results(self, results: SearchResults | None) -> None:
        """Coincidencias que se resaltan; llama de nuevo cuando cambien."""
        self._search = results
        self.viewport().update()

    def show_hit(self, hit: SearchHit) -> None:
        """Desplaza la vista lo justo para que la coincidencia se vea (centrada si hace falta)."""
        self._ensure_visible(hit)

    def _ensure_visible(self, hit: SearchHit) -> None:
        if not 0 <= hit.page < len(self._layout):
            return
        rect = self._hit_rect(hit, QPointF(0, 0))
        top = -self._origin().y()
        left = -self._origin().x()
        vw, vh = self.viewport().width(), self.viewport().height()
        if rect.top() < top or rect.bottom() > top + vh:
            self.verticalScrollBar().setValue(round(rect.center().y() - vh / 2))
        if rect.left() < left or rect.right() > left + vw:
            self.horizontalScrollBar().setValue(round(rect.center().x() - vw / 2))
        self.viewport().update()

    def _hit_rect(self, hit: SearchHit, origin: QPointF) -> QRectF:
        x0, y0 = self._layout.from_document(DocumentPoint(hit.page, hit.x0, hit.y0))
        x1, y1 = self._layout.from_document(DocumentPoint(hit.page, hit.x1, hit.y1))
        return QRectF(x0 + origin.x(), y0 + origin.y(), x1 - x0, y1 - y0)

    # ---- Geometría ---------------------------------------------------------

    def _centering(self) -> QPointF:
        """Desplazamiento que centra el contenido cuando cabe entero en el viewport."""
        vw, vh = self.viewport().width(), self.viewport().height()
        return QPointF(max(0.0, (vw - self._layout.width) / 2),
                       max(0.0, (vh - self._layout.height) / 2))

    def _origin(self) -> QPointF:
        """Posición en el viewport del punto (0, 0) del contenido."""
        return self._centering() - QPointF(self.horizontalScrollBar().value(),
                                           self.verticalScrollBar().value())

    def _fit_zoom(self) -> float:
        """Zoom del modo de ajuste actual."""
        return self.zoom_for_fit(self._fit)

    def zoom_for_fit(self, mode: FitMode) -> float:
        """Zoom que tendría ese ajuste. Manda la página más grande, para que quepan todas."""
        if self._doc is None:
            return self._zoom
        sizes = self._doc.page_sizes
        widest = max((w for w, _ in sizes), default=0.0)
        available_width = self.viewport().width() - 2 * MARGIN_PX
        if mode == FitMode.PAGE:
            tallest = max((h for _, h in sizes), default=0.0)
            return zoom_to_fit_page(widest, tallest, available_width,
                                    self.viewport().height() - 2 * MARGIN_PX)
        return zoom_to_fit_width(widest, available_width)

    def _relayout(self) -> None:
        sizes = self._doc.page_sizes if self._doc else []
        self._layout = PageLayout(sizes, self._zoom)
        self._update_scrollbars()

    def _update_scrollbars(self) -> None:
        vw, vh = self.viewport().width(), self.viewport().height()
        hbar, vbar = self.horizontalScrollBar(), self.verticalScrollBar()
        hbar.setRange(0, max(0, round(self._layout.width - vw)))
        hbar.setPageStep(vw)
        vbar.setRange(0, max(0, round(self._layout.height - vh)))
        vbar.setPageStep(vh)

    def _apply_zoom(self, zoom: float, anchor: QPointF | None = None) -> None:
        zoom = clamp_zoom(zoom)
        if self._doc is None or abs(zoom - self._zoom) < 1e-6:
            return
        if anchor is None:
            anchor = QPointF(self.viewport().width() / 2, self.viewport().height() / 2)
        content = anchor - self._origin()
        doc_point = self._layout.to_document(content.x(), content.y())

        self._zoom = zoom
        self._relayout()

        # Coloca el scroll para que el mismo punto del PDF vuelva a quedar bajo el ancla.
        x, y = self._layout.from_document(doc_point)
        centering = self._centering()
        self.horizontalScrollBar().setValue(round(x + centering.x() - anchor.x()))
        self.verticalScrollBar().setValue(round(y + centering.y() - anchor.y()))

        self.zoomChanged.emit(self._zoom)
        self._update_current_page()
        self.viewport().update()
        self._place_selection_bar()
        self._schedule_render(RERENDER_DELAY_MS)

    def _set_fit(self, mode: FitMode) -> None:
        if mode != self._fit:
            self._fit = mode
            self.fitModeChanged.emit(mode)

    def _visible_pages(self) -> range:
        top = -self._origin().y()
        return self._layout.visible_pages(top, top + self.viewport().height())

    def _update_current_page(self) -> None:
        """La página actual es la que ocupa más alto visible en pantalla."""
        visible = self._visible_pages()
        page = -1
        if visible:
            origin_y = self._origin().y()
            vh = self.viewport().height()

            def visible_height(i):
                r = self._layout.rects[i]
                return min(r.bottom + origin_y, vh) - max(r.y + origin_y, 0)

            page = max(visible, key=visible_height)
        if page != self._current_page:
            self._current_page = page
            self.currentPageChanged.emit(page)

    # ---- Renderizado -------------------------------------------------------

    def _page_image_zoom(self, index: int) -> tuple[float, bool]:
        """Zoom de la imagen entera de la página y si, además, lleva teselas encima."""
        width, height = self._doc.page_sizes[index]
        dpr = self.devicePixelRatioF()
        if self._zoom <= zoom_for_pixels(width, height, FULL_PAGE_MAX_PIXELS, dpr):
            return self._zoom, False
        # Vista previa: no depende del zoom, así no se repite al acercar o alejar.
        return min(self._zoom, zoom_for_pixels(width, height, PREVIEW_PIXELS, dpr)), True

    def _visible_tiles(self, index: int, margin: float = 0.0) -> list:
        """Teselas de la página ``index`` que se ven, con ``margin`` px de más alrededor."""
        r = self._layout.rects[index]
        dpr = self.devicePixelRatioF()
        origin = self._origin()
        left = -origin.x() - r.x - margin
        top = -origin.y() - r.y - margin
        right = left + self.viewport().width() + 2 * margin
        bottom = top + self.viewport().height() + 2 * margin
        width, height = page_pixels(*self._doc.page_sizes[index], self._zoom, dpr)
        return tiles_in_view(width, height, (left * dpr, top * dpr, right * dpr, bottom * dpr))

    def _can_paint(self, cached: _CachedImage | None, zoom: float) -> bool:
        """Hecha con este zoom y esta pantalla (aunque la página haya cambiado después)."""
        return (cached is not None and cached.zoom == zoom
                and cached.dpr == self.devicePixelRatioF())

    def _is_fresh(self, cached: _CachedImage | None, zoom: float) -> bool:
        return self._can_paint(cached, zoom) and not cached.stale

    def _pending_renders(self) -> list[tuple]:
        """Lo que falta por renderizar, por orden: las páginas visibles, sus teselas y
        una página de margen por arriba y otra por abajo."""
        visible = self._visible_pages()
        if not visible:
            return []
        pages, tiles, margin = [], [], []
        for i in [*visible, visible.start - 1, visible.stop]:
            if not 0 <= i < len(self._layout):
                continue
            zoom, tiled = self._page_image_zoom(i)
            if not self._is_fresh(self._cache.get((i, PAGE_IMAGE)), zoom):
                (pages if i in visible else margin).append((i, PAGE_IMAGE))
            if tiled and i in visible:
                tiles += [(i, t) for t in self._visible_tiles(i, TILE_MARGIN_PX)
                          if not self._is_fresh(self._cache.get((i, t)), self._zoom)]
        return pages + tiles + margin

    def _schedule_render(self, delay_ms: int = 0) -> None:
        if delay_ms > 0 or not self._render_timer.isActive():
            self._render_timer.start(delay_ms)

    def _scrolling_ms_left(self) -> int:
        """Si se está haciendo scroll, cuánto falta para darlo por parado (si no, 0)."""
        if not self._scroll_clock.isValid():
            return 0
        return max(0, SCROLL_IDLE_MS - self._scroll_clock.elapsed())

    def _expected_render_ms(self, index: int) -> float:
        return self._render_ms.get(index, self._slowest_render_ms)

    def _next_render(self, pending: list[tuple]) -> tuple | None:
        """Lo siguiente que dibujar. Mientras se hace scroll, solo lo rápido."""
        if not pending:
            return None
        if self._scrolling_ms_left() == 0:
            return pending[0]
        return next((key for key in pending
                     if self._expected_render_ms(key[0]) <= SLOW_RENDER_MS), None)

    def _render_next(self) -> None:
        if self._doc is None:
            return
        pending = self._pending_renders()
        key = self._next_render(pending)
        if key is not None:
            pending.remove(key)
            index, tile = key
            dpr = self.devicePixelRatioF()
            if tile is PAGE_IMAGE:
                zoom, clip = self._page_image_zoom(index)[0], None
            else:
                zoom = self._zoom
                clip = tile_rect(tile, *page_pixels(*self._doc.page_sizes[index], zoom, dpr))
            started = time.perf_counter()
            page = self._doc.render_page(index, zoom, dpr, night=self._night, clip=clip)
            image = QImage(page.samples, page.width, page.height, page.stride,
                           QImage.Format_RGB888).copy()
            self._note_render_time(index, (time.perf_counter() - started) * 1000)
            image.setDevicePixelRatio(dpr)
            self._store(key, _CachedImage(zoom, dpr, image, page.x, page.y))
            self.viewport().update()
        # Los trazos recién terminados ya forman parte de la imagen cuando su página
        # no tiene nada pendiente.
        waiting = {i for i, _ in pending}
        self._pending_strokes = [s for s in self._pending_strokes if s.page in waiting]
        if key is not None and pending:
            self._schedule_render()
        elif pending:  # solo quedan páginas lentas: cuando pare el scroll
            self._schedule_render(self._scrolling_ms_left() + 1)

    def _note_render_time(self, index: int, ms: float) -> None:
        self._render_ms[index] = ms
        self._slowest_render_ms = max(self._slowest_render_ms, ms)

    def _store(self, key: tuple, cached: _CachedImage) -> None:
        """Guarda una imagen y, si se pasa de ``CACHE_BYTES``, tira las menos usadas."""
        self._drop(key)
        self._cache[key] = cached
        self._cache_bytes += cached.size_bytes
        # Las teselas de otro zoom o de otra pantalla ya no se pueden pintar.
        for other in [k for k, c in self._cache.items()
                      if k[1] is not PAGE_IMAGE and not self._can_paint(c, self._zoom)]:
            self._drop(other)
        while self._cache_bytes > CACHE_BYTES and len(self._cache) > 1:
            self._drop(next(iter(self._cache)))

    def _drop(self, key: tuple) -> None:
        cached = self._cache.pop(key, None)
        if cached is not None:
            self._cache_bytes -= cached.size_bytes

    def _paint_tiles(self, painter: QPainter, index: int, target: QRectF) -> None:
        """Teselas nítidas encima de la vista previa. Van 1:1 y con la esquina de la
        página en un píxel físico exacto, así no se ven costuras entre ellas."""
        dpr = self.devicePixelRatioF()
        x0, y0 = round(target.x() * dpr), round(target.y() * dpr)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        for tile in self._visible_tiles(index):
            key = (index, tile)
            cached = self._cache.get(key)
            if self._can_paint(cached, self._zoom):
                self._cache.move_to_end(key)
                painter.drawImage(QPointF((x0 + cached.x) / dpr, (y0 + cached.y) / dpr),
                                  cached.image)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)

    # ---- Eventos de Qt -----------------------------------------------------

    def paintEvent(self, event) -> None:
        painter = QPainter(self.viewport())
        background = self._background()
        painter.fillRect(self.viewport().rect(), background)

        if self._doc is None:
            painter.setPen(QColor("#808080"))
            painter.drawText(self.viewport().rect(), Qt.AlignCenter,
                             "Abre un PDF con Ctrl+O o arrástralo aquí")
            painter.end()
            return

        origin = self._origin()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        for i in self._visible_pages():
            r = self._layout.rects[i]
            target = QRectF(r.x + origin.x(), r.y + origin.y(), r.width, r.height)
            # Sombra: varias capas cada vez más anchas y transparentes, algo desplazadas abajo.
            painter.setPen(Qt.NoPen)
            for spread, alpha in SHADOW:
                painter.setBrush(QColor(0, 0, 0, alpha))
                painter.drawRoundedRect(target.adjusted(-spread, -spread + 1, spread,
                                                        spread + 1), spread, spread)
            painter.setPen(QPen(NIGHT_BORDER if self._night else BORDER, 1))
            painter.setBrush(NIGHT_PAPER if self._night else Qt.white)
            painter.drawRect(target.adjusted(-0.5, -0.5, 0.5, 0.5))
            cached = self._cache.get((i, PAGE_IMAGE))
            if cached is not None:
                # Si el zoom ha cambiado, se ve la imagen vieja reescalada hasta re-renderizar.
                painter.drawImage(target, cached.image)
                self._cache.move_to_end((i, PAGE_IMAGE))
            if self._page_image_zoom(i)[1]:
                self._paint_tiles(painter, i, target)
            self._paint_hits(painter, i, origin)
        self._paint_selection(painter, origin)
        self._paint_annotation_feedback(painter, origin)
        self._paint_strokes(painter, origin)
        painter.end()

        if not self._render_timer.isActive() and self._pending_renders():
            self._schedule_render()

    def _paint_hits(self, painter: QPainter, page: int, origin: QPointF) -> None:
        if self._search is None:
            return
        for index, hit in self._search.hits_on_page(page):
            rect = self._hit_rect(hit, origin).adjusted(-1, -1, 1, 1)
            if index == self._search.current:
                painter.setPen(QPen(CURRENT_HIT_BORDER, 1.5))
                painter.setBrush(CURRENT_HIT_FILL)
            else:
                painter.setPen(Qt.NoPen)
                painter.setBrush(HIT_FILL)
            painter.drawRect(rect)
        painter.setPen(QPen(NIGHT_BORDER if self._night else BORDER, 1))
        painter.setBrush(NIGHT_PAPER if self._night else Qt.white)

    def _paint_selection(self, painter: QPainter, origin: QPointF) -> None:
        if self._selection is None:
            return
        visible = self._visible_pages()
        painter.setPen(Qt.NoPen)
        painter.setBrush(SELECTION_FILL)
        for part in self._selection.parts:
            if part.page in visible:
                for x0, y0, x1, y1 in part.rects:
                    painter.drawRect(self._hit_rect(SearchHit(part.page, x0, y0, x1, y1),
                                                    origin))

    def _paint_annotation_feedback(self, painter: QPainter, origin: QPointF) -> None:
        """Contorno de la anotación marcada, su «fantasma» al moverla y el cuadro nuevo."""
        pen = QPen(ANNOT_OUTLINE, 1.5, Qt.DashLine)
        info = self._selected_annot
        if info is not None and info.page in self._visible_pages():
            rect = self._hit_rect(SearchHit(info.page, *info.rect), origin)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawRect(rect.adjusted(-2, -2, 2, 2))
            if self._drag == _Drag.MOVE_ANNOT and self._drag_content is not None:
                painter.setBrush(ANNOT_GHOST_FILL)
                painter.drawRect(rect.translated(self._drag_content - self._press_content))
            if self._drag == _Drag.RESIZE_ANNOT and self._drag_content is not None:
                painter.setBrush(ANNOT_GHOST_FILL)
                corner = rect.bottomRight() + (self._drag_content - self._press_content)
                painter.drawRect(QRectF(rect.topLeft(), corner).normalized())
            handle = self._resize_handle(origin)
            if handle is not None and self._drag != _Drag.RESIZE_ANNOT:
                painter.setPen(QPen(ANNOT_OUTLINE, 1))
                painter.setBrush(Qt.white)
                painter.drawRect(handle)
        if self._drag == _Drag.NEW_BOX and self._drag_content is not None:
            painter.setPen(pen)
            painter.setBrush(ANNOT_GHOST_FILL)
            painter.drawRect(QRectF(self._press_content + origin,
                                    self._drag_content + origin).normalized())

    def _paint_strokes(self, painter: QPainter, origin: QPointF) -> None:
        strokes = self._pending_strokes + ([self._stroke] if self._stroke else [])
        if not strokes:
            return
        visible = self._visible_pages()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setBrush(Qt.NoBrush)
        for stroke in strokes:
            if stroke.page not in visible or not stroke.points:
                continue
            color = night_color(stroke.color) if self._night else stroke.color
            pen = QPen(QColor.fromRgbF(*color),
                       points_to_pixels(stroke.width, self._zoom),
                       Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            painter.setPen(pen)
            points = [QPointF(*self._layout.from_document(DocumentPoint(stroke.page, x, y)))
                      + origin for x, y in stroke.points]
            if len(points) == 1:
                painter.drawPoint(points[0])
                continue
            path = QPainterPath(points[0])
            for point in points[1:]:
                path.lineTo(point)
            painter.drawPath(path)

    # ---- Lápiz y goma (ratón y lápiz táctil usan el mismo código) ---------

    def _clamped_page_point(self, page: int, content: QPointF) -> tuple[float, float]:
        """Como ``_page_point``, pero sin salirse de la página."""
        x, y = self._page_point(page, content)
        width, height = self._doc.page_sizes[page]
        return (min(max(x, 0.0), width), min(max(y, 0.0), height))

    def _begin_stroke(self, pos: QPointF) -> None:
        content = self._content_pos(pos)
        page = self._layout.page_at_y(content.y())  # el trazo se queda en esta página
        self._stroke = _Stroke(page, [self._clamped_page_point(page, content)],
                               self._pen_color, self._pen_width)
        self._drag = _Drag.INK
        self.viewport().update()

    def _extend_stroke(self, pos: QPointF) -> None:
        stroke = self._stroke
        if stroke is None:
            return
        x, y = self._clamped_page_point(stroke.page, self._content_pos(pos))
        last_x, last_y = stroke.points[-1]
        step = pixels_to_points(INK_MIN_STEP_PX, self._zoom)
        if abs(x - last_x) + abs(y - last_y) >= step:
            stroke.points.append((x, y))
            self.viewport().update()

    def _finish_stroke(self) -> None:
        stroke, self._stroke = self._stroke, None
        self._drag = _Drag.NONE
        if stroke is None:
            return
        # Se sigue viendo hasta que la página se renderiza de nuevo con la anotación.
        self._pending_strokes.append(stroke)
        self.inkRequested.emit(stroke.page, list(stroke.points))
        self.refresh_page(stroke.page)

    def _erase_to(self, pos: QPointF) -> None:
        """Borra lo que toca la goma desde su posición anterior hasta ``pos``.

        Se comprueba todo el recorrido, no solo los puntos: aunque el ratón vaya
        rápido y salte de un punto a otro, no se escapa ningún trazo.
        """
        content = self._content_pos(pos)
        page = self._layout.page_at_y(content.y())
        start = self._erase_last if self._erase_last is not None else content
        self._erase_last = content
        self.eraseRequested.emit(page, self._page_point(page, start),
                                 self._page_point(page, content),
                                 pixels_to_points(ERASER_RADIUS_PX, self._zoom))

    def _begin_pen_tool(self, tool: Tool, pos: QPointF) -> None:
        self.setFocus()
        if tool == Tool.PEN:
            self._begin_stroke(pos)
        else:
            self._drag = _Drag.ERASE
            self._erase_last = None
            self.eraseStarted.emit()
            self._erase_to(pos)

    def _continue_pen_tool(self, pos: QPointF) -> None:
        if self._drag == _Drag.INK:
            self._extend_stroke(pos)
        elif self._drag == _Drag.ERASE:
            self._erase_to(pos)

    def _end_pen_tool(self) -> None:
        if self._drag == _Drag.INK:
            self._finish_stroke()
        else:
            self._stop_erasing()

    def _stop_erasing(self) -> None:
        if self._drag == _Drag.ERASE:
            self._drag = _Drag.NONE
            self._erase_last = None
            self.eraseFinished.emit()

    def viewportEvent(self, event) -> bool:
        kind = event.type()
        if kind in TABLET_EVENTS and self._tablet_event(event):
            return True
        if kind == QEvent.Gesture:
            pinch = event.gesture(Qt.PinchGesture)
            if pinch is not None:
                center = self.viewport().mapFromGlobal(pinch.centerPoint().toPoint())
                self.pinch(pinch.state(), pinch.totalScaleFactor(), QPointF(center))
                event.accept(pinch)
                return True
        if (kind == QEvent.NativeGesture
                and event.gestureType() == Qt.ZoomNativeGesture):
            # Touchpads que mandan el pellizco como gesto (el resto lo manda como
            # Ctrl + rueda, ver wheelEvent). ``value`` es cuánto crece en este paso.
            if self._doc is not None:
                self.set_zoom(self._zoom * (1 + event.value()), anchor=event.position())
            event.accept()
            return True
        return super().viewportEvent(event)

    def pinch(self, state, total_scale: float, center: QPointF) -> None:
        """Pellizco en la pantalla táctil: ``total_scale`` es cuánto ha crecido la
        distancia entre los dedos desde que empezó; el zoom crece igual, con el
        punto entre los dedos quieto."""
        if self._doc is None:
            return
        if state == Qt.GestureStarted or self._pinch_start_zoom is None:
            self._cancel_gesture()  # el primer dedo pudo empezar a seleccionar
            self._pinch_start_zoom = self._zoom
        if total_scale > 0:
            self.set_zoom(self._pinch_start_zoom * total_scale, anchor=center)
        if state in (Qt.GestureFinished, Qt.GestureCanceled):
            self._pinch_start_zoom = None

    def _cancel_gesture(self) -> None:
        """Olvida un arrastre a medias (sin crear nada)."""
        if self._drag == _Drag.ERASE:
            self._stop_erasing()
        self._drag = _Drag.NONE
        self._stroke = None
        self._press_page = -1
        self._drag_content = None
        self.viewport().update()

    def _tablet_event(self, event) -> bool:
        """Lápiz táctil. Devuelve True si lo gestiona; si no, Qt lo convierte en ratón.

        Con el lápiz se usan directamente sus eventos: llegan con más precisión
        que los del ratón y así sabemos si se usa la punta de goma, que borra
        aunque esté elegida otra herramienta.
        """
        if self._doc is None or not len(self._layout):
            return False
        kind = event.type()
        if kind == QEvent.TabletPress:
            if event.button() != Qt.LeftButton:  # botón lateral: como clic derecho
                return False
            eraser_tip = event.pointerType() == QPointingDevice.PointerType.Eraser
            tool = Tool.ERASER if eraser_tip else self._tool
            if tool not in (Tool.PEN, Tool.ERASER):
                return False
            self._tablet_active = True
            self._begin_pen_tool(tool, event.position())
        elif not self._tablet_active:
            return False  # el lápiz pasa por encima sin tocar, o es otra herramienta
        elif kind == QEvent.TabletMove:
            self._continue_pen_tool(event.position())
        else:
            self._tablet_active = False
            self._end_pen_tool()
        event.accept()
        return True

    # ---- Ratón -------------------------------------------------------------

    def _content_pos(self, pos: QPointF) -> QPointF:
        return pos - self._origin()

    def _page_point(self, page: int, content: QPointF) -> tuple[float, float]:
        """Punto del contenido en puntos PDF de ``page`` (página tal como se ve)."""
        point = self._layout.to_page(page, content.x(), content.y())
        return (point.x, point.y)

    def _resize_handle(self, origin: QPointF) -> QRectF | None:
        """Asa de la esquina inferior derecha del cuadro de texto marcado (en el viewport)."""
        info = self._selected_annot
        if info is None or not info.resizable or info.page not in self._visible_pages():
            return None
        corner = self._hit_rect(SearchHit(info.page, *info.rect), origin).bottomRight()
        corner += QPointF(2, 2)  # sobre el contorno discontinuo, que va 2 px por fuera
        half = RESIZE_HANDLE_PX / 2
        return QRectF(corner.x() - half, corner.y() - half, RESIZE_HANDLE_PX, RESIZE_HANDLE_PX)

    def _over_resize_handle(self, pos: QPointF) -> bool:
        handle = self._resize_handle(self._origin())
        return handle is not None and handle.adjusted(-3, -3, 3, 3).contains(pos)

    def _annotation_under(self, pos: QPointF, movable_only: bool) -> AnnotationInfo | None:
        if self._doc is None or not len(self._layout):
            return None
        content = self._content_pos(pos)
        page = self._layout.page_at_y(content.y())
        return self._doc.annotation_at(page, self._page_point(page, content),
                                       movable_only=movable_only)

    def _update_drag_selection(self, pos: QPointF) -> None:
        start = self._press_content
        end = self._content_pos(pos)
        if (end - start).manhattanLength() < DRAG_THRESHOLD_PX:
            return
        # Puede seguir en otras páginas: hasta la que hay bajo el ratón.
        end_page = self._layout.page_at_y(end.y())
        a = self._layout.to_page(self._press_page, start.x(), start.y())
        b = self._layout.to_page(end_page, end.x(), end.y())
        self._set_selection(self._doc.select_range(self._press_page, (a.x, a.y),
                                                   end_page, (b.x, b.y)))

    def _set_selection(self, selection: Selection | None) -> None:
        if selection != self._selection:
            self._selection = selection
            self.viewport().update()
            self.selectionChanged.emit(selection is not None)
        self._place_selection_bar()

    def _select_at(self, pos: QPointF, line: bool) -> bool:
        """Doble clic (palabra) o triple clic (línea). True si había texto ahí."""
        content = self._content_pos(pos)
        page = self._layout.page_at_y(content.y())
        point = self._page_point(page, content)
        found = (self._doc.select_line if line else self._doc.select_word)(page, point)
        if found is not None:
            self.select_annotation(None)
            self._set_selection(found)
        return found is not None

    def _is_triple_click(self, pos: QPointF) -> bool:
        if self._double_click_pos is None or not self._double_click_timer.isValid():
            return False
        near = (pos - self._double_click_pos).manhattanLength() <= 2 * DRAG_THRESHOLD_PX
        quick = (self._double_click_timer.elapsed()
                 <= QGuiApplication.styleHints().mouseDoubleClickInterval())
        return near and quick

    def mousePressEvent(self, event) -> None:
        if self._doc is None or not len(self._layout) or self._tablet_active:
            super().mousePressEvent(event)
            return
        if event.button() == Qt.RightButton:
            self._show_context_menu(event)
            return
        if event.button() != Qt.LeftButton:
            super().mousePressEvent(event)
            return
        if self._tool in (Tool.PEN, Tool.ERASER):
            self._begin_pen_tool(self._tool, event.position())
            event.accept()
            return
        self.setFocus()
        if self._tool == Tool.SELECT and self._is_triple_click(event.position()):
            self._double_click_pos = None
            if self._select_at(event.position(), line=True):
                event.accept()
                return
        self._press_content = self._content_pos(event.position())
        self._drag_content = None
        self._press_page = self._layout.page_at_y(self._press_content.y())
        if self._tool == Tool.NOTE:
            self._drag = _Drag.NEW_NOTE
        elif self._tool == Tool.TEXT_BOX:
            self._drag = _Drag.NEW_BOX
        elif self._over_resize_handle(event.position()):
            self._press_page = self._selected_annot.page
            self._drag = _Drag.RESIZE_ANNOT
        else:
            self.clear_selection()
            annot = self._annotation_under(event.position(), movable_only=True)
            self.select_annotation(annot)
            if annot is not None:
                self._press_page = annot.page
                self._drag = _Drag.MOVE_ANNOT
            else:
                self._drag = _Drag.TEXT
        event.accept()

    def mouseMoveEvent(self, event) -> None:
        if self._drag == _Drag.NONE or not (event.buttons() & Qt.LeftButton):
            self._update_hover_cursor(event.position())
            super().mouseMoveEvent(event)
            return
        # Si se arrastra fuera de la vista, desplazamos para poder seguir.
        y = event.position().y()
        vbar = self.verticalScrollBar()
        if y < 0:
            vbar.setValue(vbar.value() - AUTOSCROLL_STEP_PX)
        elif y > self.viewport().height():
            vbar.setValue(vbar.value() + AUTOSCROLL_STEP_PX)
        if self._drag in (_Drag.INK, _Drag.ERASE):
            self._continue_pen_tool(event.position())
        elif self._drag == _Drag.TEXT:
            self._update_drag_selection(event.position())
        elif self._drag in (_Drag.MOVE_ANNOT, _Drag.NEW_BOX, _Drag.RESIZE_ANNOT):
            self._drag_content = self._content_pos(event.position())
            self.viewport().update()
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.LeftButton or self._drag == _Drag.NONE:
            super().mouseReleaseEvent(event)
            return
        if self._drag in (_Drag.INK, _Drag.ERASE):
            if not self._tablet_active:
                self._end_pen_tool()
            event.accept()
            return
        drag, self._drag = self._drag, _Drag.NONE
        page = self._press_page
        self._press_page = -1
        end = self._content_pos(event.position())
        moved = (end - self._press_content).manhattanLength() >= DRAG_THRESHOLD_PX
        self._drag_content = None
        self.viewport().update()

        if drag == _Drag.TEXT:
            self._press_page = page  # _update_drag_selection la necesita
            self._update_drag_selection(event.position())
            self._press_page = -1
            self._place_selection_bar()
        elif drag == _Drag.MOVE_ANNOT and moved and self._selected_annot is not None:
            delta = end - self._press_content
            self.moveRequested.emit(page, self._selected_annot.xref,
                                    pixels_to_points(delta.x(), self._zoom),
                                    pixels_to_points(delta.y(), self._zoom))
        elif drag == _Drag.RESIZE_ANNOT and moved and self._selected_annot is not None:
            info = self._selected_annot  # la esquina se mueve lo mismo que el ratón
            delta = end - self._press_content
            x0, y0, x1, y1 = info.rect
            self.resizeRequested.emit(page, info.xref, (
                x0, y0, x1 + pixels_to_points(delta.x(), self._zoom),
                y1 + pixels_to_points(delta.y(), self._zoom)))
        elif drag == _Drag.NEW_NOTE:
            self.set_tool(Tool.SELECT)  # después de crear, se vuelve al modo normal
            self.noteRequested.emit(page, *self._page_point(page, self._press_content))
        elif drag == _Drag.NEW_BOX:
            self.set_tool(Tool.SELECT)
            x0, y0 = self._page_point(page, self._press_content)
            x1, y1 = self._page_point(page, end)
            self.textBoxRequested.emit(page, (x0, y0, x1, y1))
        event.accept()

    def mouseDoubleClickEvent(self, event) -> None:
        if self._tool in (Tool.PEN, Tool.ERASER):
            self.mousePressEvent(event)  # dos trazos rápidos seguidos no son un doble clic
            return
        if event.button() == Qt.LeftButton and self._tool == Tool.SELECT:
            annot = self._annotation_under(event.position(), movable_only=True)
            if annot is not None:
                self._drag = _Drag.NONE
                self.select_annotation(annot)
                self.editRequested.emit(annot.page, annot.xref)
                event.accept()
                return
            # Doble clic en el texto: selecciona la palabra (y un clic más, la línea).
            self._drag = _Drag.NONE
            self._press_page = -1
            self._double_click_timer.start()
            self._double_click_pos = event.position()
            if self._select_at(event.position(), line=False):
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def _update_hover_cursor(self, pos: QPointF) -> None:
        if self._tool != Tool.SELECT:
            return
        if self._over_resize_handle(pos):
            self.viewport().setCursor(Qt.SizeFDiagCursor)
            return
        over = self._annotation_under(pos, movable_only=True) is not None
        self.viewport().setCursor(Qt.SizeAllCursor if over else Qt.IBeamCursor)
        # El comentario de un resaltado se ve al pasar el ratón por encima.
        annot = None if over else self._annotation_under(pos, movable_only=False)
        if annot is not None and annot.comment:
            QToolTip.showText(self.viewport().mapToGlobal(pos.toPoint()), annot.comment,
                              self.viewport())
        elif QToolTip.isVisible():
            QToolTip.hideText()

    def _show_context_menu(self, event) -> None:
        """Clic derecho: editar o borrar la anotación que hay debajo (de cualquier tipo)."""
        annot = self._annotation_under(event.position(), movable_only=False)
        menu = QMenu(self)
        if annot is not None:
            self.select_annotation(annot)
            self._add_annotation_actions(menu, annot)
        if self._selection is not None:
            if not menu.isEmpty():
                menu.addSeparator()
            menu.addAction("Copiar", self.copy_selection)
        if not menu.isEmpty():
            menu.exec(event.globalPosition().toPoint())
        event.accept()

    def _add_annotation_actions(self, menu: QMenu, annot: AnnotationInfo) -> None:
        """Editar, comentar, color, tamaño de letra y borrar, según el tipo."""
        page, xref = annot.page, annot.xref
        if annot.movable:
            menu.addAction("Editar texto…", lambda: self.editRequested.emit(page, xref))
        if annot.is_text_markup:
            menu.addAction("Editar comentario…" if annot.comment else "Añadir comentario…",
                           lambda: self.commentRequested.emit(page, xref))
        if annot.recolorable:
            colors = menu.addMenu("Color")
            for name, color in MARKUP_COLORS:
                action = colors.addAction(swatch_icon(color), name)
                action.triggered.connect(
                    lambda _=False, c=color: self.colorRequested.emit(page, xref, c))
        if annot.resizable:
            sizes = menu.addMenu("Tamaño de letra")
            for size in TEXT_BOX_FONT_SIZES:
                action = sizes.addAction(f"{size:g} pt")
                action.setCheckable(True)
                action.setChecked(abs(size - annot.font_size) < 0.01)
                action.triggered.connect(
                    lambda _=False, s=size: self.fontSizeRequested.emit(page, xref, s))
        menu.addSeparator()
        menu.addAction(f"Borrar {annot.label.lower()}",
                       lambda: self.deleteRequested.emit(page, xref))

    def scrollContentsBy(self, dx: int, dy: int) -> None:
        self._scroll_clock.start()  # las páginas lentas esperan a que pare
        self.viewport().update()
        self._update_current_page()
        self._place_selection_bar()  # la mini barra acompaña al texto seleccionado

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._fit != FitMode.NONE and self._doc is not None:
            page = self._current_page
            self._apply_zoom(self._fit_zoom())
            if self._fit == FitMode.PAGE:
                self._update_scrollbars()
                self.go_to_page(page)
        self._update_scrollbars()
        self._update_current_page()
        self._place_selection_bar()

    def wheelEvent(self, event) -> None:
        if event.modifiers() & Qt.ControlModifier:
            # El pellizco del touchpad llega así, en pasos pequeños: el zoom crece
            # poco a poco y sigue a los dedos.
            steps = event.angleDelta().y() / 120
            if steps:
                self.set_zoom(self._zoom * (WHEEL_ZOOM_FACTOR ** steps), anchor=event.position())
            event.accept()
            return
        super().wheelEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.matches(QKeySequence.Copy):
            self.copy_selection()
        elif event.key() == Qt.Key_Escape and self._tool != Tool.SELECT:
            self.set_tool(Tool.SELECT)
        elif event.key() == Qt.Key_Escape and self._selected_annot is not None:
            self.select_annotation(None)
        elif event.key() == Qt.Key_Escape and self._selection is not None:
            self.clear_selection()
        elif event.key() == Qt.Key_Delete and self._selected_annot is not None:
            info = self._selected_annot
            self.deleteRequested.emit(info.page, info.xref)
        elif (event.key() in (Qt.Key_Left, Qt.Key_Right)
              and not event.modifiers() & ~Qt.KeypadModifier
              and self.horizontalScrollBar().maximum() == 0):
            # ← → cambian de página. Si la página es más ancha que la ventana
            # (mucho zoom), siguen moviendo la vista a los lados.
            step = -1 if event.key() == Qt.Key_Left else 1
            self.go_to_page(self._current_page + step)
        elif event.key() == Qt.Key_Home:
            self.go_to_page(0)
        elif event.key() == Qt.Key_End:
            self.go_to_page(self.page_count - 1)
        else:
            super().keyPressEvent(event)
