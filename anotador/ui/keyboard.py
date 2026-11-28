"""AltGr y los atajos Ctrl+Alt+letra.

Windows envía AltGr como Ctrl+Alt, así que en el teclado español AltGr+E («€»)
llega igual que el atajo Ctrl+Alt+E (la goma). Qt prueba los atajos antes de
entregar la tecla, y el carácter no se llegaba a escribir.

Este filtro, instalado en toda la aplicación, da preferencia al campo de texto
cuando tiene el foco y la tecla produce un carácter: «€», «@», «#»… se escriben.
Fuera de los campos de texto los atajos funcionan igual que siempre.
"""

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtWidgets import (QAbstractSpinBox, QApplication, QComboBox, QLineEdit,
                               QPlainTextEdit, QTextEdit)

_CTRL_ALT = Qt.ControlModifier | Qt.AltModifier


def _accepts_text(widget) -> bool:
    if isinstance(widget, QLineEdit):
        return not widget.isReadOnly()
    if isinstance(widget, (QTextEdit, QPlainTextEdit)):
        return not widget.isReadOnly()
    if isinstance(widget, QAbstractSpinBox):
        return not widget.isReadOnly()
    if isinstance(widget, QComboBox):
        return widget.isEditable()
    return False


def is_altgr_character(event) -> bool:
    """¿Es una pulsación Ctrl+Alt (o AltGr) que escribe un carácter visible?"""
    if (event.modifiers() & _CTRL_ALT) != _CTRL_ALT:
        return False
    text = event.text()
    return bool(text) and text.isprintable()


class AltGrGuard(QObject):
    def eventFilter(self, watched, event) -> bool:
        if (event.type() == QEvent.ShortcutOverride and is_altgr_character(event)
                and _accepts_text(QApplication.focusWidget())):
            event.accept()  # la tecla va al campo de texto en vez de al atajo
            return True
        return False


def install_altgr_guard(app: QApplication) -> AltGrGuard:
    guard = AltGrGuard(app)  # la app es su padre: vive tanto como ella
    app.installEventFilter(guard)
    return guard
