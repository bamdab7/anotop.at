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

