"""Lo que se recuerda entre sesiones (Qt en modo «offscreen»)."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication


@pytest.fixture
def new_window(qapp, tmp_path, monkeypatch):
    """Crea ventanas que comparten la carpeta de preferencias: cerrar una y abrir otra
    es como cerrar la app y volver a abrirla."""
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    windows = []

    def _new():
        win = MainWindow()
        win.show()
        QApplication.processEvents()
        windows.append(win)
        return win

    yield _new
    for win in windows:
        win._closing_for_update = True
        win.close()


def test_reopening_a_document_goes_to_the_last_page(new_window, make_pdf):
    path = make_pdf([(300, 400)] * 8)
    win = new_window()
    win.open_file(path)
    win.view.go_to_page(5)
    QApplication.processEvents()
    assert win.view.current_page == 5
    win.close_tab(0)
    win.open_file(path)  # en la misma sesión
    assert win.view.current_page == 5
    win.view.go_to_page(3)
    QApplication.processEvents()
    win.close()  # al cerrar la ventana también se apunta
    again = new_window()
    again.open_file(path)
    assert again.view.current_page == 3


def test_window_size_side_panel_and_folder_are_remembered(new_window, make_pdf):
    path = make_pdf([(300, 400)], name="carpeta.pdf")
    win = new_window()
    win.resize(760, 540)
    win.resizeDocks([win.side_dock], [260], Qt.Horizontal)
    QApplication.processEvents()
    width = win.side_dock.width()
    win.open_file(path)
    win.close()
    again = new_window()
    assert (again.width(), again.height()) == (760, 540)
    assert abs(again.side_dock.width() - width) <= 2
    assert again._last_dir == str(path.parent)



def _names(win):
    return [doc.path.name for doc in win.documents]


def test_offers_to_reopen_the_tabs_left_open(new_window, make_pdf):
    paths = [make_pdf([(300, 400)] * 3, name=f"doc{i}.pdf") for i in range(3)]
    win = new_window()
    assert win.restore_bar.isHidden()  # la primera vez no hay nada que ofrecer
    for path in paths:
        win.open_file(path)
    win.tab_bar.setCurrentIndex(1)
    win.close()
    paths[2].unlink()  # un PDF desaparece entre una sesión y otra: no se ofrece

    again = new_window()
    assert again.restore_bar.isVisible()
    assert "2 PDF" in again.restore_bar.label.text()
    again.restore_bar.reopen_button.click()
    assert again.restore_bar.isHidden()
    assert _names(again) == ["doc0.pdf", "doc1.pdf"]
    assert again.tab_bar.currentIndex() == 1  # la que estaba a la vista


def test_ignored_offer_is_kept_and_dismissed_offer_is_forgotten(new_window, make_pdf):
    path = make_pdf([(300, 400)])
    win = new_window()
    win.open_file(path)
    win.close()

    ignored = new_window()
    assert ignored.restore_bar.isVisible()
    ignored.close()  # sin contestar ni abrir nada: se vuelve a ofrecer

    dismissed = new_window()
    assert dismissed.restore_bar.isVisible()
    assert "un PDF" in dismissed.restore_bar.label.text()
    dismissed.restore_bar.dismissed.emit()  # la ×
    dismissed.close()

    assert new_window().restore_bar.isHidden()


def test_restoring_does_not_repeat_an_open_tab(new_window, make_pdf):
    a, b = (make_pdf([(300, 400)], name=f"{n}.pdf") for n in "ab")
    win = new_window()
    win.open_file(a)
    win.open_file(b)
    win.close()
    again = new_window()
    again.open_file(b)  # p. ej. se abrió con doble clic
    again.restore_tabs()
    assert sorted(_names(again)) == ["a.pdf", "b.pdf"]


def test_opening_a_second_tab_raises_no_error(new_window, make_pdf, monkeypatch):
    """Issue #1: al abrir otro PDF, la pestaña nueva se activa antes de tener su
    documento y apuntar las pestañas abiertas fallaba (los errores dentro de una señal
    de Qt no paran el test por sí solos: se recogen con sys.excepthook)."""
    import sys
    errors = []
    monkeypatch.setattr(sys, "excepthook", lambda *exc: errors.append(exc))
    a, b = (make_pdf([(300, 400)], name=f"{n}.pdf") for n in "ab")
    win = new_window()
    win.open_file(a)
    win.open_file(b)
    QApplication.processEvents()
    assert errors == []
    assert sorted(_names(win)) == ["a.pdf", "b.pdf"]
