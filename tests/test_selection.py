"""Selección entre varias páginas, doble clic (palabra) y triple clic (línea)."""

import pymupdf
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent

from anotador.core.annotations import MARKUP_COLORS, MarkupKind
from anotador.core.document import PdfDocument
from anotador.core.layout import DocumentPoint

YELLOW = MARKUP_COLORS[0][1]


@pytest.fixture
def pages_pdf(tmp_path):
    """Cuatro páginas pequeñas con dos líneas cada una; la tercera, sin texto."""

    def _make(rotation=0):
        doc = pymupdf.open()
        for i in range(4):
            page = doc.new_page(width=300, height=200)
            if i != 2:
                page.insert_text((20, 60), f"Alfa beta gamma {i + 1}")
                page.insert_text((20, 90), f"Delta épsilon {i + 1}")
            page.set_rotation(rotation)
        path = tmp_path / f"paginas{rotation}.pdf"
        doc.save(path)
        doc.close()
        return PdfDocument(path)

    return _make


def center(doc, page, word):
    """Centro visible de una palabra de la página."""
    hit = next(h for h in doc.search_page(page, word))
    return ((hit.x0 + hit.x1) / 2, (hit.y0 + hit.y1) / 2)


# ---- Núcleo ---------------------------------------------------------------------

def test_selection_continues_on_the_next_pages(pages_pdf):
    doc = pages_pdf()
    sel = doc.select_range(0, center(doc, 0, "gamma"), 3, center(doc, 3, "beta"))
    assert sel.pages == (0, 1, 3)  # la página sin texto no cuenta
    assert sel.text == ("gamma 1\nDelta épsilon 1\n"
                        "Alfa beta gamma 2\nDelta épsilon 2\n"
                        "Alfa beta")


def test_dragging_upwards_gives_the_same_selection(pages_pdf):
    doc = pages_pdf()
    down = doc.select_range(0, center(doc, 0, "gamma"), 1, center(doc, 1, "Delta"))
    up = doc.select_range(1, center(doc, 1, "Delta"), 0, center(doc, 0, "gamma"))
    assert up == down


def test_same_page_range_is_like_before(pages_pdf):
    doc = pages_pdf()
    sel = doc.select_range(1, center(doc, 1, "beta"), 1, center(doc, 1, "Delta"))
    assert sel.pages == (1,)
    assert sel.text == "beta gamma 2\nDelta"
    assert doc.select_range(2, (10, 10), 2, (50, 50)) is None  # página sin texto


@pytest.mark.parametrize("rotation", [0, 90])
def test_markup_across_pages_is_one_undo_step(pages_pdf, rotation):
    doc = pages_pdf(rotation)
    sel = doc.select_range(0, center(doc, 0, "Delta"), 1, center(doc, 1, "beta"))
    doc.add_text_markup(sel, MarkupKind.HIGHLIGHT, YELLOW)
    assert [a.text for a in doc.annotations(0)] == ["Delta épsilon 1"]
    assert [a.text for a in doc.annotations(1)] == ["Alfa beta"]
    step = doc.undo()
    assert step.pages == (0, 1)
    assert doc.annotations(0) == [] and doc.annotations(1) == []


@pytest.mark.parametrize("rotation", [0, 90])
def test_word_and_line_under_the_pointer(pages_pdf, rotation):
    doc = pages_pdf(rotation)
    point = center(doc, 1, "beta")
    assert doc.select_word(1, point).text == "beta"
    assert doc.select_line(1, point).text == "Alfa beta gamma 2"
    assert doc.select_word(1, (5, 5)) is None  # en el margen no hay nada
    assert doc.select_line(2, (100, 100)) is None


# ---- Con el ratón ---------------------------------------------------------------

@pytest.fixture
def view(qapp, tmp_path, monkeypatch, pages_pdf):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from PySide6.QtWidgets import QApplication
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(900, 1100)
    win.show()
    win.open_file(pages_pdf().path)
    win.view.set_zoom(1.0)
    QApplication.processEvents()
    yield win.view
    win._closing_for_update = True
    win.close()


def at(view, page, word):
    """Posición en la vista del centro de una palabra."""
    x, y = view._layout.from_document(DocumentPoint(page, *center(view.document, page, word)))
    return QPointF(x, y) + view._origin()


def mouse(view, kind, pos, button=Qt.LeftButton, buttons=Qt.LeftButton):
    from PySide6.QtWidgets import QApplication
    event = QMouseEvent(kind, pos, view.viewport().mapToGlobal(pos.toPoint()),
                        button, buttons, Qt.NoModifier)
    QApplication.sendEvent(view.viewport(), event)


def test_dragging_selects_across_pages(view):
    mouse(view, QEvent.MouseButtonPress, at(view, 0, "Delta"))
    mouse(view, QEvent.MouseMove, at(view, 1, "beta"))
    mouse(view, QEvent.MouseButtonRelease, at(view, 1, "beta"), buttons=Qt.NoButton)
    assert view.selection.pages == (0, 1)
    assert view.selection.text == "Delta épsilon 1\nAlfa beta"


def test_highlighting_a_selection_across_pages(view):
    window = view.window()
    mouse(view, QEvent.MouseButtonPress, at(view, 0, "Delta"))
    mouse(view, QEvent.MouseMove, at(view, 1, "beta"))
    mouse(view, QEvent.MouseButtonRelease, at(view, 1, "beta"), buttons=Qt.NoButton)
    window._add_markup(MarkupKind.HIGHLIGHT)
    assert view.selection is None
    assert len(view.document.annotations(0)) == len(view.document.annotations(1)) == 1
    assert view.document.undo_label == "añadir resaltado"


def test_double_click_selects_a_word_and_triple_click_the_line(view):
    pos = at(view, 1, "beta")
    mouse(view, QEvent.MouseButtonPress, pos)
    mouse(view, QEvent.MouseButtonRelease, pos, buttons=Qt.NoButton)
    mouse(view, QEvent.MouseButtonDblClick, pos)
    mouse(view, QEvent.MouseButtonRelease, pos, buttons=Qt.NoButton)
    assert view.selection.text == "beta"
    mouse(view, QEvent.MouseButtonPress, pos)  # tercer clic, enseguida
    mouse(view, QEvent.MouseButtonRelease, pos, buttons=Qt.NoButton)
    assert view.selection.text == "Alfa beta gamma 2"
    # Un clic más (ya no es triple): la selección se quita, como siempre.
    mouse(view, QEvent.MouseButtonPress, pos)
    mouse(view, QEvent.MouseButtonRelease, pos, buttons=Qt.NoButton)
    assert view.selection is None
