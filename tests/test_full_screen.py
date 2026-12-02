"""Pantalla completa / modo lectura con F11 (Qt en modo «offscreen»)."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication


@pytest.fixture
def window(qapp, tmp_path, monkeypatch, make_pdf):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(900, 700)
    win.show()
    for name in ("a.pdf", "b.pdf"):
        win.open_file(make_pdf([(300, 400)] * 3, name=name))
    QApplication.processEvents()
    yield win
    win._closing_for_update = True
    win.close()


def _bars(win):
    return [win.main_bar, win.tab_row, win.side_dock]


def test_full_screen_hides_the_bars_and_restores_them(window):
    window.act_markup.setChecked(True)  # herramientas de marcación a la vista
    assert all(w.isVisible() for w in _bars(window))
    window.act_full_screen.trigger()
    QApplication.processEvents()
    assert window.isFullScreen()
    assert not any(w.isVisible() for w in _bars(window) + [window.annotate_bar])
    window.act_full_screen.trigger()
    QApplication.processEvents()
    assert not window.isFullScreen()
    assert not window.act_full_screen.isChecked()
    assert all(w.isVisible() for w in _bars(window) + [window.annotate_bar])


def test_escape_leaves_full_screen_and_keeps_a_hidden_side_panel_hidden(window):
    window.side_dock.hide()
    window.set_full_screen(True)
    QApplication.processEvents()
    QTest.keyClick(window.view, Qt.Key_Escape)
    QApplication.processEvents()
    assert not window.isFullScreen()
    assert not window.act_full_screen.isChecked()
    assert window.main_bar.isVisible()
    assert window.side_dock.isHidden()


def test_opening_a_file_in_full_screen_keeps_the_tabs_hidden(window, make_pdf):
    window.set_full_screen(True)
    window.open_file(make_pdf([(300, 400)], name="c.pdf"))
    QApplication.processEvents()
    assert window.tab_row.isHidden()
    window.set_full_screen(False)
    assert window.tab_row.isVisible()


def test_closing_in_full_screen_saves_the_normal_window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(700, 500)
    win.show()
    win.set_full_screen(True)
    QApplication.processEvents()
    win.close()
    again = MainWindow()
    try:
        assert not again.isFullScreen()
        assert (again.width(), again.height()) == (700, 500)
    finally:
        again.close()
