"""Ventana «Apariencia»: tema (claro, oscuro o el de Windows) y color de acento.

Los cambios se ven al momento, como en Ajustes de macOS: no hay que pulsar Aceptar.
"""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QButtonGroup, QDialog, QDialogButtonBox, QGridLayout, QGroupBox,
                               QLabel, QRadioButton, QToolButton, QVBoxLayout)

from anotador.core.appearance import ACCENTS, THEME_LABELS, Accent, ThemeMode

from .icons import swatch_icon

SWATCHES_PER_ROW = 7


class AppearanceDialog(QDialog):
    def __init__(self, mode: ThemeMode, accent: Accent, on_change, parent=None):
        """``on_change(modo, acento)`` se llama cada vez que se elige algo."""
        super().__init__(parent)
        self.setWindowTitle("Apariencia")
        self._on_change = on_change
        self._mode, self._accent = mode, accent

        theme_box = QGroupBox("Tema", self)
        theme_layout = QVBoxLayout(theme_box)
        self._theme_group = QButtonGroup(self)
        self.theme_buttons: dict[ThemeMode, QRadioButton] = {}
        for value, label in THEME_LABELS.items():
            button = QRadioButton(label, theme_box)
            button.setChecked(value == mode)
            button.toggled.connect(lambda on, v=value: on and self._choose(mode=v))
            self._theme_group.addButton(button)
            theme_layout.addWidget(button)
            self.theme_buttons[value] = button

        accent_box = QGroupBox("Color de acento", self)
        accent_layout = QVBoxLayout(accent_box)
        grid = QGridLayout()  # las muestras, en filas de SWATCHES_PER_ROW
        grid.setSpacing(4)
        self._accent_group = QButtonGroup(self)
        self.accent_buttons: dict[str, QToolButton] = {}
        for index, choice in enumerate(ACCENTS):
            button = QToolButton(accent_box)
            button.setCheckable(True)
            button.setAutoRaise(True)
            color = QColor(choice.light)
            button.setIcon(swatch_icon((color.redF(), color.greenF(), color.blueF())))
            button.setIconSize(QSize(22, 22))
            button.setToolTip(choice.label)
            button.setAccessibleName(choice.label)
            button.setChecked(choice.key == accent.key)
            button.clicked.connect(lambda _=False, a=choice: self._choose(accent=a))
            self._accent_group.addButton(button)
            grid.addWidget(button, *divmod(index, SWATCHES_PER_ROW))
            self.accent_buttons[choice.key] = button
        grid.setColumnStretch(SWATCHES_PER_ROW, 1)
        accent_layout.addLayout(grid)
        self._accent_name = QLabel(accent.label, accent_box)
        self._accent_name.setObjectName("secondary")
        accent_layout.addWidget(self._accent_name)
        hint = QLabel("Se usa en la selección, los menús y el botón principal de cada "
                      "ventana. No cambia los colores de las anotaciones.", accent_box)
        hint.setObjectName("secondary")
        hint.setWordWrap(True)
        accent_layout.addWidget(hint)

        buttons = QDialogButtonBox(self)
        buttons.addButton("Cerrar", QDialogButtonBox.AcceptRole).setDefault(True)
        buttons.accepted.connect(self.accept)

        layout = QVBoxLayout(self)
        layout.addWidget(theme_box)
        layout.addWidget(accent_box)
        layout.addWidget(buttons, alignment=Qt.AlignRight)
        self.setMinimumWidth(340)

    def _choose(self, mode: ThemeMode | None = None, accent: Accent | None = None) -> None:
        self._mode = mode or self._mode
        self._accent = accent or self._accent
        self._accent_name.setText(self._accent.label)
        self._on_change(self._mode, self._accent)
