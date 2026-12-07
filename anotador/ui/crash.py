"""Errores inesperados: se apuntan en un registro y se ofrece informar de ellos.

Sin esto, en el .exe (que no tiene consola) un error de Python no se ve: la acción no
hace nada o la app se cierra sin explicación. Con ``CrashHandler`` el error se guarda
en ``errores.log`` (en ``%LOCALAPPDATA%\\AnotadorPDF``; en Linux, en
``~/.local/share/AnotadorPDF``) y aparece el aviso «Algo ha fallado» (con un botón
para contarlo en GitHub si ``REPORTING_ENABLED``).
"""

import os
import sys
import threading
from datetime import datetime
from pathlib import Path

from anotador import REPORTING_ENABLED
from anotador.core.report import anonymize, append_to_log, format_error

from .report_dialog import ReportDialog

LOG_DIR_NAME = "AnotadorPDF"  # nombre interno de siempre, como las preferencias


def log_folder() -> Path:
    """Carpeta del registro de errores. Con ``ANOTADOR_SETTINGS_DIR`` (app en un USB o
    pruebas), la misma que las preferencias."""
    from .main_window import SETTINGS_DIR_ENV
    custom = os.environ.get(SETTINGS_DIR_ENV)
    if custom:
        return Path(custom)
    if sys.platform.startswith("linux"):
        # La carpeta de datos de freedesktop (~/.local/share), no una visible en la personal.
        from anotador.core.linux_integration import data_home
        return data_home() / LOG_DIR_NAME
    return Path(os.environ.get("LOCALAPPDATA") or Path.home()) / LOG_DIR_NAME


class CrashHandler:
    def __init__(self, parent_getter=lambda: None, folder: Path | None = None,
                 show_dialog: bool = True):
        """``parent_getter`` da la ventana sobre la que mostrar el aviso."""
        self._parent_getter = parent_getter
        self._folder = folder
        self._show_dialog = show_dialog
        self._seen: set[str] = set()  # cada error, una vez por sesión
        self._dialog: ReportDialog | None = None
        self.log_path: Path | None = None

    def install(self) -> None:
        sys.excepthook = self.handle
        threading.excepthook = lambda args: self.handle(
            args.exc_type, args.exc_value, args.exc_traceback, in_thread=True)

    def handle(self, exc_type, exc, tb, in_thread: bool = False) -> None:
        if issubclass(exc_type, KeyboardInterrupt):  # Ctrl+C desde la consola
            sys.__excepthook__(exc_type, exc, tb)
            return
        text = format_error(exc_type, exc, tb)
        if sys.stderr is not None:  # desde el código fuente, también en la consola
            print(text, file=sys.stderr)
        if text in self._seen:  # p. ej. un error al dibujar se repite sin parar
            return
        self._seen.add(text)
        try:
            self.log_path = append_to_log(self._folder or log_folder(), anonymize(text),
                                          datetime.now().isoformat(" ", "seconds"))
        except OSError:
            pass  # sin registro, pero el aviso sí sale
        # Las ventanas solo se pueden crear en el hilo principal: los errores de otros
        # hilos (p. ej. la descarga de actualizaciones) solo se apuntan.
        if self._show_dialog and not in_thread and self._dialog is None:
            self._show(text)

    def _show(self, text: str) -> None:
        dialog = ReportDialog(self._parent_getter(), details=text, log_path=self.log_path,
                              can_report=REPORTING_ENABLED)
        dialog.finished.connect(self._on_dialog_closed)
        self._dialog = dialog
        dialog.show()  # sin exec(): no abre otro bucle de eventos dentro del error
        dialog.raise_()

    def _on_dialog_closed(self) -> None:
        if self._dialog is not None:
            self._dialog.deleteLater()
        self._dialog = None
