"""Tests de la interfaz que no necesitan pantalla (Qt en modo «offscreen»)."""

import threading
import time
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLineEdit, QMainWindow

from anotador.core.updates import Release
from anotador.ui import theme
from anotador.ui.keyboard import install_altgr_guard
from anotador.ui.update_dialog import UpdateDialog

CTRL_ALT = Qt.ControlModifier | Qt.AltModifier


def _wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while not condition():
        assert time.monotonic() < deadline, "se ha agotado el tiempo de espera"
        QApplication.processEvents()
        time.sleep(0.01)


# ---- AltGr frente a los atajos Ctrl+Alt+letra

def _window_with_eraser_shortcut():
    window = QMainWindow()
    edit = QLineEdit()
    window.setCentralWidget(edit)
    fired = []
    action = QAction("Goma", window)
    action.setShortcut(QKeySequence("Ctrl+Alt+E"))
    action.triggered.connect(lambda: fired.append(True))
    window.addAction(action)
    window.show()
    edit.setFocus()
    QApplication.processEvents()
    return window, edit, fired


def test_altgr_writes_the_character_in_a_text_field(qapp):
    install_altgr_guard(qapp)
    window, edit, fired = _window_with_eraser_shortcut()
    # Windows entrega AltGr+E como Ctrl+Alt+E con el texto «€».
    QTest.sendKeyEvent(QTest.KeyAction.Click, edit, Qt.Key_E, "€", CTRL_ALT)
    assert edit.text() == "€"
    assert not fired
    window.close()


def test_ctrl_alt_shortcut_still_works_outside_text_fields(qapp):
    install_altgr_guard(qapp)
    window, edit, fired = _window_with_eraser_shortcut()
    edit.clearFocus()
    window.setFocus()
    QApplication.processEvents()
    QTest.sendKeyEvent(QTest.KeyAction.Click, window, Qt.Key_E, "€", CTRL_ALT)
    assert fired
    window.close()


# ---- Búsqueda sin resultados

def test_not_found_color_depends_on_the_theme():
    assert theme.LIGHT.not_found != theme.DARK.not_found
    # En el tema oscuro el texto es claro: el fondo tiene que ser oscuro para leerse.
    from PySide6.QtGui import QColor
    assert QColor(theme.DARK.not_found).lightness() < 128
    assert QColor(theme.LIGHT.not_found).lightness() > 128


# ---- Cancelar la descarga de una actualización

NEW_RELEASE = Release(version="99.0.0", notes="", page_url="", download_url="https://x/a.exe")


def _slow_downloader(started: threading.Event, created: list):
    def download(url, target, progress):
        created.append(Path(target))
        Path(target).write_bytes(b"MZ")
        started.set()
        for i in range(500):  # unos 5 s si nadie lo cancela
            time.sleep(0.01)
            progress(i, 500)
    return download


def _dialog(downloader, launched):
    return UpdateDialog(fetch=lambda: NEW_RELEASE, downloader=downloader,
                        exe=Path("C:/no/existe/Anotop.at.exe"),
                        launcher=launched.append, current="1.0.0")


def test_cancel_button_stops_download_and_removes_temp_folder(qapp):
    started, created, launched = threading.Event(), [], []
    dialog = _dialog(_slow_downloader(started, created), launched)
    _wait_until(lambda: not dialog.install_button.isHidden())
    dialog.install_button.click()
    _wait_until(started.is_set)
    assert not dialog.cancel_button.isHidden()

    dialog.cancel_button.click()
    _wait_until(lambda: dialog.cancel_button.isHidden())
    assert not created[0].parent.exists()
    assert dialog.install_button.isEnabled()
    assert "cancelada" in dialog.status.text()
    assert not launched


def test_closing_during_download_cancels_it(qapp):
    started, created, launched = threading.Event(), [], []
    dialog = _dialog(_slow_downloader(started, created), launched)
    _wait_until(lambda: not dialog.install_button.isHidden())
    dialog.install_button.click()
    _wait_until(started.is_set)

    dialog.reject()  # la X de la ventana o Esc
    _wait_until(lambda: not created[0].parent.exists())
    QApplication.processEvents()
    assert not launched


def test_update_on_linux_replaces_the_appimage_and_relaunches(qapp, tmp_path):
    appimage = tmp_path / "Anotop.at.AppImage"
    appimage.write_bytes(b"\x7fELF viejo")
    downloads, relaunched, quit_calls = [], [], []

    def downloader(url, target, progress):
        Path(target).write_bytes(b"\x7fELF nuevo")
        downloads.append(Path(target))

    dialog = UpdateDialog(fetch=lambda: NEW_RELEASE, downloader=downloader, exe=str(appimage),
                          current="1.0.0", platform="linux", relauncher=relaunched.append,
                          launcher=lambda script: pytest.fail("en Linux no hay script"),
                          quit_app=lambda: quit_calls.append(True))
    _wait_until(lambda: not dialog.install_button.isHidden())
    dialog.install_button.click()
    _wait_until(lambda: quit_calls)
    assert appimage.read_bytes() == b"\x7fELF nuevo"
    assert relaunched == [str(appimage)]
    assert not downloads[0].parent.exists()  # la descarga se borra
