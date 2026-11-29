"""Cuadro para escribir el texto de una nota, de un cuadro de texto o un comentario."""

from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel,
                               QPlainTextEdit, QVBoxLayout)

from anotador.core.annotations import TEXT_BOX_FONT_SIZES


class TextDialog(QDialog):
    def __init__(self, title: str, text: str = "", parent=None,
                 font_size: float | None = None, hint: str = ""):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(380, 220)

        self.editor = QPlainTextEdit(self)
        self.editor.setPlainText(text)
        self.editor.selectAll()

        buttons = QDialogButtonBox(self)
        buttons.addButton("Aceptar", QDialogButtonBox.AcceptRole).setDefault(True)
        buttons.addButton("Cancelar", QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        keys = QLabel(hint or "Ctrl+Intro para aceptar · Esc para cancelar", self)
        keys.setStyleSheet("color: gray;")
        keys.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.addWidget(self.editor)
        # Solo en los cuadros de texto: tamaño de letra.
        self.size_box: QComboBox | None = None
        if font_size is not None:
            self.size_box = QComboBox(self)
            sizes = sorted({*TEXT_BOX_FONT_SIZES, font_size})
            for size in sizes:
                self.size_box.addItem(f"{size:g} pt", size)
            self.size_box.setCurrentIndex(sizes.index(font_size))
            row = QHBoxLayout()
            row.addWidget(QLabel("Tamaño de letra:", self))
            row.addWidget(self.size_box)
            row.addStretch()
            layout.addLayout(row)
        layout.addWidget(keys)
        layout.addWidget(buttons)

        # Intro hace salto de línea dentro del texto; Ctrl+Intro acepta.
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(keys), self, activated=self.accept)

    @property
    def text(self) -> str:
        return self.editor.toPlainText().strip()

    @property
    def font_size(self) -> float | None:
        return self.size_box.currentData() if self.size_box is not None else None

    @classmethod
    def ask(cls, parent, title: str, text: str = "", hint: str = "") -> str | None:
        """Devuelve el texto escrito, o ``None`` si se cancela."""
        dialog = cls(title, text, parent, hint=hint)
        return dialog.text if dialog.exec() == QDialog.Accepted else None

    @classmethod
    def ask_text_box(cls, parent, title: str, text: str,
                     font_size: float) -> tuple[str, float] | None:
        """Texto y tamaño de letra de un cuadro de texto, o ``None`` si se cancela."""
        dialog = cls(title, text, parent, font_size=font_size)
        return (dialog.text, dialog.font_size) if dialog.exec() == QDialog.Accepted else None
