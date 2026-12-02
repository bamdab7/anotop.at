"""Cambiar anotaciones ya hechas: color, comentario, tamaño de letra y de cuadro."""

import pymupdf
import pytest

from anotador.core.annotations import (MARKUP_COLORS, TEXT_BOX_FONT_SIZE, TEXT_BOX_MIN_SIZE,
                                       MarkupKind)
from anotador.core.document import PdfDocument

YELLOW = MARKUP_COLORS[0][1]
BLUE = MARKUP_COLORS[2][1]
RED = MARKUP_COLORS[4][1]


@pytest.fixture
def pdf(tmp_path):
    def _make(rotation=0):
        doc = pymupdf.open()
        page = doc.new_page(width=300, height=400)
        page.insert_text((20, 40), "Texto para resaltar")
        page.set_rotation(rotation)
        path = tmp_path / f"editar{rotation}.pdf"
        doc.save(path)
        doc.close()
        return path
    return _make


def reopen(doc):
    doc.save()
    path = doc.path
    doc.close()
    return PdfDocument(path)


def highlight(doc):
    words = doc._page_words(0)
    selection = doc.select_text(0, (words[0][0] + 1, words[0][1] + 1),
                                (words[-1][2] - 1, words[-1][3] - 1))
    doc.add_text_markup(selection, MarkupKind.HIGHLIGHT, YELLOW)
    return doc.annotations(0)[-1]


def same_color(a, b):
    return a is not None and all(abs(x - y) < 0.01 for x, y in zip(a, b))


def test_change_color_of_highlight_note_and_ink_and_undo(pdf):
    doc = PdfDocument(pdf())
    hl = highlight(doc)
    note = doc.add_note(0, (200, 200), "nota", YELLOW)
    ink = doc.add_ink(0, [[(50, 300), (100, 320)]], YELLOW, 2.0)
    for xref in (hl.xref, note, ink):
        doc.set_annotation_color(0, xref, BLUE)
    assert all(same_color(a.color, BLUE) for a in doc.annotations(0))
    assert doc.undo_label == "cambiar el color de dibujo"
    doc.undo()
    assert same_color(doc.annotations(0)[-1].color, YELLOW)
    doc = reopen(doc)
    assert same_color(doc.annotations(0)[0].color, BLUE)  # se guarda en el archivo
    doc.close()


def test_change_color_of_text_box_keeps_text_and_font(pdf):
    doc = PdfDocument(pdf())
    xref = doc.add_text_box(0, (50, 100, 200, 160), "caja", YELLOW)
    doc.set_annotation_text(0, xref, "caja", font_size=18)
    before = doc.annotations(0)[0]
    doc.set_annotation_color(0, xref, BLUE)
    after = doc.annotations(0)[0]
    assert after.color != before.color
    assert (after.text, after.font_size) == ("caja", 18)
    doc.close()


def test_comment_on_highlight_is_separate_from_marked_text(pdf):
    doc = PdfDocument(pdf())
    hl = highlight(doc)
    assert (hl.text, hl.comment) == ("Texto para resaltar", "")
    doc.set_annotation_text(0, hl.xref, "Muy importante")
    assert doc.undo_label == "editar comentario"
    doc = reopen(doc)
    [hl] = doc.annotations(0)
    assert (hl.text, hl.comment) == ("Texto para resaltar", "Muy importante")
    doc.set_annotation_text(0, hl.xref, "")  # vaciarlo quita el comentario
    assert doc.annotations(0)[0].comment == ""
    doc.close()


def test_text_box_font_size(pdf):
    doc = PdfDocument(pdf())
    xref = doc.add_text_box(0, (50, 100, 200, 160), "caja", YELLOW)
    assert doc.annotations(0)[0].font_size == TEXT_BOX_FONT_SIZE
    doc.set_annotation_text(0, xref, "caja más grande", font_size=24)
    doc = reopen(doc)
    box = doc.annotations(0)[0]
    assert (box.text, box.font_size) == ("caja más grande", 24)
    doc.set_annotation_text(0, box.xref, "otra")  # sin tamaño: se conserva
    assert doc.annotations(0)[0].font_size == 24
    doc.close()


@pytest.mark.parametrize("rotation", [0, 90, 180, 270])
def test_resize_text_box(pdf, rotation):
    doc = PdfDocument(pdf(rotation))
    xref = doc.add_text_box(0, (50, 60, 150, 110), "caja", YELLOW)
    doc.resize_text_box(0, xref, (50, 60, 220, 180))
    box = doc.annotations(0)[0]
    assert box.rect == pytest.approx((50, 60, 220, 180), abs=0.5)
    assert box.text == "caja"
    doc.undo()
    assert doc.annotations(0)[0].rect == pytest.approx((50, 60, 150, 110), abs=0.5)
    doc.close()


def test_resize_text_box_stays_inside_page_and_has_minimum_size(pdf):
    doc = PdfDocument(pdf())
    xref = doc.add_text_box(0, (50, 60, 150, 110), "caja", YELLOW)
    doc.resize_text_box(0, xref, (50, 60, 900, 61))  # muy ancho y casi sin alto
    x0, y0, x1, y1 = doc.annotations(0)[0].rect
    assert x1 <= 300.5
    assert y1 - y0 >= TEXT_BOX_MIN_SIZE - 0.5
    doc.close()


def test_only_text_boxes_can_be_resized(pdf):
    doc = PdfDocument(pdf())
    note = doc.add_note(0, (100, 100), "nota", RED)
    with pytest.raises(ValueError):
        doc.resize_text_box(0, note, (0, 0, 100, 100))
    doc.close()


def test_changing_font_size_keeps_leading_and_trailing_spaces(pdf):
    doc = PdfDocument(pdf())
    text = "\n  título\ncon sangría  \n"
    xref = doc.add_text_box(0, (50, 100, 250, 200), text, YELLOW)
    doc.set_annotation_text(0, xref, None, font_size=20)  # el texto no se toca
    doc = reopen(doc)
    box = doc.annotations(0)[0]
    assert box.font_size == 20
    raw = doc._doc[0].load_annot(box.xref).info["content"]
    assert raw.replace("\r", "\n") == text
    doc.close()
