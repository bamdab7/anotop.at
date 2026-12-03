"""«Informar de un problema»: prepara una issue de GitHub y la abre en el navegador.

Se usa desde «Ayuda › Informar de un problema…» y cuando la app falla (ver
``crash.py``), en ese caso con el detalle del error ya puesto. No envía nada por su
cuenta: la persona ve todo el texto antes y lo envía desde GitHub con su cuenta.
"""

from pathlib import Path

import PySide6
from PySide6.QtCore import QUrl, qVersion
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QButtonGroup, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QRadioButton, QVBoxLayout)

from anotador import GITHUB_REPO, __version__
from anotador.core.report import (ReportKind, anonymize, issue_url, report_text,
                                  system_summary)


def app_system_summary() -> str:
    return system_summary(__version__, {"Qt": qVersion(), "PySide6": PySide6.__version__})


class ReportDialog(QDialog):
    def __init__(self, parent=None, details: str = "", log_path: Path | None = None,
                 open_url=QDesktopServices.openUrl, can_report: bool = True):
        """Con ``details`` (el texto de un error) es el aviso de «Algo ha fallado».
        ``open_url`` se puede cambiar en las pruebas para no abrir el navegador.
        Con ``can_report=False`` no se menciona GitHub: solo se ve el error y el registro."""
        super().__init__(parent)
        self._open_url = open_url
        self._details = anonymize(details)
        self._system = anonymize(app_system_summary())
        self._log_path = log_path
        crashed = bool(details)
        self.setWindowTitle("Algo ha fallado" if crashed else "Informar de un problema")
        self.setMinimumWidth(500)

        if crashed and not can_report:
            intro = QLabel(
                "<b>La app ha tenido un error inesperado.</b><br>Puede que siga "
                "funcionando, pero por si acaso guarda tu trabajo con <i>Guardar como</i> "
                "en otro archivo.", self)
        elif crashed:
            intro = QLabel(
                "<b>La app ha tenido un error inesperado.</b><br>Puede que siga "
                "funcionando, pero por si acaso guarda tu trabajo con <i>Guardar como</i> "
                "en otro archivo.<br><br>Si informas del error se podrá arreglar. Cuenta "
                "en GitHub qué estabas haciendo cuando pasó.", self)
        else:
            intro = QLabel("Avisa de un error o propón una mejora. Se abrirá la página "
                           "de GitHub del proyecto con el formulario ya preparado.", self)
        intro.setWordWrap(True)

        self.bug_option = QRadioButton("Algo no funciona", self)
        self.idea_option = QRadioButton("Tengo una idea o una sugerencia", self)
        self.bug_option.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.bug_option)
        group.addButton(self.idea_option)
        group.buttonToggled.connect(lambda *_: self._update_preview())

        self.title_edit = QLineEdit(self)
        self.title_edit.setPlaceholderText("Resumen en una frase (opcional)")
        self.title_edit.textChanged.connect(self._update_preview)

        preview_label = QLabel("Se incluye esta información (no lleva el nombre de tus "
                               "archivos ni tu nombre de usuario):", self)
        preview_label.setWordWrap(True)
        preview_label.setObjectName("secondary")
        self.preview = QPlainTextEdit(self)
        self.preview.setReadOnly(True)
        self.preview.setMinimumHeight(150 if crashed else 110)

        account = QLabel("Para enviarlo hace falta una cuenta de GitHub (es gratis). Si no "
                         "tienes, pulsa <b>Copiar la información</b> y mándala por otro "
                         "medio.", self)
        account.setWordWrap(True)
        account.setObjectName("secondary")

        self.github_button = QPushButton("Abrir en GitHub", self)
        self.github_button.setDefault(True)
        self.github_button.clicked.connect(self._open_github)
        self.copy_button = QPushButton("Copiar la información", self)
        self.copy_button.clicked.connect(self._copy)
        close = QPushButton("Cerrar", self)
        close.clicked.connect(self.reject)

        buttons = QHBoxLayout()
        buttons.addWidget(self.copy_button)
        if log_path is not None and log_path.exists():
            self.log_button = QPushButton("Ver el registro de errores", self)
            self.log_button.setToolTip(str(log_path))
            self.log_button.clicked.connect(
                lambda: self._open_url(QUrl.fromLocalFile(str(log_path))))
            buttons.addWidget(self.log_button)
        buttons.addStretch(1)
        buttons.addWidget(close)
        buttons.addWidget(self.github_button)

        layout = QVBoxLayout(self)
        layout.setSpacing(10)
        layout.addWidget(intro)
        if crashed:  # un error siempre es «algo no funciona»: no se pregunta
            self.bug_option.hide()
            self.idea_option.hide()
        else:
            layout.addWidget(self.bug_option)
            layout.addWidget(self.idea_option)
        if can_report:
            layout.addWidget(self.title_edit)
        else:
            self.title_edit.hide()
            account.hide()
            self.github_button.hide()
            preview_label.setText("Detalle del error:")
        layout.addWidget(preview_label)
        layout.addWidget(self.preview)
        if can_report:
            layout.addWidget(account)
        layout.addLayout(buttons)
        self._update_preview()

    def showEvent(self, event) -> None:
        # Los textos van en varias líneas y Qt no siempre calcula bien su alto: se
        # ajusta al ancho real para que no se monten unos sobre otros.
        super().showEvent(event)
        needed = self.layout().totalHeightForWidth(self.width())
        if needed > self.height():
            self.resize(self.width(), needed)

    @property
    def kind(self) -> ReportKind:
        return ReportKind.BUG if self.bug_option.isChecked() else ReportKind.IDEA

    def _details_for_kind(self) -> str:
        return self._details if self.kind == ReportKind.BUG else ""

    def _update_preview(self) -> None:
        self.preview.setPlainText(report_text(self._system, "",
                                              self._details_for_kind()))

    def url(self) -> str:
        return issue_url(GITHUB_REPO, self.kind, self._system, self.title_edit.text(),
                         self._details_for_kind())

    def _open_github(self) -> None:
        self._open_url(QUrl(self.url()))
        self.accept()

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(report_text(
            self._system, self.title_edit.text(), self._details_for_kind()))
        self.copy_button.setText("Copiado")
