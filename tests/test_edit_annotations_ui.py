"""Clic derecho y asa de tamaño sobre anotaciones ya hechas (Qt en modo «offscreen»)."""

import pymupdf
import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QMenu

from anotador.core.annotations import MARKUP_COLORS, MarkupKind

YELLOW = MARKUP_COLORS[0][1]
BLUE = MARKUP_COLORS[2][1]


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(900, 900)
    win.show()
    QApplication.processEvents()
    yield win
    win._closing_for_update = True
    win.close()


@pytest.fixture
def doc(window, tmp_path):
    pdf = pymupdf.open()
    page = pdf.new_page(width=300, height=400)
    page.insert_text((20, 40), "Texto para resaltar")
    path = tmp_path / "editar.pdf"
    pdf.save(path)
    pdf.close()
    window.open_file(path)
    window.view.set_zoom(1.0)
    QApplication.processEvents()
    return window.view.document


def menu_texts(view, info):
    menu = QMenu()
    view._add_annotation_actions(menu, info)
    return [a.text() for a in menu.actions() if not a.isSeparator()]


def test_context_menu_depends_on_the_kind(window, doc):
    words = doc._page_words(0)
    doc.add_text_markup(doc.select_text(0, (words[0][0] + 1, words[0][1] + 1),
                                        (words[-1][2] - 1, words[-1][3] - 1)),
                        MarkupKind.HIGHLIGHT, YELLOW)
    doc.add_text_box(0, (50, 100, 200, 160), "caja", YELLOW)
    highlight, box = doc.annotations(0)
    assert menu_texts(window.view, highlight) == ["Añadir comentario…", "Color",
                                                  "Borrar resaltado"]
    assert menu_texts(window.view, box) == ["Editar texto…", "Color", "Tamaño de letra",
                                            "Borrar cuadro de texto"]


def test_choosing_a_color_changes_the_annotation(window, doc):
    xref = doc.add_note(0, (100, 100), "nota", YELLOW)
    [note] = doc.annotations(0)
    menu = QMenu()
    window.view._add_annotation_actions(menu, note)
    colors = next(a.menu() for a in menu.actions() if a.text() == "Color")
    next(a for a in colors.actions() if a.text() == "Azul").trigger()
    [note] = doc.annotations(0)
    assert note.xref == xref
    assert all(abs(a - b) < 0.01 for a, b in zip(note.color, BLUE))
    assert window.act_save.isEnabled()


def _mouse(view, kind, pos, buttons):
    event = QMouseEvent(kind, pos, view.viewport().mapToGlobal(pos.toPoint()),
                        Qt.LeftButton, buttons, Qt.NoModifier)
    QApplication.sendEvent(view.viewport(), event)


def test_dragging_the_corner_resizes_a_text_box(window, doc):
    doc.add_text_box(0, (50, 100, 150, 150), "caja", YELLOW)
    window._page_changed(0)
    view = window.view
    view.select_annotation(doc.annotations(0)[0])
    start = view._resize_handle(view._origin()).center()
    end = start + QPointF(80, 40)  # al 100 %, 1 punto = 4/3 de píxel: 60 x 30 puntos
    _mouse(view, QEvent.MouseButtonPress, start, Qt.LeftButton)
    _mouse(view, QEvent.MouseMove, end, Qt.LeftButton)
    _mouse(view, QEvent.MouseButtonRelease, end, Qt.NoButton)
    x0, y0, x1, y1 = doc.annotations(0)[0].rect
    assert (x0, y0) == pytest.approx((50, 100), abs=1)
    assert (x1, y1) == pytest.approx((150 + 60, 150 + 30), abs=1)
    assert doc.undo_label == "cambiar el tamaño del cuadro de texto"


def test_font_size_from_the_menu_keeps_spaces_and_line_breaks(window, doc):
    text = "\n  sangría\nfinal  \n"
    xref = doc.add_text_box(0, (40, 80, 240, 200), text, YELLOW)
    window.view.fontSizeRequested.emit(0, xref, 22.0)  # lo que lanza el clic derecho
    box = doc.annotations(0)[0]
    assert box.font_size == 22
    assert doc._doc[0].load_annot(box.xref).info["content"].replace("\r", "\n") == text
    window.undo()
    assert doc.annotations(0)[0].font_size != 22
