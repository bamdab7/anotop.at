import pymupdf
import pytest


@pytest.fixture
def make_pdf(tmp_path):
    """Crea un PDF de prueba con las páginas indicadas como (ancho, alto[, rotación])."""

    def _make(pages, name="prueba.pdf"):
        doc = pymupdf.open()
        for i, spec in enumerate(pages):
            width, height, *rest = spec
            page = doc.new_page(width=width, height=height)
            page.insert_text((20, 40), f"Página {i + 1}")
            if rest:
                page.set_rotation(rest[0])
        path = tmp_path / name
        doc.save(path)
        doc.close()
        return path

    return _make


@pytest.fixture(scope="session")
def qapp():
    """Aplicación de Qt sin ventana visible, para los tests de la interfaz."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])
