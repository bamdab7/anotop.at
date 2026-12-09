"""Fuentes con un ascender y un descender absurdos (p. ej. la Cambria de Word).

Word copia en el descriptor de la fuente (``/Ascent`` y ``/Descent``) el recuadro de la fuente
entera: en Cambria, 3117 y -2464. MuPDF fabrica con ellos la caja de cada letra, que sale 5,6
veces más alta que el texto y se mete en las líneas de al lado.
"""

import hashlib
import re

import pymupdf
import pymupdf.mupdf as mupdf
import pytest

from anotador.core.annotations import MARKUP_COLORS, MarkupKind
from anotador.core.document import PdfDocument
from anotador.core.font_metrics import TYPICAL_ASCENT, TYPICAL_DESCENT, fix_font_metrics

YELLOW = MARKUP_COLORS[0][1]
SIZE = 10.0
LINE_1, LINE_2 = "Alfa beta gamma", "Delta epsilon"
BASELINE_1, BASELINE_2 = 60, 80  # 20 pt entre líneas: más de lo que mide una caja normal
CAMBRIA = (3117, -2464)

DESCRIPTOR = ("<</Type/FontDescriptor/FontName/Helvetica/Flags 32/Ascent {}/Descent {}"
              "/CapHeight 700/ItalicAngle 0/StemV 80/FontBBox[-166 -225 1000 931]>>")


def _set_descriptor(doc, font_xref, ascent, descent):
    """Pone al descriptor (un objeto aparte, como en cualquier PDF) esos valores."""
    xref = doc.get_new_xref()
    doc.update_object(xref, DESCRIPTOR.format(ascent, descent))
    doc.xref_set_key(font_xref, "FontDescriptor", f"{xref} 0 R")
    return xref


@pytest.fixture
def metrics_pdf(tmp_path):
    """Un PDF de dos líneas cuya fuente declara ese ascender y descender."""

    def _make(ascent, descent, name="metricas.pdf"):
        doc = pymupdf.open()
        page = doc.new_page(width=300, height=200)
        page.insert_text((20, BASELINE_1), LINE_1, fontname="helv", fontsize=SIZE)
        page.insert_text((20, BASELINE_2), LINE_2, fontname="helv", fontsize=SIZE)
        _set_descriptor(doc, page.get_fonts()[0][0], ascent, descent)
        path = tmp_path / name
        doc.save(path)
        doc.close()
        return path

    return _make


def height(rect):
    return rect[3] - rect[1]


def center(doc, word):
    hit = doc.search_page(0, word)[0]
    return ((hit.x0 + hit.x1) / 2, (hit.y0 + hit.y1) / 2)


# ---- El fallo: cajas gigantes -------------------------------------------------

def test_box_of_a_word_is_as_tall_as_a_line_not_five_lines(metrics_pdf):
    doc = PdfDocument(metrics_pdf(*CAMBRIA))
    rect = doc.select_word(0, center(doc, "Alfa")).parts[0].pdf_rects[0]
    assert height(rect) == pytest.approx((TYPICAL_ASCENT - TYPICAL_DESCENT) / 1000 * SIZE)
    # La caja rodea la línea (su línea base queda dentro) y no llega a la siguiente.
    assert rect[1] < BASELINE_1 < rect[3]
    assert rect[3] < BASELINE_2 - TYPICAL_ASCENT / 1000 * SIZE


def test_selecting_in_the_second_line_does_not_pick_the_first(metrics_pdf):
    # Con las cajas gigantes, las palabras de la línea 1 «cubrían» a las de la línea 2.
    doc = PdfDocument(metrics_pdf(*CAMBRIA))
    assert doc.select_word(0, center(doc, "Delta")).text == "Delta"
    assert doc.select_line(0, center(doc, "epsilon")).text == LINE_2
    assert doc.select_line(0, center(doc, "beta")).text == LINE_1


def test_dragging_across_two_lines_gives_one_box_per_line(metrics_pdf):
    doc = PdfDocument(metrics_pdf(*CAMBRIA))
    sel = doc.select_range(0, center(doc, "beta"), 0, center(doc, "Delta"))
    assert sel.text == "beta gamma\nDelta"
    first, second = sel.parts[0].pdf_rects
    assert first[3] <= second[1]  # las cajas de dos líneas seguidas no se pisan


def test_highlight_hugs_the_text(metrics_pdf):
    doc = PdfDocument(metrics_pdf(*CAMBRIA))
    sel = doc.select_range(0, center(doc, "beta"), 0, center(doc, "gamma"))
    doc.add_text_markup(sel, MarkupKind.HIGHLIGHT, YELLOW)
    (info,) = doc.annotations(0)
    assert info.text == "beta gamma"  # y no el texto de las líneas vecinas
    assert height(info.rect) < 1.5 * SIZE


def test_metrics_written_with_decimals_are_fixed_too(metrics_pdf):
    doc = PdfDocument(metrics_pdf(3117.49, -2464.5))
    rect = doc.select_word(0, center(doc, "Alfa")).parts[0].pdf_rects[0]
    assert height(rect) == pytest.approx((TYPICAL_ASCENT - TYPICAL_DESCENT) / 1000 * SIZE)


def test_boxes_stay_right_after_saving(metrics_pdf):
    # Al guardar se reabre el documento y la copia de la que se lee el texto: hay que
    # volver a corregirla, porque el archivo guardado sigue teniendo las métricas absurdas.
    doc = PdfDocument(metrics_pdf(*CAMBRIA))
    doc.add_text_markup(doc.select_range(0, center(doc, "beta"), 0, center(doc, "gamma")),
                        MarkupKind.HIGHLIGHT, YELLOW)
    doc.save()
    (info,) = doc.annotations(0)
    assert info.text == "beta gamma"
    assert height(doc.select_word(0, center(doc, "Delta")).parts[0].pdf_rects[0]) < 1.5 * SIZE


def test_a_font_shared_by_several_pages(tmp_path):
    doc = pymupdf.open()
    for _ in range(2):
        page = doc.new_page(width=300, height=200)
        page.insert_text((20, BASELINE_1), LINE_1, fontname="helv", fontsize=SIZE)
        page.insert_text((20, BASELINE_2), LINE_2, fontname="helv", fontsize=SIZE)
    (shared,) = {p.get_fonts()[0][0] for p in doc}  # la misma fuente en las dos páginas
    _set_descriptor(doc, shared, *CAMBRIA)
    path = tmp_path / "compartida.pdf"
    doc.save(path)
    doc.close()

    pdf = PdfDocument(path)
    for index in (1, 0):  # primero la segunda página: da igual por cuál se empiece
        hit = pdf.search_page(index, "Delta")[0]
        assert hit.y1 - hit.y0 == pytest.approx((TYPICAL_ASCENT - TYPICAL_DESCENT) / 1000 * SIZE)


def test_search_hits_are_one_line_tall(metrics_pdf):
    doc = PdfDocument(metrics_pdf(*CAMBRIA))
    (hit,) = doc.search_page(0, "epsilon")
    assert hit.y1 - hit.y0 == pytest.approx((TYPICAL_ASCENT - TYPICAL_DESCENT) / 1000 * SIZE)


@pytest.mark.parametrize("own_object", [False, True], ids=["lista dentro", "lista aparte"])
def test_composite_fonts_are_fixed_too(tmp_path, own_object):
    # Las fuentes CID (chino, japonés…) guardan el descriptor en su fuente descendiente.
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=200)
    page.insert_text((20, 60), "你好世界", fontname="china-s", fontsize=SIZE)
    page.insert_text((20, 80), "再见", fontname="china-s", fontsize=SIZE)
    type0 = page.get_fonts()[0][0]
    descendant = int(re.search(r"(\d+) \d+ R", doc.xref_get_key(type0, "DescendantFonts")[1])[1])
    if own_object:  # la lista de descendientes, como un objeto aparte (como en el PDF de Word)
        array = doc.get_new_xref()
        doc.update_object(array, f"[{descendant} 0 R]")
        doc.xref_set_key(type0, "DescendantFonts", f"{array} 0 R")
        assert doc.xref_get_key(type0, "DescendantFonts")[0] == "xref"
    _set_descriptor(doc, descendant, *CAMBRIA)
    path = tmp_path / "cid.pdf"
    doc.save(path)
    doc.close()

    pdf = PdfDocument(path)
    rect = pdf.select_word(0, center(pdf, "你好世界")).parts[0].pdf_rects[0]
    assert height(rect) < 1.5 * SIZE


def _first_word_height(tmp_path, doc, word):
    path = tmp_path / "caso.pdf"
    doc.save(path)
    doc.close()
    pdf = PdfDocument(path)
    return height(pdf.select_word(0, center(pdf, word)).parts[0].pdf_rects[0])


def test_fonts_of_an_embedded_form_xobject_are_fixed_too(tmp_path):
    # Una página que incrusta otra (un XObject): su fuente no está en los recursos de la página.
    inner = pymupdf.open()
    inner_page = inner.new_page(width=300, height=200)
    inner_page.insert_text((20, BASELINE_1), LINE_1, fontname="helv", fontsize=SIZE)
    inner_page.insert_text((20, BASELINE_2), LINE_2, fontname="helv", fontsize=SIZE)
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=200)
    page.show_pdf_page(page.rect, inner, 0)
    _set_descriptor(doc, page.get_fonts(full=True)[0][0], *CAMBRIA)
    assert _first_word_height(tmp_path, doc, "Delta") < 1.5 * SIZE


def test_descriptor_written_inside_the_font_object_is_fixed_too(tmp_path):
    # La norma pide un objeto aparte, pero MuPDF también lee el descriptor dentro de la fuente.
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=200)
    page.insert_text((20, BASELINE_1), LINE_1, fontname="helv", fontsize=SIZE)
    page.insert_text((20, BASELINE_2), LINE_2, fontname="helv", fontsize=SIZE)
    doc.xref_set_key(page.get_fonts()[0][0], "FontDescriptor", DESCRIPTOR.format(*CAMBRIA))
    assert _first_word_height(tmp_path, doc, "Delta") < 1.5 * SIZE


def test_a_broken_font_does_not_stop_the_others_from_being_fixed(tmp_path):
    doc = pymupdf.open()
    page = doc.new_page(width=300, height=200)
    page.insert_text((20, BASELINE_1), "Courier", fontname="cour", fontsize=SIZE)
    page.insert_text((20, BASELINE_2), LINE_2, fontname="helv", fontsize=SIZE)
    broken, bad = page.get_fonts()[:2]  # la primera fuente de la página apunta a un objeto que no existe
    doc.xref_set_key(broken[0], "DescendantFonts", "999999 0 R")
    _set_descriptor(doc, bad[0], *CAMBRIA)
    word = {"Helvetica": "Delta", "Courier": "Courier"}[bad[3]]
    assert _first_word_height(tmp_path, doc, word) < 1.5 * SIZE


# ---- Lo que no hay que tocar -------------------------------------------------------

@pytest.mark.parametrize("ascent, descent, replaced", [
    (1200, -600, False),    # 1,8 em: alta, pero verosímil
    (1000, -1000, False),   # 2 em justos: el límite, todavía se respeta
    (1500, -700, True),     # 2,2 em: la caja de una línea ya tapa por entero a la siguiente
    (3117, -2464, True),    # la Cambria de Word
], ids=["1,8 em", "2 em", "2,2 em", "5,6 em"])
def test_only_absurd_metrics_are_replaced(metrics_pdf, ascent, descent, replaced):
    doc = PdfDocument(metrics_pdf(ascent, descent))
    rect = doc.select_word(0, center(doc, "Alfa")).parts[0].pdf_rects[0]
    em = TYPICAL_ASCENT - TYPICAL_DESCENT if replaced else ascent - descent
    assert height(rect) == pytest.approx(em / 1000 * SIZE)


def test_the_pdf_file_is_never_modified(metrics_pdf):
    path = metrics_pdf(*CAMBRIA)
    before = hashlib.sha256(path.read_bytes()).hexdigest()
    doc = PdfDocument(path)
    doc.select_word(0, center(doc, "Alfa"))
    doc.search_page(0, "beta")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before
    # ni lo que se renderiza ni el documento que se anota usan los valores corregidos
    xref = doc._doc.xref_get_key(doc._doc[0].get_fonts()[0][0], "FontDescriptor")[1]
    assert doc._doc.xref_get_key(int(xref.split()[0]), "Ascent")[1] == "3117"


def test_fix_font_metrics_counts_and_is_idempotent(metrics_pdf):
    doc = pymupdf.open(metrics_pdf(*CAMBRIA))
    assert fix_font_metrics(doc, 0) == 1
    assert fix_font_metrics(doc, 0) == 0
    desc = doc.xref_get_key(doc[0].get_fonts()[0][0], "FontDescriptor")[1]
    assert doc.xref_get_key(int(desc.split()[0]), "Ascent")[1] == str(TYPICAL_ASCENT)
    assert doc.xref_get_key(int(desc.split()[0]), "Descent")[1] == str(TYPICAL_DESCENT)


def test_pdf_without_fonts_or_with_standard_fonts_is_fine(tmp_path):
    doc = pymupdf.open()
    doc.new_page()  # sin ningún texto ni fuente
    page = doc.new_page()
    page.insert_text((20, 40), "Hola", fontname="helv")  # fuente estándar sin descriptor
    assert fix_font_metrics(doc, 0) == 0
    assert fix_font_metrics(doc, 1) == 0


class _FakeDoc:
    """Un documento cuya primera fuente falla con un error de MuPDF y cuya segunda es Cambria."""

    def __init__(self):
        self.written = {}
        self._keys = {(2, "DescendantFonts"): ("null", "null"),
                      (2, "FontDescriptor"): ("xref", "9 0 R"),
                      (9, "Ascent"): ("int", "3117"), (9, "Descent"): ("int", "-2464")}

    def get_page_fonts(self, index):
        return [(1,), (2,)]

    def xref_get_key(self, xref, key):
        if xref == 1:
            raise mupdf.FzErrorBase(1, "fallo de MuPDF")  # no es un RuntimeError ni un ValueError
        return self._keys.get((xref, key), ("null", "null"))

    def xref_set_key(self, xref, key, value):
        self.written[(xref, key)] = value


def test_mupdf_errors_never_stop_the_text_from_being_read():
    doc = _FakeDoc()
    assert fix_font_metrics(doc, 0) == 1  # la rota se salta y la otra se corrige
    assert doc.written == {(9, "Ascent"): str(TYPICAL_ASCENT), (9, "Descent"): str(TYPICAL_DESCENT)}

    class NoFonts:
        def get_page_fonts(self, index):
            raise mupdf.FzErrorBase(1, "fallo de MuPDF")

    assert fix_font_metrics(NoFonts(), 0) == 0
