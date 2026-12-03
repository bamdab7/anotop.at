"""Ventana «Atajos de teclado» (F1).

La lista se saca de los menús y de la barra de anotación (ver
``MainWindow.shortcut_sections``), así que un atajo nuevo aparece aquí solo. No
bloquea la ventana principal: se pueden probar los atajos con ella abierta.
"""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLineEdit, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout)

from anotador.core.shortcuts import clean_label, matches_filter, spanish_shortcut

# Una sección: título y filas (qué hace, teclas).
Section = tuple[str, list[tuple[str, str]]]


def action_keys(action: QAction) -> str:
    """Las teclas de una acción, con nombres españoles («Ctrl+Mayús+A»)."""
    sequences = [s.toString(QKeySequence.PortableText) for s in action.shortcuts()]
    return spanish_shortcut(", ".join(s for s in sequences if s))


def action_rows(actions) -> list[tuple[str, str]]:
    """Filas de las acciones visibles que tienen atajo, sin repetir y en orden."""
    rows, seen = [], set()
    for action in actions:
        keys = action_keys(action)
        if (action.isSeparator() or action.menu() is not None or not action.isVisible()
                or not keys or action in seen):
            continue
        seen.add(action)
        rows.append((clean_label(action.iconText() or action.text()), keys))
    return rows


class ShortcutsDialog(QDialog):
    def __init__(self, sections: list[Section], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Atajos de teclado")
        self.resize(560, 640)

        self.filter_edit = QLineEdit(self)
        self.filter_edit.setPlaceholderText("Buscar un atajo o una tecla…")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(self._apply_filter)

        self.tree = QTreeWidget(self)
        self.tree.setColumnCount(2)
        self.tree.setHeaderLabels(["Acción", "Teclas"])
        self.tree.setRootIsDecorated(False)
        self.tree.setItemsExpandable(False)
        self.tree.setSelectionMode(QTreeWidget.NoSelection)
        self.tree.setFocusPolicy(Qt.NoFocus)
        header = self.tree.header()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setStretchLastSection(False)
        for title, rows in sections:
            section = QTreeWidgetItem(self.tree, [title])
            font = section.font(0)
            font.setBold(True)
            section.setFont(0, font)
            section.setFirstColumnSpanned(True)
            for label, keys in rows:
                QTreeWidgetItem(section, [label, keys])
        self.tree.expandAll()

        buttons = QDialogButtonBox(self)
        buttons.addButton("Cerrar", QDialogButtonBox.RejectRole)
        buttons.rejected.connect(self.close)

        layout = QVBoxLayout(self)
        layout.addWidget(self.filter_edit)
        layout.addWidget(self.tree)
        layout.addWidget(buttons)
        self.filter_edit.setFocus()

    def visible_rows(self) -> list[tuple[str, str]]:
        """Las filas que se ven ahora (para los tests)."""
        rows = []
        for i in range(self.tree.topLevelItemCount()):
            section = self.tree.topLevelItem(i)
            for j in range(section.childCount()):
                item = section.child(j)
                if not item.isHidden():
                    rows.append((item.text(0), item.text(1)))
        return rows

    def _apply_filter(self, query: str) -> None:
        for i in range(self.tree.topLevelItemCount()):
            section = self.tree.topLevelItem(i)
            in_title = matches_filter(query, section.text(0))
            any_shown = False
            for j in range(section.childCount()):
                item = section.child(j)
                shown = in_title or matches_filter(query, item.text(0), item.text(1))
                item.setHidden(not shown)
                any_shown |= shown
            section.setHidden(not any_shown)
