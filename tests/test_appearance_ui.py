"""Apariencia: tema y color de acento con la app abierta (Qt en modo «offscreen»)."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from anotador.core.appearance import ACCENTS, DEFAULT_ACCENT, ThemeMode, accent
from anotador.core.toolbar_layout import DEFAULT_HIDDEN
from anotador.ui import theme


@pytest.fixture
def window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    previous = theme.current()
    win = MainWindow()
    win.show()
    QApplication.processEvents()
    yield win
    win._closing_for_update = True
    win.close()
    # El tema es de toda la aplicación: lo dejamos como estaba para los demás tests.
    theme._current = previous
    qapp.setStyleSheet("")
    qapp.setPalette(qapp.style().standardPalette())


def test_file_buttons_are_visible_by_default(window):
    assert not DEFAULT_HIDDEN
    for key in ("open", "save", "save_as", "undo", "redo"):
        assert window.main_bar.is_shown(key)


def test_apply_appearance_changes_colors_and_is_remembered(window):
    from anotador.ui.main_window import load_appearance
    green = accent("green")
    window.apply_appearance(ThemeMode.DARK, green)
    colors = theme.current()
    assert colors.dark and colors.accent == green.dark
    assert green.dark in QApplication.instance().styleSheet()
    assert load_appearance(window._settings) == (ThemeMode.DARK, green)
    window.apply_appearance(ThemeMode.LIGHT, DEFAULT_ACCENT)
    assert not theme.current().dark
    assert theme.current().accent == DEFAULT_ACCENT.light


def test_dialog_applies_each_choice_at_once(window):
    from anotador.ui.appearance_dialog import AppearanceDialog
    chosen = []
    dialog = AppearanceDialog(ThemeMode.AUTO, DEFAULT_ACCENT,
                              lambda m, a: chosen.append((m, a.key)), window)
    assert dialog.theme_buttons[ThemeMode.AUTO].isChecked()
    assert dialog.accent_buttons["blue"].isChecked()
    dialog.theme_buttons[ThemeMode.DARK].click()
    dialog.accent_buttons[ACCENTS[-1].key].click()
    assert chosen == [(ThemeMode.DARK, "blue"), (ThemeMode.DARK, ACCENTS[-1].key)]
    dialog.close()


def test_selected_thumbnail_is_not_tinted(window, make_pdf):
    from PySide6.QtGui import QIcon
    window.open_file(make_pdf([(300, 400)] * 2))
    model = window.side_panel.thumbnails.model()
    icon = model.data(model.index(0), Qt.DecorationRole)
    size = model.size
    normal = icon.pixmap(size, QIcon.Normal).toImage()
    selected = icon.pixmap(size, QIcon.Selected).toImage()
    assert normal == selected


@pytest.mark.parametrize("chosen, follows", [(ThemeMode.AUTO, True),
                                             (ThemeMode.LIGHT, False)])
def test_follows_windows_theme_changes_only_in_auto(window, monkeypatch, chosen, follows):
    window.apply_appearance(chosen, DEFAULT_ACCENT)
    monkeypatch.setattr(theme, "system_is_dark", lambda: False)
    window._on_system_theme_changed()
    assert not theme.current().dark
    monkeypatch.setattr(theme, "system_is_dark", lambda: True)  # Windows pasa a oscuro
    window._on_system_theme_changed(Qt.ColorScheme.Dark)
    assert theme.current().dark is follows


def test_closed_window_stops_following_windows_theme(window):
    window.close()
    assert not window._follows_system_theme
    window.close()  # cerrar otra vez no falla
