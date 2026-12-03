"""Cuadro «Informar de un problema» y aviso de errores (Qt en modo «offscreen»)."""

import sys
import threading
from urllib.parse import parse_qs, urlparse

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from anotador.core.report import LOG_FILE_NAME


def params(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url.toString()).query).items()}


def raise_and_handle(handler, exc):
    try:
        raise exc
    except type(exc) as caught:
        handler.handle(type(caught), caught, caught.__traceback__)


def test_report_dialog_opens_the_chosen_template(qapp):
    from anotador.ui.report_dialog import ReportDialog
    opened = []
    dialog = ReportDialog(open_url=opened.append)
    dialog.idea_option.setChecked(True)
    dialog.title_edit.setText("Exportar resaltados")
    dialog.github_button.click()
    got = params(opened[0])
    assert got["template"] == "mejora.yml"
    assert got["title"] == "[Idea] Exportar resaltados"
    assert "Anotop.at: " in got["version"] and "Qt: " in got["version"]


def test_report_dialog_copies_the_information(qapp):
    from anotador.ui.report_dialog import ReportDialog
    opened = []
    dialog = ReportDialog(details="Traceback\nValueError: x", open_url=opened.append)
    dialog.copy_button.click()
    copied = QApplication.clipboard().text()
    assert "ValueError: x" in copied and "Anotop.at: " in copied
    assert not opened


def test_crash_is_logged_and_reported_once(qapp, tmp_path, monkeypatch):
    from anotador.ui import crash
    shown = []

    def fake_show(self, text):
        shown.append(text)
        self._dialog = object()  # el aviso sigue abierto
    monkeypatch.setattr(crash.CrashHandler, "_show", fake_show)
    monkeypatch.setattr(sys, "stderr", None)  # como en el .exe, sin consola
    handler = crash.CrashHandler(folder=tmp_path)
    for _ in range(3):  # el mismo error repetido (p. ej. al dibujar)
        raise_and_handle(handler, RuntimeError("fallo"))
    assert len(shown) == 1 and "RuntimeError: fallo" in shown[0]
    log = (tmp_path / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert log.count("RuntimeError: fallo") == 1
    assert handler.log_path == tmp_path / LOG_FILE_NAME


def test_errors_in_other_threads_are_only_logged(qapp, tmp_path, monkeypatch):
    from anotador.ui import crash

    def fake_show(self, text):
        pytest.fail("no se puede mostrar una ventana desde otro hilo")
    monkeypatch.setattr(crash.CrashHandler, "_show", fake_show)
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)  # se restauran al acabar
    monkeypatch.setattr(threading, "excepthook", threading.excepthook)
    monkeypatch.setattr(sys, "stderr", None)
    crash.CrashHandler(folder=tmp_path).install()

    def fail():
        raise OSError("sin conexión")
    thread = threading.Thread(target=fail)
    thread.start()
    thread.join()
    log = (tmp_path / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "OSError: sin conexión" in log


def test_crash_dialog_shows_the_error_and_the_log(qapp, tmp_path, monkeypatch):
    from anotador.ui.crash import CrashHandler
    monkeypatch.setattr(sys, "stderr", None)
    handler = CrashHandler(folder=tmp_path)
    raise_and_handle(handler, ValueError("vaya"))
    dialog = handler._dialog
    assert dialog.isVisible() and dialog.windowTitle() == "Algo ha fallado"
    assert not dialog.idea_option.isVisible()  # un error no es una idea
    assert "ValueError: vaya" in dialog.preview.toPlainText()
    assert dialog.log_button.toolTip() == str(tmp_path / LOG_FILE_NAME)
    # Informar en GitHub está desactivado por ahora (REPORTING_ENABLED).
    assert not dialog.github_button.isVisible()
    assert "GitHub" not in dialog.findChild(QLabel).text()
    dialog.reject()
    assert handler._dialog is None


def test_crash_dialog_can_still_offer_github(qapp):
    from anotador.ui.report_dialog import ReportDialog
    dialog = ReportDialog(details="ValueError: vaya", can_report=True)
    dialog.show()
    assert dialog.github_button.isVisible()
    dialog.reject()


def test_help_menu_hides_the_report_action(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    try:
        help_menu = win.menuBar().actions()[-1].menu()
        assert win.act_report in help_menu.actions()
        assert not win.act_report.isVisible()  # desactivado por ahora (REPORTING_ENABLED)
    finally:
        win.close()
