"""Pestañas: varios PDF en la misma ventana (Qt en modo «offscreen»)."""

import pytest
from PySide6.QtWidgets import QApplication

from anotador.core.tabs import MODIFIED_MARK


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    # Preferencias en una carpeta temporal: no se toca el registro de Windows.
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(900, 700)
    win.show()
    QApplication.processEvents()
    yield win
    win._closing_for_update = True  # cerrar sin preguntar por los cambios
    win.close()


@pytest.fixture
def pdfs(make_pdf):
    return [make_pdf([(300, 400)] * 5, name=f"doc{i}.pdf") for i in range(3)]


def test_each_pdf_opens_in_its_own_tab(window, pdfs):
    assert window.tab_row.isHidden()
    for path in pdfs[:2]:
        assert window.open_file(path)
    assert window.tab_bar.count() == 2
    assert window.tab_row.isVisible()
    assert window.tab_bar.currentIndex() == 1
    assert window.view.document.path == pdfs[1]
    assert window.tab_bar.tabText(0) == "doc0.pdf"


def test_opening_an_open_file_goes_to_its_tab(window, pdfs):
    window.open_file(pdfs[0])
    window.open_file(pdfs[1])
    assert window.open_file(str(pdfs[0]).upper())  # en Windows, la misma ruta
    assert window.tab_bar.count() == 2
    assert window.tab_bar.currentIndex() == 0


def test_switching_tabs_keeps_each_page_and_panel(window, pdfs):
    window.open_file(pdfs[0])
    window.view.go_to_page(3)
    QApplication.processEvents()
    first_page = window.view.current_page
    assert first_page > 0
    window.open_file(pdfs[1])
    assert window.view.current_page == 0
    window.tab_bar.setCurrentIndex(0)
    assert window.view.current_page == first_page
    assert window.page_edit.text() == str(first_page + 1)
    assert window.side_panel._doc is window.view.document
    assert window.search_bar._doc is window.view.document


def test_changes_are_per_tab(window, pdfs):
    window.open_file(pdfs[0])
    window.open_file(pdfs[1])
    window._doc.add_note(0, (50, 50), "hola", (1, 1, 0))
    window._update_modified()
    assert window.tab_bar.tabText(1) == MODIFIED_MARK + "doc1.pdf"
    window.tab_bar.setCurrentIndex(0)
    assert not window.act_save.isEnabled()  # doc0 no tiene cambios
    assert not window.act_undo.isEnabled()
    window.tab_bar.setCurrentIndex(1)
    assert window.act_save.isEnabled()


def test_new_tab_inserted_next_to_current_and_moving_tabs(window, pdfs):
    for path in pdfs:
        window.open_file(path)
    window.tab_bar.setCurrentIndex(0)
    window.tab_bar.moveTab(0, 2)  # como al arrastrar la pestaña
    assert [d.path.name for d in window.documents] == ["doc1.pdf", "doc2.pdf", "doc0.pdf"]
    assert window.view.document.path.name == "doc0.pdf"


def test_closing_tabs(window, pdfs):
    window.open_file(pdfs[0])
    window.open_file(pdfs[1])
    assert window.close_tab(1)
    assert window.tab_bar.count() == 1
    assert window.view.document.path == pdfs[0]
    assert window.close_tab(0)
    assert window.view.document is None
    assert window.tab_row.isHidden()
    assert not window.act_close_tab.isEnabled()


def test_closing_a_modified_tab_asks_and_can_be_cancelled(window, pdfs, monkeypatch):
    window.open_file(pdfs[0])
    window.open_file(pdfs[1])
    window.documents[0].add_note(0, (50, 50), "hola", (1, 1, 0))
    asked = []
    monkeypatch.setattr(window, "_confirm_discard_changes",
                        lambda: asked.append(window.view.document.path) or False)
    assert not window.close_tab(0)
    assert asked == [pdfs[0]]  # se muestra el documento por el que se pregunta
    assert window.tab_bar.count() == 2


def test_close_others_keeps_only_that_tab(window, pdfs):
    for path in pdfs:
        window.open_file(path)
    window._close_other_tabs(1)
    assert [d.path for d in window.documents] == [pdfs[1]]


def test_slides_fit_the_page_without_changing_the_others(window, make_pdf, pdfs):
    from anotador.ui.page_view import FitMode
    window.open_file(pdfs[0])
    window.view.set_zoom(1.5)  # elegido por el usuario
    window.open_file(make_pdf([(800, 450)] * 3, name="diapositivas.pdf"))
    assert window.view.fit_mode == FitMode.PAGE
    window.open_file(pdfs[1])
    assert window.view.fit_mode == FitMode.NONE
    assert window.view.zoom == pytest.approx(1.5)


def test_pressing_the_active_fit_keeps_it(window, make_pdf):
    """Las diapositivas se abren con «Ajustar a la página» ya activo: volver a pulsarlo
    no debe desactivarlo (antes parecía que el botón no hacía nada)."""
    from anotador.ui.page_view import FitMode
    window.open_file(make_pdf([(363, 272)] * 4, name="beamer.pdf"))
    assert window.view.fit_mode == FitMode.PAGE
    window.view.verticalScrollBar().setValue(150)  # a caballo entre dos diapositivas
    window.act_fit_page.trigger()
    assert window.view.fit_mode == FitMode.PAGE
    assert window.act_fit_page.isChecked()
    page = window.view.current_page
    top = window.view._layout.rects[page].y
    assert window.view.verticalScrollBar().value() == round(top - 12)  # entera otra vez


def test_fit_that_changes_nothing_explains_why(window, make_pdf, monkeypatch):
    from anotador.ui.page_view import FitMode
    window.resize(700, 1000)  # estrecha y alta: manda el ancho en los dos ajustes
    QApplication.processEvents()
    window.open_file(make_pdf([(363, 272)] * 4, name="beamer.pdf"))
    messages = []
    monkeypatch.setattr(window, "notify", messages.append)
    window.act_fit_width.trigger()
    assert window.view.fit_mode == FitMode.WIDTH
    assert messages == ["La página ya se ve entera y ocupa todo el ancho"]
