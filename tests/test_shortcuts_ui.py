"""Ventana «Atajos de teclado» (F1), con Qt en modo «offscreen»."""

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
    win.open_file(make_pdf([(300, 400)] * 2))
    QApplication.processEvents()
    yield win
    win._closing_for_update = True
    win.close()


def _all_rows(sections):
    return {label: keys for _, rows in sections for label, keys in rows}


def test_sections_come_from_the_menus_and_the_annotation_bar(window):
    sections = window.shortcut_sections()
    titles = [title for title, _ in sections]
    assert titles[:5] == ["Archivo", "Editar", "Anotar", "Ver", "Ayuda"]
    rows = _all_rows(sections)
    assert rows["Panel lateral"] == "F9"
    assert rows["Pantalla completa"] == "F11"
    assert rows["Herramientas de marcación"] == "Ctrl+Mayús+A"
    assert rows["Atajos de teclado"] == "F1"
    assert rows["Rehacer"] == "Ctrl+Y o Ctrl+Mayús+Z"
    assert rows["Resaltar el texto seleccionado"] == "Ctrl+Alt+H"
    assert rows["Goma"] == "Ctrl+Alt+E"
    # Lo que no tiene atajo no aparece.
    assert "Acerca de Anotop.at" not in rows


def test_f1_opens_the_window_once(window):
    QTest.keyClick(window.view, Qt.Key_F1)
    QApplication.processEvents()
    dialog = window._shortcuts_dialog
    assert dialog is not None and dialog.isVisible()
    window.act_shortcuts.trigger()  # con la ventana ya abierta, no abre otra
    assert window._shortcuts_dialog is dialog
    dialog.close()
    QApplication.processEvents()


def test_filter_hides_the_other_rows(qapp):
    from anotador.ui.shortcuts_dialog import ShortcutsDialog
    dialog = ShortcutsDialog([("Ver", [("Pantalla completa", "F11"), ("Panel lateral", "F9")]),
                              ("Archivo", [("Abrir", "Ctrl+O")])])
    assert len(dialog.visible_rows()) == 3
    dialog.filter_edit.setText("pantalla")
    assert dialog.visible_rows() == [("Pantalla completa", "F11")]
    dialog.filter_edit.setText("ver")  # el título de la sección también cuenta
    assert len(dialog.visible_rows()) == 2
    dialog.filter_edit.setText("ctrl+o")
    assert dialog.visible_rows() == [("Abrir", "Ctrl+O")]
    dialog.close()
