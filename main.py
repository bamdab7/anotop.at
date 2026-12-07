"""Punto de entrada de Anotop.at.

    Anotop.at.exe [archivo.pdf …] [--screenshot captura.png]

Windows llama así al .exe al hacer doble clic en un PDF: ``"Anotop.at.exe" "C:\\…\\x.pdf"``.
``--screenshot`` sirve para comprobar el .exe sin mirar la pantalla: abre el PDF,
espera a que se dibuje, guarda una captura de la ventana y se cierra. Con varios PDF,
cada uno se abre en su pestaña.

Si la app ya está abierta, los PDF se abren como pestañas en esa ventana y esta
copia se cierra (salvo con ``--screenshot``, que siempre abre su propia ventana).
"""

import os
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from anotador import APP_NAME
from anotador.core.linux_integration import DESKTOP_NAME
from anotador.core.single_instance import channel_name
from anotador.ui.app_icon import app_icon
from anotador.ui.crash import CrashHandler
from anotador.ui.main_window import (SETTINGS_DIR_ENV, MainWindow, load_appearance,
                                     open_settings)
from anotador.ui.single_instance import SingleInstance
from anotador.ui.keyboard import install_altgr_guard
from anotador.ui.theme import apply_appearance

APP_USER_MODEL_ID = "AnotadorPDF.App"  # interno: no cambia con el nombre de la app
# Marca de «la app está abierta» para el instalador (AppMutex en installer/anotop.at.iss).
APP_MUTEX = "AnotadorPDF.App"
SCREENSHOT_DELAY_MS = 2500
_mutex = None  # se guarda para que la marca dure lo que dure la app


def mark_as_running() -> None:
    """Deja una marca (un «mutex» de Windows) mientras la app está abierta.

    El instalador y el desinstalador la ven y piden cerrar la app antes de seguir:
    si no, al desinstalar con la app abierta el programa se quedaba en la carpeta.
    Windows la quita solo al cerrarse la app, también si se cierra de golpe.
    """
    global _mutex
    if sys.platform == "win32":
        try:
            import ctypes
            _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, APP_MUTEX)
        except Exception:
            pass


def parse_args(args: list[str]) -> tuple[list[str], str | None]:
    """(PDFs que abrir, ruta de la captura). Los argumentos desconocidos se ignoran."""
    pdfs, screenshot = [], None
    rest = iter(args)
    for arg in rest:
        if arg == "--screenshot":
            screenshot = next(rest, None)
        elif not arg.startswith("--"):
            pdfs.append(arg)
    return pdfs, screenshot


def set_taskbar_identity() -> None:
    """Para que Windows agrupe las ventanas y muestre nuestro icono en la barra de
    tareas (si no, al ejecutar desde el código fuente sale el de Python)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
        except Exception:
            pass


def installer_command(args: list[str]) -> bool:
    """``--registrar`` / ``--quitar-registro``: los usa el instalador de Windows para
    el doble clic en los PDF. No abren ninguna ventana. ``True`` si era una de ellas."""
    # Solo en el .exe: desde el código fuente, sys.executable es python.exe y se
    # registraría Python para abrir los PDF.
    if sys.platform != "win32" or not getattr(sys, "frozen", False) or not args:
        return False
    from anotador.core.windows_integration import (WindowsRegistry, notify_shell,
                                                   run_installer_command)
    if not run_installer_command(args[0], WindowsRegistry(), sys.executable):
        return False
    notify_shell()
    return True


def sync_installed_version() -> None:
    """Tras actualizarse sola, que «Aplicaciones instaladas» muestre la versión nueva."""
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        from anotador import __version__
        from anotador.core.windows_integration import WindowsRegistry
        from anotador.core.windows_integration import sync_installed_version as sync
        try:
            sync(WindowsRegistry(), __version__, sys.executable)
        except OSError:
            pass


def main() -> int:
    if installer_command(sys.argv[1:]):
        return 0
    mark_as_running()
    sync_installed_version()
    pdfs, screenshot = parse_args(sys.argv[1:])
    set_taskbar_identity()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(app_icon())
    if sys.platform.startswith("linux"):
        # Une la ventana con su entrada del menú (anotop-at.desktop): así GNOME y KDE
        # muestran el icono de la app en el dock, sobre todo con Wayland.
        app.setDesktopFileName(DESKTOP_NAME)
    window = None
    # Errores inesperados: al registro y aviso «Algo ha fallado» (en el .exe no se
    # verían). Con --screenshot no hay nadie mirando: solo se apuntan.
    CrashHandler(lambda: window, show_dialog=not screenshot).install()
    instance = None
    if not screenshot:
        instance = SingleInstance(channel_name(os.environ.get(SETTINGS_DIR_ENV)))
        if not instance.try_become_primary() and instance.send_to_primary(pdfs):
            return 0  # la ventana que ya estaba abierta se encarga
    # Aspecto inspirado en las apps de Apple: el tema y el color que eligió el usuario
    # (por defecto, claro u oscuro según Windows, con acento azul).
    apply_appearance(app, *load_appearance(open_settings()))
    install_altgr_guard(app)  # AltGr+E escribe «€» en los campos en vez de activar la goma
    window = MainWindow()
    window.show()
    if instance is not None:
        instance.filesReceived.connect(window.open_from_other_instance)
    opened = all([window.open_file(pdf) for pdf in pdfs])

    if screenshot:
        def capture():
            ok = window.grab().save(screenshot)
            app.exit(0 if ok and opened else 1)
        QTimer.singleShot(SCREENSHOT_DELAY_MS, capture)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
