"""Ventana principal."""

import os
import sys
from datetime import datetime
from functools import partial
from pathlib import Path

from PySide6.QtCore import QSettings, Qt, QTimer
from PySide6.QtGui import QAction, QGuiApplication, QIntValidator, QKeySequence
from PySide6.QtWidgets import (QApplication, QComboBox, QDockWidget, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QMainWindow, QMenu, QMessageBox, QStackedWidget,
                               QToolButton, QVBoxLayout, QWidget)

from anotador import APP_NAME, GITHUB_REPO, REPORTING_ENABLED, __version__
from anotador.core.annotations import TEXT_BOX_FONT_SIZE, MarkupKind
from anotador.core.backup import (Backup, delete_backup, find_backup, remove_old_backups,
                                   working_copy, write_backup)
from anotador.core.appearance import Accent, ThemeMode, accent, theme_mode
from anotador.core.document import DocumentError, PdfDocument
from anotador.core.geometry import MAX_ZOOM, MIN_ZOOM, is_landscape
from anotador.core.positions import last_page, remember_page
from anotador.core.recent import add_recent, recent_labels, remove_recent
from anotador.core.report import LOG_FILE_NAME
from anotador.core.shortcuts import clean_label
from anotador.core.tabs import find_open, tab_title, tabs_to_restore
from anotador.core.toolbar_layout import (AnnotationBarPosition, annotation_position,
                                          hidden_items)

from .annotate_toolbar import AnnotateToolBar
from .appearance_dialog import AppearanceDialog
from .crash import log_folder
from .icons import icon
from .page_view import FitMode, PageView
from .selection_bar import SelectionBar
from .text_dialog import TextDialog
from .search_bar import SearchBar
from .side_panel import SidePanel
from .toolbars import CustomizeDialog, ToolBar, ToolbarPrefs
from .report_dialog import ReportDialog
from .shortcuts_dialog import Section, ShortcutsDialog, action_rows
from .update_dialog import UpdateDialog
from .linux_dialog import LinuxIntegrationDialog
from .windows_dialog import DoubleClickDialog
from . import theme
from .widgets import (DocumentTabBar, Pill, RestoreTabsBar, SegmentedControl, TitleBlock,
                      Toast)

# Dónde se guardan las preferencias (registro de Windows). Son los nombres que tenía la
# app antes de llamarse Anotop.at: no los cambies o se perderán las preferencias.
SETTINGS_ORG = "AnotadorPDF"
SETTINGS_APP = "Anotador PDF"
# Si existe, las preferencias van a un archivo en esa carpeta en vez de al registro
# (para llevar la app en un USB, o para probarla sin tocar las preferencias reales).
SETTINGS_DIR_ENV = "ANOTADOR_SETTINGS_DIR"
ZOOM_PRESETS = [50, 75, 100, 125, 150, 200, 300, 400]  # en %
FIT_WIDTH_TEXT = "Ajustar al ancho"
ACTION_ICONS = {"side_panel": "side_panel", "open": "open", "save": "save",
                "save_as": "save_as", "undo": "undo", "redo": "redo",
                "previous_page": "previous", "next_page": "next", "zoom_in": "zoom_in",
                "zoom_out": "zoom_out", "fit_width": "fit_width", "fit_page": "fit_page",
                "find": "find", "night": "night", "copy": "copy", "customize": "settings",
                "markup": "markup"}  # acción (self.act_…) → icono
FIT_PAGE_TEXT = "Ajustar a la página"
# Teclas que no están en ningún menú (las gestiona la vista de la página o la ventana).
OTHER_SHORTCUTS = [
    ("Página anterior / siguiente", "← / →"),
    ("Primera página / última página", "Inicio / Fin"),
    ("Acercar o alejar", "Ctrl + rueda, o pellizcar"),
    ("Borrar la anotación seleccionada", "Supr"),
    ("Soltar la herramienta o la selección", "Esc"),
    ("Salir de pantalla completa", "Esc"),
    ("Aceptar al escribir una nota o un cuadro", "Ctrl+Intro"),
    ("Seleccionar una palabra / una línea", "Doble clic / triple clic"),
]
BACKUP_DIR_NAME = "copias"  # dentro de la carpeta del registro de errores (AppData)
BACKUP_DELAY_MS = 3000  # la copia se hace este tiempo después del último cambio
SIDE_PANEL_WIDTH = 200  # ancho del panel lateral la primera vez (px)


def open_settings() -> QSettings:
    """Preferencias de la app (el registro de Windows, o un archivo si existe
    ``ANOTADOR_SETTINGS_DIR``)."""
    folder = os.environ.get(SETTINGS_DIR_ENV)
    if folder:
        return QSettings(str(Path(folder) / "AnotadorPDF.ini"), QSettings.IniFormat)
    # Formato por defecto (en Windows, el registro); las pruebas pueden cambiarlo.
    return QSettings(QSettings.defaultFormat(), QSettings.UserScope,
                     SETTINGS_ORG, SETTINGS_APP)


def load_appearance(settings: QSettings) -> tuple[ThemeMode, Accent]:
    """Tema y color de acento guardados. Se leen antes de crear la ventana, porque los
    iconos se dibujan ya con los colores del tema."""
    return (theme_mode(settings.value("appearance/theme")),
            accent(settings.value("appearance/accent")))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self._last_dir = str(Path.home())
        # Ajuste con el que se abren los documentos nuevos: el último que eligió el
        # usuario (modo, zoom). Las diapositivas se abren siempre con «Ajustar a la página».
        self._preferred_fit: tuple[FitMode, float] = (FitMode.NONE, 1.0)
        self._auto_fitting = False
        self._closing_for_update = False  # al actualizar ya se preguntó por los cambios
        self._closing = False  # cerrando la ventana: las pestañas se quitan, no se cierran
        self._shortcuts_dialog: ShortcutsDialog | None = None
        # Copias de seguridad (ver core/backup.py): documentos con cambios aún sin
        # copiar, y de cada documento con copia, su ruta y en qué cambio se hizo.
        self._backup_pending: set[PdfDocument] = set()
        self._backed_up: dict[PdfDocument, tuple[Path, int]] = {}
        self._backup_timer = QTimer(self)
        self._backup_timer.setSingleShot(True)
        self._backup_timer.setInterval(BACKUP_DELAY_MS)
        self._backup_timer.timeout.connect(self._write_backups)
        # Pantalla completa (F11): si el panel lateral estaba a la vista al entrar.
        self._side_panel_before_full_screen = False
        self._maximized_before_full_screen = False

        # Una vista por documento abierto (una por pestaña), en el mismo orden que las
        # pestañas. Así cada una conserva su página, zoom y selección. Sin documentos
        # se ve ``_empty_view``, que solo muestra «Abre un PDF…».
        self._views: list[PageView] = []
        self._active_view: PageView | None = None
        self._empty_view = PageView(self)
        self.view_stack = QStackedWidget(self)
        self.view_stack.addWidget(self._empty_view)

        self.tab_bar = DocumentTabBar(self)
        self.tab_bar.currentChanged.connect(self._on_tab_changed)
        self.tab_bar.tabCloseRequested.connect(self.close_tab)
        self.tab_bar.closeOthersRequested.connect(self._close_other_tabs)
        self.tab_bar.tabMoved.connect(self._on_tab_moved)
        self.tab_row = QWidget(self)
        self.tab_row.setObjectName("tab_row")
        self.tab_row.setAttribute(Qt.WA_StyledBackground)
        tab_layout = QHBoxLayout(self.tab_row)
        tab_layout.setContentsMargins(6, 0, 6, 0)
        tab_layout.setSpacing(2)
        tab_layout.addWidget(self.tab_bar, 1)
        self.new_tab_button = QToolButton(self.tab_row)
        self.new_tab_button.setAutoRaise(True)
        self.new_tab_button.setIcon(icon("add"))
        self.new_tab_button.setText("+")
        self.new_tab_button.setToolTip("Abrir otro PDF en una pestaña nueva (Ctrl+O)")
        self.new_tab_button.clicked.connect(self.open_dialog)
        tab_layout.addWidget(self.new_tab_button)
        self.tab_row.hide()

        self.restore_bar = RestoreTabsBar(self)
        self.restore_bar.accepted.connect(self.restore_tabs)
        self.restore_bar.dismissed.connect(self._forget_saved_tabs)

        self.search_bar = SearchBar(self)
        self.search_bar.hide()
        self.search_bar.current_page_getter = lambda: self.view.current_page
        central = QWidget(self)
        central.setObjectName("central")
        central.setAttribute(Qt.WA_StyledBackground)
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)
        central_layout.addWidget(self.restore_bar)
        central_layout.addWidget(self.tab_row)
        central_layout.addWidget(self.search_bar)
        central_layout.addWidget(self.view_stack)
        self.setCentralWidget(central)

        self.side_panel = SidePanel(self)
        self.side_dock = QDockWidget("Panel lateral", self)
        self.side_dock.setObjectName("side_panel")
        sidebar = QWidget(self)
        sidebar.setObjectName("sidebar")
        sidebar.setAttribute(Qt.WA_StyledBackground)
        self.sidebar_switch = SegmentedControl(
            [(icon("thumbnails"), "Miniaturas"), (icon("outline"), "Índice"),
             (icon("annotations"), "Anotaciones")], sidebar)
        self.sidebar_switch.currentChanged.connect(self.side_panel.setCurrentIndex)
        self.side_panel.currentChanged.connect(self.sidebar_switch.set_current)
        self.side_panel.tabBar().hide()  # lo sustituye el control segmentado
        sidebar_layout = QVBoxLayout(sidebar)
        sidebar_layout.setContentsMargins(10, 10, 6, 0)
        sidebar_layout.setSpacing(8)
        sidebar_layout.addWidget(self.sidebar_switch)
        sidebar_layout.addWidget(self.side_panel)
        self.side_dock.setWidget(sidebar)
        self.side_dock.setTitleBarWidget(QWidget(self.side_dock))  # sin barra de título
        self.side_dock.setFeatures(QDockWidget.DockWidgetClosable)
        self.side_dock.setAllowedAreas(Qt.LeftDockWidgetArea)
        self.addDockWidget(Qt.LeftDockWidgetArea, self.side_dock)
        self.resizeDocks([self.side_dock], [SIDE_PANEL_WIDTH], Qt.Horizontal)
        self.toast = Toast(self.view_stack)  # avisos breves sobre el documento
        self.setAcceptDrops(True)
        self.resize(1000, 800)

        self._create_actions()
        self._create_menus()
        self._create_toolbars()

        # Las barras, el panel lateral y el buscador son de la ventana y trabajan
        # siempre con la vista de la pestaña activa (``self.view``).
        self.side_panel.pageRequested.connect(self._on_page_requested)
        self.search_bar.resultsChanged.connect(lambda r: self.view.set_search_results(r))
        self.search_bar.hitSelected.connect(lambda hit: self.view.show_hit(hit))
        self.search_bar.closed.connect(lambda: self.view.setFocus())
        self.annotate_bar.markupRequested.connect(self._add_markup)
        self.annotate_bar.toolSelected.connect(self._on_tool_selected)
        self.annotate_bar.penChanged.connect(self._set_pen)
        self.side_panel.annotationActivated.connect(self._show_annotation)
        self.side_panel.annotationDeleteRequested.connect(self._delete_annotation)
        self.side_panel.annotationEditRequested.connect(self._edit_annotation)
        self.side_panel.annotationCommentRequested.connect(self._edit_comment)
        # Si Windows pasa de claro a oscuro (o al revés) con la app abierta.
        QGuiApplication.styleHints().colorSchemeChanged.connect(
            self._on_system_theme_changed)
        self._follows_system_theme = True

        self._settings = self._open_settings()
        self._setup_view(self._empty_view)
        self.act_night.setChecked(self._settings.value("night_mode", False, type=bool))
        self._apply_toolbar_prefs(self._load_toolbar_prefs())
        self._rebuild_recent_menu()
        self._restore_session()
        try:
            remove_old_backups(self._backup_folder(), datetime.now())
        except OSError:
            pass
        self._offer_saved_tabs()
        self._update_ui()

    @property
    def view(self) -> PageView:
        """Vista del documento de la pestaña activa (o la vacía si no hay ninguno)."""
        index = self.tab_bar.currentIndex()
        return self._views[index] if 0 <= index < len(self._views) else self._empty_view

    @property
    def _doc(self) -> PdfDocument | None:
        return self.view.document

    @property
    def documents(self) -> list[PdfDocument]:
        """Documentos abiertos, en el orden de las pestañas. Al abrir un PDF, su pestaña
        se activa un momento antes de tener el documento puesto: esa aún no cuenta."""
        return [view.document for view in self._views if view.document is not None]

    def _setup_view(self, view: PageView) -> None:
        """Conecta una vista nueva con la ventana. Sus avisos solo cuentan mientras su
        pestaña está activa (las demás no se ven, pero pueden avisar al cambiar de tamaño)."""
        for signal, slot in (
                (view.currentPageChanged, self._on_page_changed),
                (view.currentPageChanged, self.side_panel.set_current_page),
                (view.zoomChanged, self._on_zoom_changed),
                (view.zoomChanged, self._remember_zoom),
                (view.fitModeChanged, self._on_fit_mode_changed),
                (view.selectionChanged, self.annotate_bar.set_has_selection),
                (view.selectionChanged, self.act_copy.setEnabled),
                (view.toolChanged, self.annotate_bar.set_tool),
                (view.annotationSelected, self.side_panel.select_annotation),
                (view.noteRequested, self._create_note),
                (view.textBoxRequested, self._create_text_box),
                (view.moveRequested, self._move_annotation),
                (view.editRequested, self._edit_annotation),
                (view.deleteRequested, self._delete_annotation),
                (view.colorRequested, self._change_color),
                (view.commentRequested, self._edit_comment),
                (view.fontSizeRequested, self._change_font_size),
                (view.resizeRequested, self._resize_text_box),
                (view.inkRequested, self._create_ink),
                (view.eraseRequested, self._erase_ink),
                (view.eraseStarted, self._begin_erase),
                (view.eraseFinished, self._end_erase)):
            signal.connect(partial(self._if_active, view, slot))
        view.set_selection_bar(SelectionBar(
            [*self.annotate_bar.markup_actions.values(), self.act_copy]))
        view.set_pen(self.annotate_bar.color, self.annotate_bar.pen_width)
        view.set_night_mode(self.act_night.isChecked())

    def _if_active(self, view: PageView, slot, *args) -> None:
        if view is self.view:
            slot(*args)

    def _set_pen(self, color, width: float) -> None:
        for view in (self._empty_view, *self._views):
            view.set_pen(color, width)

    @staticmethod
    def _open_settings() -> QSettings:
        return open_settings()

    # ---- Construcción ------------------------------------------------------

    def _create_actions(self) -> None:
        self.act_open = QAction("&Abrir…", self)
        self.act_open.setShortcut(QKeySequence.Open)
        self.act_open.setToolTip("Abrir un PDF (Ctrl+O)")
        self.act_open.triggered.connect(self.open_dialog)

        self.act_save = QAction("&Guardar", self)
        self.act_save.setShortcut(QKeySequence.Save)
        self.act_save.setToolTip("Guardar las anotaciones en el PDF (Ctrl+S)")
        self.act_save.triggered.connect(self.save)

        self.act_save_as = QAction("Guardar &como…", self)
        self.act_save_as.setShortcut(QKeySequence("Ctrl+Shift+S"))
        self.act_save_as.triggered.connect(self.save_as)

        self.act_save_as.setToolTip("Guardar en otro archivo (Ctrl+Mayús+S)")

        self.act_copy = QAction("&Copiar", self)
        self.act_copy.setShortcut(QKeySequence.Copy)
        self.act_copy.setShortcutContext(Qt.WidgetShortcut)  # Ctrl+C lo gestiona la vista
        self.act_copy.triggered.connect(lambda: self.view.copy_selection())

        self.act_undo = QAction("&Deshacer", self)
        self.act_undo.setShortcut(QKeySequence.Undo)
        self.act_undo.triggered.connect(self.undo)

        self.act_redo = QAction("&Rehacer", self)
        self.act_redo.setShortcuts([QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z")])
        self.act_redo.triggered.connect(self.redo)

        self.act_night = QAction("Modo &noche", self)
        self.act_night.setCheckable(True)
        self.act_night.setShortcut(QKeySequence("Ctrl+I"))
        self.act_night.setToolTip("Página oscura y texto claro (Ctrl+I). No cambia el PDF.")
        self.act_night.toggled.connect(self._set_night_mode)

        self.act_close_tab = QAction("&Cerrar pestaña", self)
        self.act_close_tab.setShortcuts([QKeySequence("Ctrl+W"), QKeySequence("Ctrl+F4")])
        self.act_close_tab.setToolTip("Cerrar el documento de esta pestaña (Ctrl+W)")
        self.act_close_tab.triggered.connect(lambda: self.close_tab(self.tab_bar.currentIndex()))

        self.act_next_tab = QAction("Pestaña siguiente", self)
        self.act_next_tab.setShortcut(QKeySequence("Ctrl+Tab"))
        self.act_next_tab.triggered.connect(lambda: self._cycle_tab(1))

        self.act_previous_tab = QAction("Pestaña anterior", self)
        self.act_previous_tab.setShortcut(QKeySequence("Ctrl+Shift+Tab"))
        self.act_previous_tab.triggered.connect(lambda: self._cycle_tab(-1))

        self.act_quit = QAction("&Salir", self)
        self.act_quit.setShortcut(QKeySequence("Ctrl+Q"))
        self.act_quit.triggered.connect(self.close)

        self.act_zoom_in = QAction("Acercar", self)
        self.act_zoom_in.setShortcuts([QKeySequence.ZoomIn, QKeySequence("Ctrl+=")])
        self.act_zoom_in.setToolTip("Acercar (Ctrl++)")
        self.act_zoom_in.triggered.connect(lambda: self.view.zoom_in())

        self.act_zoom_out = QAction("Alejar", self)
        self.act_zoom_out.setShortcut(QKeySequence.ZoomOut)
        self.act_zoom_out.setToolTip("Alejar (Ctrl+-)")
        self.act_zoom_out.triggered.connect(lambda: self.view.zoom_out())

        self.act_actual_size = QAction("Tamaño real (100 %)", self)
        self.act_actual_size.setShortcut(QKeySequence("Ctrl+0"))
        self.act_actual_size.triggered.connect(lambda: self.view.set_zoom(1.0))

        self.act_fit_width = QAction("Ajustar al ancho", self)
        self.act_fit_width.setCheckable(True)
        self.act_fit_width.setShortcut(QKeySequence("Ctrl+2"))
        self.act_fit_width.setToolTip("Ajustar al ancho (Ctrl+2)")
        self.act_fit_width.toggled.connect(
            lambda on: self._set_fit_mode(FitMode.WIDTH, on))

        self.act_fit_page = QAction(FIT_PAGE_TEXT, self)
        self.act_fit_page.setCheckable(True)
        self.act_fit_page.setShortcut(QKeySequence("Ctrl+1"))
        self.act_fit_page.setToolTip("Ver la página entera (Ctrl+1)")
        self.act_fit_page.toggled.connect(
            lambda on: self._set_fit_mode(FitMode.PAGE, on))

        self.act_side_panel = self.side_dock.toggleViewAction()
        self.act_side_panel.setText("Panel lateral")
        self.act_side_panel.setShortcut(QKeySequence("F9"))
        self.act_side_panel.setToolTip("Mostrar u ocultar el panel lateral (F9)")

        self.act_find = QAction("&Buscar…", self)
        self.act_find.setShortcut(QKeySequence.Find)
        self.act_find.setToolTip("Buscar en el documento (Ctrl+F)")
        self.act_find.triggered.connect(self.search_bar.open_bar)

        self.act_find_next = QAction("Buscar &siguiente", self)
        self.act_find_next.setShortcut(QKeySequence.FindNext)
        self.act_find_next.triggered.connect(self._find_next)

        self.act_find_previous = QAction("Buscar &anterior", self)
        self.act_find_previous.setShortcut(QKeySequence.FindPrevious)
        self.act_find_previous.triggered.connect(self._find_previous)

        self.act_previous_page = QAction("Página anterior", self)
        self.act_previous_page.setShortcut(QKeySequence("Ctrl+PgUp"))
        self.act_previous_page.setToolTip("Página anterior (Ctrl+RePág)")
        self.act_previous_page.triggered.connect(
            lambda: self.view.go_to_page(self.view.current_page - 1))

        self.act_next_page = QAction("Página siguiente", self)
        self.act_next_page.setShortcut(QKeySequence("Ctrl+PgDown"))
        self.act_next_page.setToolTip("Página siguiente (Ctrl+AvPág)")
        self.act_next_page.triggered.connect(
            lambda: self.view.go_to_page(self.view.current_page + 1))

        self.act_full_screen = QAction("&Pantalla completa", self)
        self.act_full_screen.setCheckable(True)
        self.act_full_screen.setShortcut(QKeySequence("F11"))
        self.act_full_screen.setToolTip("Leer a pantalla completa, sin barras (F11; "
                                        "Esc para salir)")
        self.act_full_screen.toggled.connect(self.set_full_screen)

        self.act_markup = QAction("Herramientas de &marcación", self)
        self.act_markup.setCheckable(True)
        self.act_markup.setShortcut(QKeySequence("Ctrl+Shift+A"))
        self.act_markup.setToolTip("Mostrar u ocultar las herramientas de marcación "
                                   "(Ctrl+Mayús+A)")
        self.act_markup.toggled.connect(self._set_markup_visible)

        self.act_double_click = QAction("Abrir PDFs con &doble clic…", self)
        self.act_double_click.setToolTip(
            "Añadir Anotop.at al menú de aplicaciones y abrir los PDF con doble clic"
            if sys.platform.startswith("linux") else
            "Registrar Anotop.at en Windows para abrir los PDF con doble clic")
        self.act_double_click.triggered.connect(self.show_double_click_dialog)

        self.act_updates = QAction("Buscar &actualizaciones…", self)
        self.act_updates.triggered.connect(self.show_update_dialog)

        self.act_report = QAction("&Informar de un problema…", self)
        self.act_report.setToolTip("Avisar de un error o proponer una mejora en GitHub")
        self.act_report.triggered.connect(self.show_report_dialog)
        self.act_report.setVisible(REPORTING_ENABLED)

        self.act_shortcuts = QAction("Atajos de &teclado", self)
        self.act_shortcuts.setShortcut(QKeySequence("F1"))
        self.act_shortcuts.setToolTip("Ver todos los atajos de teclado (F1)")
        self.act_shortcuts.triggered.connect(self.show_shortcuts_dialog)

        self.act_about = QAction(f"Acerca de {APP_NAME}", self)
        self.act_about.triggered.connect(self.show_about)

        self.act_customize = QAction("&Personalizar barras de herramientas…", self)
        self.act_customize.triggered.connect(self.customize_toolbars)

        self.act_menu_bar = QAction("Mostrar la barra de &menús", self)
        self.act_menu_bar.setCheckable(True)
        self.act_menu_bar.setShortcut(QKeySequence("Ctrl+M"))
        self.act_menu_bar.toggled.connect(self._set_menu_bar_visible)

        self.act_appearance = QAction("&Apariencia…", self)
        self.act_appearance.setToolTip("Tema claro u oscuro y color de acento")
        self.act_appearance.triggered.connect(self.show_appearance_dialog)
        self._set_action_icons()

    def _set_action_icons(self) -> None:
        for action, name in ACTION_ICONS.items():
            getattr(self, f"act_{action}").setIcon(icon(name))

    def _create_menus(self) -> None:
        """Archivo, Editar y Ver. Se ven en el botón ☰ y, si se quiere, en la barra
        de menús clásica (son los mismos menús en los dos sitios)."""
        file_menu = self.menuBar().addMenu("&Archivo")
        file_menu.addAction(self.act_open)
        self.recent_menu = file_menu.addMenu("Abrir &reciente")
        file_menu.addAction(self.act_save)
        file_menu.addAction(self.act_save_as)
        file_menu.addAction(self.act_close_tab)
        file_menu.addSeparator()
        file_menu.addAction(self.act_double_click)
        file_menu.addSeparator()
        file_menu.addAction(self.act_quit)

        edit_menu = self.menuBar().addMenu("&Editar")
        edit_menu.addAction(self.act_undo)
        edit_menu.addAction(self.act_redo)
        edit_menu.addSeparator()
        edit_menu.addAction(self.act_copy)
        edit_menu.addSeparator()
        edit_menu.addAction(self.act_find)
        edit_menu.addAction(self.act_find_next)
        edit_menu.addAction(self.act_find_previous)

        # En el menú se ven nombres completos; en la barra, los símbolos + y −.
        view_menu = self.menuBar().addMenu("&Ver")
        view_menu.addAction(self.act_side_panel)
        view_menu.addAction(self.act_markup)
        view_menu.addAction(self.act_full_screen)
        view_menu.addSeparator()
        view_menu.addAction(self.act_previous_page)
        view_menu.addAction(self.act_next_page)
        view_menu.addAction(self.act_previous_tab)
        view_menu.addAction(self.act_next_tab)
        view_menu.addSeparator()
        view_menu.addAction(self.act_zoom_in)
        view_menu.addAction(self.act_zoom_out)
        view_menu.addAction(self.act_actual_size)
        view_menu.addAction(self.act_fit_width)
        view_menu.addAction(self.act_fit_page)
        view_menu.addSeparator()
        view_menu.addAction(self.act_night)
        view_menu.addSeparator()
        view_menu.addAction(self.act_appearance)
        view_menu.addAction(self.act_customize)
        view_menu.addAction(self.act_menu_bar)

        help_menu = self.menuBar().addMenu("Ay&uda")
        help_menu.addAction(self.act_shortcuts)
        help_menu.addAction(self.act_updates)
        help_menu.addAction(self.act_report)
        help_menu.addSeparator()
        help_menu.addAction(self.act_about)

        self.app_menu = QMenu("Menú", self)
        for menu in (file_menu, edit_menu, view_menu, help_menu):
            self.app_menu.addMenu(menu)
        self.app_menu.addSeparator()
        self.app_menu.addAction(self.act_appearance)
        self.app_menu.addAction(self.act_customize)
        self.app_menu.addAction(self.act_double_click)
        self.app_menu.addAction(self.act_menu_bar)
        self.app_menu.addAction(self.act_updates)
        self.app_menu.addSeparator()
        self.app_menu.addAction(self.act_quit)

    def _create_toolbars(self) -> None:
        """Barra superior al estilo de Vista Previa (macOS).

        A la izquierda, el panel lateral y el nombre del documento; en el centro,
        páginas y zoom en «pastillas»; a la derecha, archivo, marcación, buscar,
        modo noche y el menú «⋯». Las herramientas de marcación van en otra barra,
        debajo y centrada, que se muestra u oculta con su botón.
        """
        bar = ToolBar("Barra superior", "main_toolbar", self)
        self.main_bar = bar
        self.addToolBar(Qt.TopToolBarArea, bar)

        bar.add_item("side_panel", "Panel lateral", self.act_side_panel, text=False)
        self.title_block = TitleBlock(self)
        bar.add_item("title", "Nombre del documento y página", self.title_block, text=False)

        bar.new_section()
        self.page_edit = QLineEdit(self)
        self.page_edit.setFixedWidth(36)
        self.page_edit.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.page_edit.setToolTip("Escribe un número de página y pulsa Intro")
        self.page_edit.returnPressed.connect(self._on_page_entered)
        self.page_edit.editingFinished.connect(self._show_current_page)
        self.page_total = QLabel(" / 0", self)
        self.page_total.setObjectName("secondary")
        pages = Pill(self.act_previous_page, self.page_edit, self.page_total,
                     self.act_next_page, parent=self)
        bar.add_item("pages", "Páginas (anterior, número, siguiente)", pages, text=False)
        self.zoom_box = QComboBox(self)
        self.zoom_box.setEditable(True)
        self.zoom_box.setInsertPolicy(QComboBox.NoInsert)
        self.zoom_box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.zoom_box.setMinimumContentsLength(5)  # «100 %»; la lista se abre más ancha
        self.zoom_box.view().setMinimumWidth(40 + max(
            self.zoom_box.fontMetrics().horizontalAdvance(text)
            for text in (FIT_WIDTH_TEXT, FIT_PAGE_TEXT)))
        self.zoom_box.setToolTip("Zoom: elige un valor o escribe un porcentaje")
        self.zoom_box.addItem(FIT_WIDTH_TEXT, FitMode.WIDTH)
        self.zoom_box.addItem(FIT_PAGE_TEXT, FitMode.PAGE)
        for percent in ZOOM_PRESETS:
            self.zoom_box.addItem(f"{percent} %", percent)
        self.zoom_box.activated.connect(self._on_zoom_chosen)
        self.zoom_box.lineEdit().returnPressed.connect(self._on_zoom_typed)
        zoom = Pill(self.act_zoom_out, self.zoom_box, self.act_zoom_in, parent=self)
        bar.add_item("zoom", "Zoom (alejar, porcentaje, acercar)", zoom, text=False)
        bar.add_item("fit_width", FIT_WIDTH_TEXT, self.act_fit_width, text=False)
        bar.add_item("fit_page", FIT_PAGE_TEXT, self.act_fit_page, text=False)

        bar.new_section()
        bar.add_item("open", "Abrir", self.act_open)
        bar.add_item("save", "Guardar", self.act_save)
        bar.add_item("save_as", "Guardar como", self.act_save_as)
        bar.add_item("undo", "Deshacer", self.act_undo)
        bar.add_item("redo", "Rehacer", self.act_redo)
        bar.new_group()
        bar.add_item("markup", "Marcación", self.act_markup)
        bar.add_item("find", "Buscar", self.act_find)
        bar.add_item("night", "Modo noche", self.act_night)
        menu_button = QToolButton(self)
        self.menu_button = menu_button
        menu_button.setIcon(icon("more"))
        menu_button.setText("Más")
        menu_button.setToolTip("Más opciones")
        menu_button.setMenu(self.app_menu)
        menu_button.setPopupMode(QToolButton.InstantPopup)
        menu_button.setAutoRaise(True)
        bar.add_item("menu", "Más", menu_button, fixed=True, text=False)

        self.annotate_bar = AnnotateToolBar(self)
        self.addToolBarBreak(Qt.TopToolBarArea)  # las herramientas, en su propia fila
        self.addToolBar(Qt.TopToolBarArea, self.annotate_bar)

        for toolbar in (self.main_bar, self.annotate_bar):
            toolbar.customizeRequested.connect(self.customize_toolbars)
            toolbar.hiddenChanged.connect(self._toggle_toolbar_item)

        # Los atajos de teclado tienen que funcionar aunque el botón o la barra de
        # menús estén ocultos: registramos todas las acciones en la ventana.
        self.addActions([
            self.act_open, self.act_save, self.act_save_as, self.act_quit, self.act_undo,
            self.act_redo, self.act_find, self.act_find_next, self.act_find_previous,
            self.act_side_panel, self.act_zoom_in, self.act_zoom_out, self.act_actual_size,
            self.act_fit_width, self.act_fit_page, self.act_night, self.act_previous_page,
            self.act_next_page, self.act_menu_bar, self.act_markup, self.act_close_tab,
            self.act_next_tab, self.act_previous_tab, self.act_full_screen, self.act_shortcuts,
            *self.annotate_bar.all_actions()])

    # ---- Personalizar las barras -------------------------------------------

    def _load_toolbar_prefs(self) -> ToolbarPrefs:
        known = self.main_bar.keys() | self.annotate_bar.keys()
        settings = self._settings
        return ToolbarPrefs(
            hidden=hidden_items(settings.value("toolbar/hidden"), known),
            annotation_position=annotation_position(
                settings.value("toolbar/annotation_position")),
            text_beside_icons=settings.value("toolbar/text_beside_icons", False, type=bool),
            menu_bar=settings.value("menu_bar", False, type=bool))

    def _save_toolbar_prefs(self, prefs: ToolbarPrefs) -> None:
        settings = self._settings
        settings.setValue("toolbar/hidden", sorted(prefs.hidden))
        settings.setValue("toolbar/annotation_position", prefs.annotation_position.value)
        settings.setValue("toolbar/text_beside_icons", prefs.text_beside_icons)
        settings.setValue("menu_bar", prefs.menu_bar)

    def _apply_toolbar_prefs(self, prefs: ToolbarPrefs) -> None:
        self._toolbar_prefs = prefs
        for toolbar in (self.main_bar, self.annotate_bar):
            toolbar.apply_hidden(prefs.hidden)
        position = prefs.annotation_position
        if position == AnnotationBarPosition.HIDDEN:
            self.annotate_bar.hide()
        else:
            area = {AnnotationBarPosition.LEFT: Qt.LeftToolBarArea,
                    AnnotationBarPosition.RIGHT: Qt.RightToolBarArea}.get(
                        position, Qt.TopToolBarArea)
            if self.toolBarArea(self.annotate_bar) != area:
                self.removeToolBar(self.annotate_bar)
                if area == Qt.TopToolBarArea:
                    self.addToolBarBreak(Qt.TopToolBarArea)  # en su propia fila
                self.addToolBar(area, self.annotate_bar)
            self.annotate_bar.show()
        for toolbar in (self.main_bar, self.annotate_bar):
            toolbar.set_text_beside_icons(prefs.text_beside_icons)
        for action, checked in ((self.act_menu_bar, prefs.menu_bar),
                                (self.act_markup, position != AnnotationBarPosition.HIDDEN)):
            action.blockSignals(True)
            action.setChecked(checked)
            action.blockSignals(False)
        self.menuBar().setVisible(prefs.menu_bar)

    def _change_toolbar_prefs(self, **changes) -> None:
        prefs = ToolbarPrefs(**{**self._toolbar_prefs.__dict__, **changes})
        self._apply_toolbar_prefs(prefs)
        self._save_toolbar_prefs(prefs)

    def customize_toolbars(self) -> None:
        dialog = CustomizeDialog([self.main_bar, self.annotate_bar], self._toolbar_prefs, self)
        if dialog.exec():
            self._change_toolbar_prefs(**dialog.prefs().__dict__)

    def _toggle_toolbar_item(self, key: str, hidden: bool) -> None:
        current = set(self._toolbar_prefs.hidden)
        self._change_toolbar_prefs(hidden=current | {key} if hidden else current - {key})

    def _set_menu_bar_visible(self, visible: bool) -> None:
        self._change_toolbar_prefs(menu_bar=visible)

    # ---- Apariencia: tema y color de acento ---------------------------------------

    def appearance(self) -> tuple[ThemeMode, Accent]:
        return load_appearance(self._settings)

    def show_appearance_dialog(self) -> None:
        mode, chosen = self.appearance()
        AppearanceDialog(mode, chosen, self.apply_appearance, self).exec()

    def apply_appearance(self, mode: ThemeMode, chosen: Accent) -> None:
        """Aplica y guarda el tema y el color de acento, con la app abierta."""
        self._settings.setValue("appearance/theme", mode.value)
        self._settings.setValue("appearance/accent", chosen.key)
        self._refresh_appearance(mode, chosen)

    def _on_system_theme_changed(self, *_) -> None:
        """Windows ha cambiado de tema: si el de la app es «Automático», lo sigue."""
        mode, chosen = self.appearance()
        if mode == ThemeMode.AUTO:
            self._refresh_appearance(mode, chosen)

    def _refresh_appearance(self, mode: ThemeMode, chosen: Accent) -> None:
        colors = theme.apply_appearance(QApplication.instance(), mode, chosen)
        # Los iconos se dibujan con el color del tema: hay que volver a pedirlos.
        self._set_action_icons()
        self.menu_button.setIcon(icon("more"))
        self.new_tab_button.setIcon(icon("add"))
        self.sidebar_switch.set_icons([icon("thumbnails"), icon("outline"),
                                       icon("annotations")])
        self.annotate_bar.refresh_theme()
        self.search_bar.refresh_icons()
        self.tab_bar.refresh_icons()
        if self.isVisible():
            theme.match_title_bar(self, colors.toolbar, colors.dark)
        for view in (self._empty_view, *self._views):
            view.viewport().update()  # el fondo alrededor de las páginas

    def show_double_click_dialog(self) -> None:
        if sys.platform.startswith("linux"):
            LinuxIntegrationDialog(self).exec()
        else:
            DoubleClickDialog(self).exec()

    def show_report_dialog(self) -> None:
        log = log_folder() / LOG_FILE_NAME
        ReportDialog(self, log_path=log if log.exists() else None).exec()

    def shortcut_sections(self) -> list[Section]:
        """Los atajos de la app, agrupados como en los menús. Se leen de las propias
        acciones, así que no hay que mantener una lista aparte."""
        sections = []
        for menu_action in self.menuBar().actions():
            menu = menu_action.menu()
            rows = action_rows(menu.actions()) if menu is not None else []
            if rows:
                sections.append((clean_label(menu.title()), rows))
        bar = self.annotate_bar
        sections.insert(2, ("Anotar", [
            *((f"{label} el texto seleccionado", keys)
              for label, keys in action_rows(bar.markup_actions.values())),
            *action_rows(bar.tool_actions.values())]))
        sections.append(("Otras teclas y gestos", OTHER_SHORTCUTS))
        return sections

    def show_shortcuts_dialog(self) -> None:
        """Sin bloquear la ventana: se pueden probar los atajos con la lista abierta."""
        if self._shortcuts_dialog is not None and self._shortcuts_dialog.isVisible():
            self._shortcuts_dialog.raise_()
            self._shortcuts_dialog.activateWindow()
            return
        self._shortcuts_dialog = ShortcutsDialog(self.shortcut_sections(), self)
        self._shortcuts_dialog.setAttribute(Qt.WA_DeleteOnClose)
        self._shortcuts_dialog.destroyed.connect(self._forget_shortcuts_dialog)
        self._shortcuts_dialog.show()

    def _forget_shortcuts_dialog(self) -> None:
        self._shortcuts_dialog = None

    def show_update_dialog(self) -> None:
        UpdateDialog(self, before_install=self._confirm_discard_all,
                     quit_app=self._quit_for_update).exec()

    def _quit_for_update(self) -> None:
        """Cierra sin volver a preguntar por los cambios (ya se preguntó antes de
        descargar) para que el actualizador pueda sustituir los archivos."""
        self._closing_for_update = True
        self.close()

    def show_about(self) -> None:
        url = f"https://github.com/{GITHUB_REPO}"
        QMessageBox.about(
            self, f"Acerca de {APP_NAME}",
            f"<h3>{APP_NAME} {__version__}</h3>"
            "<p>Visor de PDF para resaltar, subrayar, tachar, escribir notas, añadir "
            "cuadros de texto y dibujar. Las anotaciones son estándar: se ven también en "
            "el navegador, Acrobat o Vista Previa.</p>"
            f"<p>Código fuente y novedades: <a href='{url}'>{url}</a></p>"
            "<p>Software libre con licencia GNU AGPL v3.0. Usa "
            "<a href='https://pymupdf.readthedocs.io'>PyMuPDF</a> (AGPL) y "
            "<a href='https://www.qt.io/qt-for-python'>Qt for Python</a> (LGPL).</p>")

    def _set_markup_visible(self, visible: bool) -> None:
        """Al volver a mostrarlas, las herramientas vuelven a donde estaban."""
        current = self._toolbar_prefs.annotation_position
        if visible:
            position = annotation_position(
                self._settings.value("toolbar/annotation_shown_position"))
            if position == AnnotationBarPosition.HIDDEN:
                position = AnnotationBarPosition.TOP
        else:
            if current != AnnotationBarPosition.HIDDEN:
                self._settings.setValue("toolbar/annotation_shown_position", current.value)
            position = AnnotationBarPosition.HIDDEN
        self._change_toolbar_prefs(annotation_position=position)

    # ---- Aspecto: barra de título y avisos ------------------------------------

    def showEvent(self, event) -> None:
        super().showEvent(event)
        colors = theme.current()
        if colors is not None:  # barra de título del color de la barra de herramientas
            theme.match_title_bar(self, colors.toolbar, colors.dark)

    # ---- Pantalla completa (F11) ----------------------------------------------

    def set_full_screen(self, on: bool) -> None:
        """Modo lectura: la ventana ocupa toda la pantalla y se ocultan las barras, las
        pestañas y el panel lateral. Al salir, todo vuelve a como estaba. Los atajos
        siguen funcionando (F9 muestra el panel; Ctrl+Mayús+A, las herramientas)."""
        self.act_full_screen.blockSignals(True)
        self.act_full_screen.setChecked(on)
        self.act_full_screen.blockSignals(False)
        if on == self.isFullScreen():
            return
        if on:
            self._side_panel_before_full_screen = self.side_dock.isVisibleTo(self)
            self._maximized_before_full_screen = self.isMaximized()
            for widget in (self.main_bar, self.annotate_bar, self.menuBar(),
                           self.tab_row, self.side_dock):
                widget.hide()
            self.showFullScreen()
            self.notify("Pulsa F11 o Esc para salir de la pantalla completa")
        else:
            if self._maximized_before_full_screen:
                self.showMaximized()
            else:
                self.showNormal()
            self.main_bar.show()
            self._apply_toolbar_prefs(self._toolbar_prefs)  # marcación y menús
            self.tab_row.setVisible(bool(self._views))
            self.side_dock.setVisible(self._side_panel_before_full_screen)
        self.view.setFocus()

    def keyPressEvent(self, event) -> None:
        # La vista deja pasar Esc cuando no lo usa (quitar selección, herramienta…).
        if event.key() == Qt.Key_Escape and self.isFullScreen():
            self.set_full_screen(False)
            return
        super().keyPressEvent(event)

    def notify(self, text: str) -> None:
        """Aviso breve sobre el documento (sustituye a la barra de estado)."""
        self.toast.show_message(text)

    def _update_title(self) -> None:
        doc = self._doc
        if doc is None:
            self.title_block.set_text(APP_NAME, "Ningún documento abierto")
            return
        page = self.view.current_page
        subtitle = f"Página {page + 1} de {doc.page_count}" if page >= 0 else ""
        if doc.modified:
            subtitle += " · Editado"
        self.title_block.set_text(doc.path.name, subtitle)

    # ---- Abrir archivos ----------------------------------------------------

    def open_dialog(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir PDF", self._last_dir,
            "Documentos PDF (*.pdf);;Todos los archivos (*)")
        if path:
            self.open_file(path)

    def open_file(self, path) -> bool:
        """Abre el PDF en una pestaña nueva, junto a la actual. Si ya estaba abierto,
        va a su pestaña. Devuelve True si el documento queda a la vista."""
        index = find_open([doc.path for doc in self.documents], path)
        if index is not None:
            self.tab_bar.setCurrentIndex(index)
            return True
        doc = self._open_recovering(path)
        if doc is None:
            return False
        self._set_last_dir(doc.path.parent)
        self._remember_recent(doc.path)

        view = PageView(self)
        self._setup_view(view)
        self.view_stack.addWidget(view)
        index = self.tab_bar.currentIndex() + 1  # a la derecha de la actual
        self._views.insert(index, view)
        self.tab_bar.insertTab(index, tab_title(doc.path, False))
        self.tab_bar.setTabToolTip(index, str(doc.path))
        self.tab_row.setVisible(not self.isFullScreen())
        self.tab_bar.setCurrentIndex(index)  # ya visible: así el ajuste conoce su tamaño
        self._show_document(view, doc)
        self._active_view = None
        self._on_tab_changed(index)  # el panel y el buscador, con el documento ya puesto
        page = last_page(self._string_list("last_pages"), doc.path)
        if 0 < page < doc.page_count:  # se sigue por donde se dejó
            view.go_to_page(page)
            self.notify(f"Sigues por la página {page + 1}")
        if doc in self._backed_up:
            self.notify("Anotaciones recuperadas. Pulsa Guardar para conservarlas en el PDF")
        self._remember_open_tabs()
        return True

    # ---- Copias de seguridad ---------------------------------------------------

    def _backup_folder(self) -> Path:
        return log_folder() / BACKUP_DIR_NAME

    def _open_recovering(self, path) -> PdfDocument | None:
        """Abre el PDF. Si quedó una copia de seguridad (la app se cerró sin guardar),
        pregunta si recuperarla. Devuelve None si no se pudo abrir.

        Si recuperarla falla, el PDF no se abre y la copia se conserva: puede ser algo
        pasajero (disco lleno, el antivirus revisando el archivo) y, con el PDF abierto,
        la siguiente copia de seguridad la sustituiría. Al volver a abrirlo se puede
        reintentar o elegir «Descartar»."""
        folder = self._backup_folder()
        backup = find_backup(folder, path)
        if backup is not None and self._ask_recover(backup):
            copy = doc = None
            try:
                copy = working_copy(backup)
                doc = PdfDocument(path, source=copy)
            except (OSError, DocumentError) as exc:
                error = str(exc)
            if doc is not None:
                self._backed_up[doc] = (doc.path, doc.revision)  # vale hasta guardar
                return doc
            # Fuera del «except»: mientras dura, el error retiene el archivo abierto y
            # Windows no deja borrarlo.
            if copy is not None:
                try:
                    copy.unlink(missing_ok=True)
                except OSError:
                    pass  # se borrará con las copias viejas
            QMessageBox.warning(
                self, "No se pudieron recuperar las anotaciones",
                f"No se pudo abrir la copia de seguridad de «{Path(path).name}». "
                "La copia se conserva: vuelve a abrir el PDF para intentarlo de nuevo, "
                f"o elige «Descartar» para abrirlo tal como estaba guardado.\n\n{error}")
            return None
        if backup is not None:
            delete_backup(folder, path)
        try:
            return PdfDocument(path)
        except DocumentError as exc:
            QMessageBox.warning(self, "No se pudo abrir el archivo", str(exc))
            return None

    def _ask_recover(self, backup: Backup) -> bool:
        """¿Recuperar las anotaciones de la copia? (Se cambia en los tests.)"""
        when = backup.saved_at
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Question)
        box.setWindowTitle(APP_NAME)
        box.setText(f"«{backup.original.name}» tiene anotaciones sin guardar de la "
                    "última vez.")
        info = (f"La app se cerró sin guardarlas (copia del {when.day}/{when.month}/"
                f"{when.year} a las {when:%H:%M}). ¿Quieres recuperarlas? El PDF no "
                "cambia hasta que pulses Guardar.")
        if backup.original_changed:
            info += ("\n\nOjo: el PDF ha cambiado desde entonces (quizá con otro "
                     "programa). Si las recuperas, se usa la versión de la copia y se "
                     "pierden esos cambios al guardar.")
        box.setInformativeText(info)
        recover = box.addButton("Recuperar", QMessageBox.AcceptRole)
        box.addButton("Descartar", QMessageBox.DestructiveRole)
        box.setDefaultButton(recover)
        box.setEscapeButton(recover)  # ante la duda, no se pierde nada
        box.exec()
        return box.clickedButton() is recover

    def _schedule_backup(self, doc: PdfDocument | None) -> None:
        """Tras cada cambio: si quedan cambios sin guardar, la copia se hará en unos
        segundos; si no (se ha guardado o deshecho todo), se borra la que hubiera."""
        if doc is None:
            return
        path, revision = self._backed_up.get(doc, (None, None))
        if path is not None and (not doc.modified or path != doc.path):
            delete_backup(self._backup_folder(), path)  # p. ej. tras «Guardar como»
            del self._backed_up[doc]
        elif revision == doc.revision:
            return  # la copia ya está al día (p. ej. solo se ha cambiado de pestaña)
        if doc.modified:
            self._backup_pending.add(doc)
            self._backup_timer.start()  # vuelve a contar: se copia cuando hay calma
        else:
            self._backup_pending.discard(doc)

    def _write_backups(self) -> None:
        for doc in list(self._backup_pending):
            if doc not in self.documents or not doc.modified:
                self._backup_pending.discard(doc)
            elif doc.busy:  # a mitad de un gesto (goma): se prueba luego
                self._backup_timer.start()
            else:
                self._backup_pending.discard(doc)
                try:
                    write_backup(self._backup_folder(), doc.path, doc.save_copy,
                                 datetime.now())
                except (OSError, DocumentError):
                    continue  # sin copia esta vez (¿disco lleno?): no se molesta
                self._backed_up[doc] = (doc.path, doc.revision)

    def _forget_backup(self, doc: PdfDocument) -> None:
        """Al cerrar un documento (guardado o descartando sus cambios a propósito)."""
        self._backup_pending.discard(doc)
        self._backed_up.pop(doc, None)
        delete_backup(self._backup_folder(), doc.path)

    def open_from_other_instance(self, paths: list[str]) -> None:
        """PDF que se han abierto con doble clic estando ya abierta la app: van a
        pestañas de esta ventana, que pasa al frente."""
        for path in paths:
            self.open_file(path)
        self.bring_to_front()

    def bring_to_front(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    def _show_document(self, view: PageView, doc: PdfDocument) -> None:
        """Pone el documento en su vista. Las diapositivas (páginas apaisadas) se abren
        con «Ajustar a la página»; el resto, con el último ajuste que eligió el usuario."""
        self._auto_fitting = True
        try:
            view.set_document(doc)  # antes que el zoom: sin documento, la vista lo ignora
            mode, zoom = self._preferred_fit
            if is_landscape(doc.page_sizes):
                mode = FitMode.PAGE
            if mode == FitMode.NONE:
                view.set_zoom(zoom)
            else:
                view.set_fit_mode(mode)
        finally:
            self._auto_fitting = False

    # ---- Pestañas ------------------------------------------------------------

    def _on_tab_changed(self, index: int) -> None:
        """Al cambiar de pestaña, el panel lateral, el buscador y las barras pasan a
        trabajar con el documento de la nueva."""
        view = self.view
        if view is self._active_view:
            return  # p. ej. al cerrar otra pestaña solo cambia la posición
        previous, self._active_view = self._active_view, view
        if previous is not None and previous is not view and previous in self._views:
            previous.set_search_results(None)
            previous.release_hidden_images()
        self.view_stack.setCurrentWidget(view)
        self.tab_row.setVisible(bool(self._views) and not self.isFullScreen())
        doc = view.document
        self.side_panel.set_document(doc)
        self.side_panel.set_current_page(view.current_page)
        self.side_panel.select_annotation(view.selected_annotation)
        self.search_bar.set_document(doc)
        self.annotate_bar.set_tool(view.tool)
        self._show_fit_mode(view.fit_mode)
        self._update_ui()
        view.setFocus()
        self._remember_open_tabs()  # cuál es la activa

    def _on_tab_moved(self, source: int, target: int) -> None:
        self._views.insert(target, self._views.pop(source))
        self._remember_open_tabs()

    def _cycle_tab(self, step: int) -> None:
        count = self.tab_bar.count()
        if count > 1:
            self.tab_bar.setCurrentIndex((self.tab_bar.currentIndex() + step) % count)

    def close_tab(self, index: int) -> bool:
        """Cierra el documento de esa pestaña; si tiene cambios, pregunta antes.
        Devuelve False si el usuario cancela."""
        if not 0 <= index < len(self._views):
            return True
        view = self._views[index]
        if view.document.modified:
            self.tab_bar.setCurrentIndex(index)  # que se vea de qué documento se habla
            if not self._confirm_discard_changes():
                return False
        self._remove_tab(index)
        self._remember_open_tabs()
        return True

    def _remove_tab(self, index: int) -> None:
        self._remember_page(self._views[index])
        view = self._views.pop(index)
        self.tab_bar.removeTab(index)  # elige la pestaña que queda a la vista
        if not self._views:
            self._on_tab_changed(-1)
        doc = view.document
        view.set_document(None)
        self.view_stack.removeWidget(view)
        view.deleteLater()
        self._forget_backup(doc)
        doc.close()

    def _close_other_tabs(self, keep: int) -> None:
        kept = self._views[keep]
        for view in [v for v in self._views if v is not kept]:
            if not self.close_tab(self._views.index(view)):
                break  # ha cancelado: no seguimos cerrando

    def _update_tab_title(self, view: PageView) -> None:
        if view in self._views and view.document is not None:
            index = self._views.index(view)
            self.tab_bar.setTabText(index, tab_title(view.document.path,
                                                     view.document.modified))
            self.tab_bar.setTabToolTip(index, str(view.document.path))

    # ---- Recordar entre sesiones --------------------------------------------

    def _restore_session(self) -> None:
        """Tamaño y posición de la ventana, ancho del panel lateral y última carpeta."""
        geometry = self._settings.value("window/geometry")
        if geometry:
            self.restoreGeometry(geometry)  # si la pantalla ya no está, Qt la recoloca
            if self.isFullScreen():  # se cerró en pantalla completa: se abre normal
                self.setWindowState(self.windowState() & ~Qt.WindowFullScreen)
        width = self._settings.value("window/side_panel_width", SIDE_PANEL_WIDTH, type=int)
        self.resizeDocks([self.side_dock], [max(width, self.side_panel.minimumWidth())],
                         Qt.Horizontal)
        folder = self._settings.value("last_dir", "", type=str)
        if folder and Path(folder).is_dir():
            self._last_dir = folder

    def _save_session(self) -> None:
        self._settings.setValue("window/geometry", self.saveGeometry())
        if self.side_dock.isVisible():
            self._settings.setValue("window/side_panel_width", self.side_dock.width())

    def _save_open_tabs(self) -> None:
        """Apunta qué PDF quedan abiertos al cerrar, para ofrecerlos la próxima vez.
        Si no hay ninguno pero no se contestó a la oferta, se conserva la de antes."""
        if not self._views and self.restore_bar.isVisibleTo(self):
            return
        self._settings.setValue("session/open_tabs",
                                [str(doc.path) for doc in self.documents])
        self._settings.setValue("session/active_tab", max(self.tab_bar.currentIndex(), 0))

    def _remember_open_tabs(self) -> None:
        """Apunta las pestañas en cuanto cambian, no solo al cerrar: si la app se cierra
        de golpe, la próxima vez también se ofrecen (y al abrirlas, recuperar lo que no
        se guardó). Mientras se ofrecen las de la vez anterior, no se tocan."""
        if not self._closing and not self.restore_bar.isVisibleTo(self):
            self._save_open_tabs()

    def _saved_tabs(self) -> tuple[list[str], int]:
        return tabs_to_restore(self._string_list("session/open_tabs"),
                               self._settings.value("session/active_tab", 0, type=int))

    def _offer_saved_tabs(self) -> None:
        """Si al cerrar la app quedaban PDF abiertos, ofrece volver a abrirlos."""
        paths, _ = self._saved_tabs()
        if paths:
            self.restore_bar.offer(len(paths))

    def _forget_saved_tabs(self) -> None:
        self._settings.remove("session")

    def restore_tabs(self) -> None:
        """Vuelve a abrir las pestañas de la última vez, en el mismo orden, y deja a la
        vista la que estaba activa. Las que ya están abiertas no se repiten."""
        self.restore_bar.hide()
        paths, active = self._saved_tabs()
        opened = [path for path in paths if self.open_file(path)]
        if not opened:
            return
        index = find_open([doc.path for doc in self.documents],
                          paths[active] if paths[active] in opened else opened[-1])
        if index is not None:
            self.tab_bar.setCurrentIndex(index)
        if len(opened) > 1:
            self.notify(f"Se han vuelto a abrir {len(opened)} PDF")

    def _set_last_dir(self, folder) -> None:
        self._last_dir = str(folder)
        self._settings.setValue("last_dir", self._last_dir)

    def _remember_page(self, view: PageView) -> None:
        """Apunta la página en la que se queda el documento, para volver a ella."""
        if view.document is not None:
            self._settings.setValue("last_pages", remember_page(
                self._string_list("last_pages"), view.document.path, view.current_page))

    # ---- Archivos recientes ------------------------------------------------

    def _string_list(self, key: str) -> list[str]:
        value = self._settings.value(key, [])
        if isinstance(value, str):  # el registro devuelve un texto si solo hay uno
            value = [value]
        return [str(p) for p in value or []]

    def _recent_files(self) -> list[str]:
        return self._string_list("recent_files")

    def _set_recent_files(self, paths: list[str]) -> None:
        self._settings.setValue("recent_files", paths)
        self._rebuild_recent_menu()

    def _remember_recent(self, path) -> None:
        self._set_recent_files(add_recent(self._recent_files(), path))

    def _rebuild_recent_menu(self) -> None:
        menu = self.recent_menu
        menu.clear()
        paths = self._recent_files()
        for i, (path, label) in enumerate(zip(paths, recent_labels(paths)), start=1):
            # «&1»…«&9» permiten elegir con el teclado; «&» del nombre se escribe «&&».
            prefix = f"&{i}" if i < 10 else "1&0"
            action = menu.addAction(f"{prefix}  {label.replace('&', '&&')}")
            action.setToolTip(path)
            action.triggered.connect(lambda _=False, p=path: self._open_recent(p))
        if paths:
            menu.addSeparator()
            menu.addAction("&Limpiar la lista", lambda: self._set_recent_files([]))
        else:
            menu.addAction("(ninguno)").setEnabled(False)
        menu.setToolTipsVisible(True)

    def _open_recent(self, path: str) -> None:
        if not Path(path).is_file():
            QMessageBox.information(
                self, "Archivo no encontrado",
                f"«{Path(path).name}» ya no está en\n{Path(path).parent}\n\n"
                "Puede que se haya movido, renombrado o borrado. Se quita de la lista.")
            self._set_recent_files(remove_recent(self._recent_files(), path))
            return
        self.open_file(path)

    @staticmethod
    def _pdfs_from_mime(mime) -> list[str]:
        if not mime.hasUrls():
            return []
        return [url.toLocalFile() for url in mime.urls()
                if url.isLocalFile() and url.toLocalFile().lower().endswith(".pdf")]

    def dragEnterEvent(self, event) -> None:
        if self._pdfs_from_mime(event.mimeData()):
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        if self._pdfs_from_mime(event.mimeData()):
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        paths = self._pdfs_from_mime(event.mimeData())
        if paths:
            event.acceptProposedAction()
            for path in paths:  # cada uno en su pestaña
                self.open_file(path)

    def _confirm_discard_all(self) -> bool:
        """Pregunta por cada documento con cambios sin guardar (mostrándolo antes).
        Devuelve True si se puede cerrar todo."""
        for view in list(self._views):
            if view.document.modified:
                self.tab_bar.setCurrentIndex(self._views.index(view))
                if not self._confirm_discard_changes():
                    return False
        return True

    def closeEvent(self, event) -> None:
        if not self._closing_for_update and not self._confirm_discard_all():
            event.ignore()
            return
        self._closing = True
        self._save_session()
        self._save_open_tabs()
        while self._views:
            self._remove_tab(len(self._views) - 1)
        if self._follows_system_theme:  # una ventana cerrada ya no cambia el tema
            QGuiApplication.styleHints().colorSchemeChanged.disconnect(
                self._on_system_theme_changed)
            self._follows_system_theme = False
        super().closeEvent(event)

    # ---- Página actual y zoom ---------------------------------------------

    def _update_ui(self) -> None:
        has_doc = self._doc is not None
        for item in (self.act_zoom_in, self.act_zoom_out, self.act_actual_size,
                     self.act_fit_width, self.act_fit_page, self.page_edit, self.zoom_box,
                     self.act_find,
                     self.act_find_next, self.act_find_previous, self.act_save_as,
                     self.act_close_tab, self.annotate_bar):
            item.setEnabled(has_doc)
        for action in (self.act_next_tab, self.act_previous_tab):
            action.setEnabled(len(self._views) > 1)
        self.act_copy.setEnabled(self.view.selection is not None)
        self.annotate_bar.set_has_selection(self.view.selection is not None)
        if not has_doc:
            self.search_bar.close_bar()
        count = self.view.page_count
        self.page_edit.setValidator(QIntValidator(1, max(1, count), self))
        self.page_total.setText(f" / {count}")
        self._update_modified()
        self._show_current_page()
        self._on_zoom_changed(self.view.zoom)

    def _show_current_page(self) -> None:
        page = self.view.current_page
        self.page_edit.setText(str(page + 1) if page >= 0 else "")
        self.act_previous_page.setEnabled(page > 0)
        self.act_next_page.setEnabled(0 <= page < self.view.page_count - 1)

    def _on_page_changed(self, page: int) -> None:
        self._update_title()
        if not self.page_edit.hasFocus():
            self._show_current_page()
        else:  # mientras se escribe el número, solo los botones ‹ ›
            self.act_previous_page.setEnabled(page > 0)
            self.act_next_page.setEnabled(0 <= page < self.view.page_count - 1)

    def _on_page_entered(self) -> None:
        text = self.page_edit.text()
        if text.isdigit():
            self.view.go_to_page(int(text) - 1)
        self.view.setFocus()
        self._show_current_page()

    def _on_zoom_changed(self, zoom: float) -> None:
        self.zoom_box.setEditText(f"{round(zoom * 100)} %")

    def _on_zoom_chosen(self, index: int) -> None:
        data = self.zoom_box.itemData(index)
        if isinstance(data, FitMode):
            self._apply_fit(data)
        else:
            self.view.set_zoom(data / 100)
        self._on_zoom_changed(self.view.zoom)  # el texto, siempre como porcentaje
        self.view.setFocus()

    def _set_fit_mode(self, mode: FitMode, enabled: bool) -> None:
        """Botones «Ajustar…». Pulsar el que ya está activo no lo desactiva: lo vuelve a
        aplicar (p. ej. recoloca la página si se había desplazado). El ajuste solo se
        quita al cambiar el zoom a mano."""
        if enabled:
            if self.view.fit_mode != mode:
                self._apply_fit(mode)
        elif self.view.fit_mode == mode:
            self._show_fit_mode(mode)  # sigue marcado
            self._apply_fit(mode)

    def _apply_fit(self, mode: FitMode) -> None:
        """Aplica un ajuste y, si no cambia nada de lo que se ve, avisa del porqué (pasa
        con diapositivas: en una ventana no muy ancha, ajustar al ancho y a la página
        dan el mismo zoom)."""
        view = self.view
        before = (round(view.zoom, 4), view.verticalScrollBar().value())
        view.set_fit_mode(mode)
        if self._doc is not None and before == (round(view.zoom, 4),
                                                view.verticalScrollBar().value()):
            self.notify("La página ya se ve entera y ocupa todo el ancho"
                        if self._fits_both() else
                        "La página ya ocupa todo el ancho" if mode == FitMode.WIDTH
                        else "La página ya se ve entera")

    def _fits_both(self) -> bool:
        """¿Coinciden los dos ajustes? (la página cabe entera ocupando todo el ancho)."""
        view = self.view
        return abs(view.zoom_for_fit(FitMode.WIDTH) - view.zoom_for_fit(FitMode.PAGE)) < 1e-3

    def _on_fit_mode_changed(self, mode: FitMode) -> None:
        if not self._auto_fitting:  # lo ha elegido el usuario: así se abrirán los demás
            self._preferred_fit = (mode, self.view.zoom)
        self._show_fit_mode(mode)

    def _remember_zoom(self, zoom: float) -> None:
        """Un zoom fijo elegido por el usuario es también el de los documentos nuevos."""
        if not self._auto_fitting and self.view.fit_mode == FitMode.NONE:
            self._preferred_fit = (FitMode.NONE, zoom)

    def _show_fit_mode(self, mode: FitMode) -> None:
        self.act_fit_width.setChecked(mode == FitMode.WIDTH)
        self.act_fit_page.setChecked(mode == FitMode.PAGE)

    def _on_zoom_typed(self) -> None:
        digits = "".join(c for c in self.zoom_box.currentText() if c.isdigit())
        if digits:
            percent = min(max(int(digits), round(MIN_ZOOM * 100)), round(MAX_ZOOM * 100))
            self.view.set_zoom(percent / 100)
        self._on_zoom_changed(self.view.zoom)
        self.view.setFocus()

    # ---- Panel lateral y búsqueda ------------------------------------------

    def _on_page_requested(self, page: int, y: float) -> None:
        self.view.go_to_point(page, y)

    def _find_next(self) -> None:
        if self.search_bar.isHidden():
            self.search_bar.open_bar()
        else:
            self.search_bar.find_next()

    def _find_previous(self) -> None:
        if self.search_bar.isHidden():
            self.search_bar.open_bar()
        else:
            self.search_bar.find_previous()

    # ---- Anotaciones -------------------------------------------------------

    def _add_markup(self, kind: MarkupKind) -> None:
        selection = self.view.selection
        if self._doc is None or selection is None:
            return
        if self._apply(lambda: self._doc.add_text_markup(selection, kind,
                                                         self.annotate_bar.color)):
            self.view.clear_selection()
            *others, last = selection.pages
            for page in others:  # si abarca varias páginas, todas cambian
                self.view.refresh_page(page)
                self.side_panel.refresh_page(page)
            self._page_changed(last)

    def _apply(self, operation):
        """Ejecuta un cambio en el documento; si PyMuPDF falla, avisa y devuelve None."""
        try:
            result = operation()
        except Exception as exc:  # error inesperado: avisamos y la app sigue
            QMessageBox.warning(self, "No se pudo modificar el documento", str(exc))
            return None
        return True if result is None else result

    def _page_changed(self, page: int, select_xref: int | None = None) -> None:
        """Tras modificar una página: redibujarla y poner al día la lista y el título."""
        self.view.refresh_page(page)
        self.side_panel.refresh_page(page)
        if select_xref is not None:
            self.view.reselect_annotation(page, select_xref)
        else:
            self.view.select_annotation(None)
        self.side_panel.set_annotations(self._doc.all_annotations(),
                                        self.view.selected_annotation)
        self._update_modified()

    def _on_tool_selected(self, tool) -> None:
        self.view.set_tool(tool)
        self.view.setFocus()  # para que Esc cancele la herramienta

    def _create_note(self, page: int, x: float, y: float) -> None:
        text = TextDialog.ask(self, "Nueva nota")
        if not text:  # cancelada o vacía: no se crea nada
            return
        xref = self._apply(lambda: self._doc.add_note(page, (x, y), text,
                                                      self.annotate_bar.color))
        if xref:
            self._page_changed(page, xref)

    def _create_text_box(self, page: int, rect) -> None:
        # El tamaño de letra de los cuadros nuevos es el último que se eligió.
        last_size = self._settings.value("text_box_font_size", TEXT_BOX_FONT_SIZE, type=float)
        answer = TextDialog.ask_text_box(self, "Nuevo cuadro de texto", "", last_size)
        if answer is None or not answer[0]:
            return
        text, size = answer
        self._settings.setValue("text_box_font_size", size)
        xref = self._apply(lambda: self._doc.add_text_box(page, rect, text,
                                                          self.annotate_bar.color, size))
        if xref:
            self._page_changed(page, xref)

    def _create_ink(self, page: int, points) -> None:
        if self._apply(lambda: self._doc.add_ink(page, [points], self.annotate_bar.color,
                                                 self.annotate_bar.pen_width)):
            self._page_changed(page)

    def _begin_erase(self) -> None:
        if self._doc is not None:
            self._doc.begin_operation("borrar con la goma")

    def _end_erase(self) -> None:
        if self._doc is not None:
            self._doc.end_operation()
            self._update_modified()

    def _erase_ink(self, page: int, start, end, radius: float) -> None:
        if self._apply(lambda: self._doc.erase_ink(page, start, end, radius)):
            self._page_changed(page)  # solo si se ha borrado algo

    def _find_annotation(self, page: int, xref: int):
        return next((a for a in self._doc.annotations(page) if a.xref == xref), None)

    def _edit_annotation(self, page: int, xref: int) -> None:
        info = self._find_annotation(page, xref)
        if info is None or not info.movable:
            return
        size = None
        if info.resizable:  # cuadro de texto: también el tamaño de letra
            answer = TextDialog.ask_text_box(self, "Editar cuadro de texto", info.text,
                                             info.font_size or TEXT_BOX_FONT_SIZE)
            if answer is None:
                return
            text, size = answer
            if size == info.font_size:
                size = None
        else:
            text = TextDialog.ask(self, "Editar nota", info.text)
        if text is None or (text == info.text and size is None):
            return
        if not text:  # se ha vaciado: lo tratamos como borrar
            self._delete_annotation(page, xref)
            return
        if text == info.text:  # solo cambia la letra: el texto se queda tal cual
            text = None
        if self._apply(lambda: self._doc.set_annotation_text(page, xref, text, size)):
            self._page_changed(page, xref)

    def _edit_comment(self, page: int, xref: int) -> None:
        """Comentario de un resaltado, subrayado o tachado (se ve al pasar el ratón y en
        la lista; en otros lectores, como nota de la marca)."""
        info = self._find_annotation(page, xref)
        if info is None:
            return
        title = "Editar comentario" if info.comment else "Añadir comentario"
        text = TextDialog.ask(self, title, info.comment,
                              hint="Déjalo vacío para quitar el comentario · Ctrl+Intro "
                                   "para aceptar")
        if text is None or text == info.comment:
            return
        if self._apply(lambda: self._doc.set_annotation_text(page, xref, text)):
            self._page_changed(page, xref)
            if not text:
                self.notify("Comentario quitado · Ctrl+Z para deshacer")

    def _change_color(self, page: int, xref: int, color) -> None:
        if self._apply(lambda: self._doc.set_annotation_color(page, xref, color)):
            self._page_changed(page, xref)

    def _change_font_size(self, page: int, xref: int, size: float) -> None:
        info = self._find_annotation(page, xref)
        if info is None or info.font_size == size:
            return
        if self._apply(lambda: self._doc.set_annotation_text(page, xref, None, size)):
            self._page_changed(page, xref)

    def _resize_text_box(self, page: int, xref: int, rect) -> None:
        if self._apply(lambda: self._doc.resize_text_box(page, xref, rect)):
            self._page_changed(page, xref)

    def _move_annotation(self, page: int, xref: int, dx: float, dy: float) -> None:
        if self._apply(lambda: self._doc.move_annotation(page, xref, dx, dy)):
            self._page_changed(page, xref)

    def _delete_annotation(self, page: int, xref: int) -> None:
        if self._apply(lambda: self._doc.delete_annotation(page, xref)):
            self._page_changed(page)
            self.notify("Anotación borrada · Ctrl+Z para deshacer")

    def _show_annotation(self, info) -> None:
        self.view.show_annotation(info)
        self.view.setFocus()  # así Supr borra la anotación marcada

    # ---- Deshacer y rehacer -------------------------------------------------

    def undo(self) -> None:
        if self._doc is not None and not self.view.is_busy:
            self._after_history_move(self._doc.undo(), "Deshecho")

    def redo(self) -> None:
        if self._doc is not None and not self.view.is_busy:
            self._after_history_move(self._doc.redo(), "Rehecho")

    def _after_history_move(self, step, verb: str) -> None:
        if step is None:
            return
        for page in step.pages:
            self.view.refresh_page(page)
            self.side_panel.refresh_page(page)
        self.view.select_annotation(None)
        self.side_panel.set_annotations(self._doc.all_annotations())
        self._update_modified()
        self.notify(f"{verb}: {step.label}")

    def _update_history_actions(self) -> None:
        doc = self._doc
        for action, name, label in (
                (self.act_undo, "Deshacer", doc.undo_label if doc else None),
                (self.act_redo, "Rehacer", doc.redo_label if doc else None)):
            action.setEnabled(label is not None)
            action.setText(f"&{name}: {label}" if label else f"&{name}")
            shortcut = action.shortcut().toString(QKeySequence.NativeText)
            action.setToolTip(f"{name} {label} ({shortcut})" if label
                              else f"Nada que {name.lower()} ({shortcut})")
        # En la barra, el botón solo dice «Deshacer»/«Rehacer»; el detalle va en el tooltip.
        for action, name in ((self.act_undo, "Deshacer"), (self.act_redo, "Rehacer")):
            action.setIconText(name)

    # ---- Modo noche --------------------------------------------------------

    def _set_night_mode(self, night: bool) -> None:
        for view in (self._empty_view, *self._views):
            view.set_night_mode(night)
        self.side_panel.set_night_mode(night)
        self._settings.setValue("night_mode", night)  # se recuerda para la próxima vez

    # ---- Guardar -----------------------------------------------------------

    def _update_modified(self) -> None:
        modified = self._doc is not None and self._doc.modified
        self.act_save.setEnabled(modified)
        self._update_history_actions()
        # «[*]» es donde Qt pone el asterisco de «cambios sin guardar».
        title = f"{self._doc.path.name}[*] — {APP_NAME}" if self._doc else APP_NAME
        self.setWindowTitle(title)
        self.setWindowModified(modified)
        self._update_title()
        self._update_tab_title(self.view)
        self._schedule_backup(self._doc)

    def save(self) -> bool:
        """Guarda en el archivo actual. Devuelve False si no se pudo."""
        if self._doc is None:
            return True
        return self._save_to(None)

    def save_as(self) -> bool:
        if self._doc is None:
            return True
        path, _ = QFileDialog.getSaveFileName(
            self, "Guardar como", str(self._doc.path), "Documentos PDF (*.pdf)")
        if not path:
            return False
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        other = find_open([doc.path for doc in self.documents], path)
        if other is not None and self._views[other] is not self.view:
            QMessageBox.warning(
                self, "No se pudo guardar",
                f"«{Path(path).name}» está abierto en otra pestaña. Ciérralo antes de "
                "guardar encima o elige otro nombre.")
            return False
        return self._save_to(path)

    def _save_to(self, path) -> bool:
        try:
            self._doc.save(path)
        except DocumentError as exc:
            QMessageBox.warning(self, "No se pudo guardar", str(exc))
            return False
        self._set_last_dir(self._doc.path.parent)
        self._remember_recent(self._doc.path)  # con «Guardar como», el archivo nuevo
        # Al guardar, los objetos del PDF pueden renumerarse: leemos de nuevo la lista.
        self.view.select_annotation(None)
        self.side_panel.set_annotations(self._doc.all_annotations())
        self._update_modified()
        self.notify(f"Guardado en «{self._doc.path.name}»")
        return True

    def _confirm_discard_changes(self) -> bool:
        """Si hay cambios sin guardar, pregunta. Devuelve True si se puede continuar."""
        if self._doc is None or not self._doc.modified:
            return True
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(APP_NAME)
        box.setText(f"«{self._doc.path.name}» tiene anotaciones sin guardar.")
        box.setInformativeText("¿Quieres guardar los cambios?")
        save_button = box.addButton("Guardar", QMessageBox.AcceptRole)
        discard_button = box.addButton("No guardar", QMessageBox.DestructiveRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.setDefaultButton(save_button)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save_button:
            return self.save()
        return clicked is discard_button
