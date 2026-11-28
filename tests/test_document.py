import pytest

from anotador.core.document import DocumentError, PdfDocument
from anotador.core.geometry import points_to_pixels


def test_open_reports_pages_and_sizes(make_pdf):
    doc = PdfDocument(make_pdf([(595, 842), (300, 400)]))
    assert doc.page_count == 2
    assert doc.page_sizes == [(595, 842), (300, 400)]
    doc.close()


def test_rotated_page_size_is_swapped(make_pdf):
    doc = PdfDocument(make_pdf([(595, 842, 90)]))
    assert doc.page_sizes == [(842, 595)]
    doc.close()


def test_render_page_matches_zoom(make_pdf):
    doc = PdfDocument(make_pdf([(300, 400)]))
    page = doc.render_page(0, zoom=1.5)
    assert page.width == round(points_to_pixels(300, 1.5))
    assert page.height == round(points_to_pixels(400, 1.5))
    assert len(page.samples) == page.stride * page.height
    assert page.stride >= page.width * 3
    # Con pantalla escalada al 200 % se renderiza al doble de resolución.
    hidpi = doc.render_page(0, zoom=1.5, device_pixel_ratio=2.0)
    assert hidpi.width == round(points_to_pixels(300, 3.0))
    doc.close()


def test_render_rotated_page(make_pdf):
    doc = PdfDocument(make_pdf([(300, 400, 90)]))
    page = doc.render_page(0, zoom=1.0)
    assert page.width > page.height
    doc.close()


@pytest.mark.parametrize("rotation", [0, 90])
@pytest.mark.parametrize("night", [False, True])
def test_render_clip_matches_the_whole_page(make_pdf, rotation, night):
    """Un trozo (tesela) tiene exactamente los píxeles de esa zona de la página entera:
    así, al juntar teselas no se ven costuras."""
    doc = PdfDocument(make_pdf([(300, 400, rotation)]))
    full = doc.render_page(0, zoom=2.0, night=night)
    tile = doc.render_page(0, zoom=2.0, night=night, clip=(10, 30, 90, 70))
    assert (tile.x, tile.y, tile.width, tile.height) == (10, 30, 80, 40)
    for row in range(tile.height):
        start = (tile.y + row) * full.stride + tile.x * 3
        assert (tile.samples[row * tile.stride:row * tile.stride + tile.width * 3]
                == full.samples[start:start + tile.width * 3])
    doc.close()


def test_render_reflects_new_annotations(make_pdf):
    """La página ya interpretada que se guarda para las teselas se renueva al anotar."""
    doc = PdfDocument(make_pdf([(300, 400)]))
    before = doc.render_page(0, zoom=1.0, clip=(0, 0, 100, 100)).samples
    doc.add_ink(0, [[(10, 10), (60, 60)]], (1.0, 0.0, 0.0), 5.0)
    after = doc.render_page(0, zoom=1.0, clip=(0, 0, 100, 100)).samples
    assert after != before
    doc.undo()
    assert doc.render_page(0, zoom=1.0, clip=(0, 0, 100, 100)).samples == before
    doc.close()


def test_invalid_file_raises_document_error(tmp_path):
    bad = tmp_path / "roto.pdf"
    bad.write_bytes(b"esto no es un pdf")
    with pytest.raises(DocumentError):
        PdfDocument(bad)


def test_missing_file_raises_document_error(tmp_path):
    with pytest.raises(DocumentError):
        PdfDocument(tmp_path / "no-existe.pdf")
