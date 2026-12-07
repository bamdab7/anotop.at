"""Diálogo «Abrir PDFs con doble clic» en Linux: añadir el AppImage al escritorio.

Es la versión para Linux de ``windows_dialog``: en vez del registro de Windows,
crea la entrada del menú de aplicaciones (ver ``core/linux_integration``). Solo
toca archivos cuando el usuario pulsa un botón.
"""

import os
import sys

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QMessageBox, QPushButton,
                               QVBoxLayout)

from anotador import APP_NAME
from anotador.core.linux_integration import install, installed_command, is_installed, uninstall

from .app_icon import draw_icon


def running_appimage() -> str | None:
    """Ruta del AppImage si la app se abrió desde uno; ``None`` desde el código."""
    return os.environ.get("APPIMAGE") if getattr(sys, "frozen", False) else None


def icon_png(size: int = 256) -> bytes:
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    draw_icon(size).save(buffer, "PNG")
    return bytes(data)


class LinuxIntegrationDialog(QDialog):
    def __init__(self, parent=None, appimage: str | None = None, environ=None, run=None):
        """``appimage``, ``environ`` y ``run`` se pueden cambiar en las pruebas, para no
        tocar la carpeta personal ni ejecutar órdenes del sistema."""
        super().__init__(parent)
        self.setWindowTitle("Abrir PDFs con doble clic")
        self.setMinimumWidth(460)
        self._appimage = appimage if appimage is not None else running_appimage()
        self._options = {}
        if environ is not None:
            self._options["environ"] = environ
        if run is not None:
            self._options["run"] = run

        self.status = QLabel(self)
        self.status.setWordWrap(True)
        steps = QLabel(
            f"Al pulsar <b>Añadir al escritorio</b>, {APP_NAME} aparece en el menú de "
            "aplicaciones y pasa a ser el programa que abre los archivos <b>.pdf</b>.<br><br>"
            "Si después mueves o renombras el archivo AppImage, vuelve a pulsarlo.", self)
        steps.setWordWrap(True)
        steps.setObjectName("secondary")

        self.install_button = QPushButton("Añadir al escritorio", self)
        self.install_button.setDefault(True)
        self.install_button.clicked.connect(self._install)
        self.uninstall_button = QPushButton("Quitar del escritorio", self)
        self.uninstall_button.clicked.connect(self._uninstall)
        close = QPushButton("Cerrar", self)
        close.clicked.connect(self.accept)

        buttons = QHBoxLayout()
        buttons.addWidget(self.uninstall_button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        layout.addWidget(self.status)
        layout.addWidget(steps)
        layout.addWidget(self.install_button)
        layout.addLayout(buttons)
        self._refresh()

    def _refresh(self) -> None:
        if self._appimage is None:
            self.status.setText(f"Esta opción solo está disponible en la versión AppImage de "
                                f"{APP_NAME}.")
            self.install_button.setEnabled(False)
            self.uninstall_button.setEnabled(False)
            return
        installed = is_installed(self._appimage, **self._env())
        other = installed_command(**self._env()) is not None
        if installed:
            text = f"✓ {APP_NAME} está en el menú de aplicaciones."
        elif other:
            text = (f"{APP_NAME} está añadido desde otra carpeta. Pulsa "
                    "<b>Añadir al escritorio</b> para usar este archivo.")
        else:
            text = f"{APP_NAME} aún no está en el menú de aplicaciones."
        self.status.setText(text)
        self.install_button.setText("Añadir de nuevo" if installed else "Añadir al escritorio")
        self.uninstall_button.setEnabled(other)

    def _env(self) -> dict:
        return {"environ": self._options["environ"]} if "environ" in self._options else {}

    def _install(self) -> None:
        try:
            install(self._appimage, icon_png(), **self._options)
        except OSError as exc:
            QMessageBox.warning(self, "No se pudo añadir", str(exc))
            return
        self._refresh()

    def _uninstall(self) -> None:
        try:
            uninstall(**self._options)
        except OSError as exc:
            QMessageBox.warning(self, "No se pudo quitar", str(exc))
            return
        self._refresh()
