"""Copias de seguridad desde la ventana: cuándo se hacen, se borran y se recuperan."""

import pytest
from PySide6.QtWidgets import QApplication

from anotador.core.annotations import MARKUP_COLORS
from anotador.core.backup import find_backup

RED = MARKUP_COLORS[4][1]


@pytest.fixture
def make_window(qapp, tmp_path, monkeypatch):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui import main_window
    from anotador.ui.main_window import MainWindow

    def no_dialogs(*args):  # un aviso inesperado haría esperar al test para siempre
        raise AssertionError(f"Aviso inesperado: {args[1:]}")
    monkeypatch.setattr(main_window.QMessageBox, "warning", no_dialogs)
    windows = []

    def _make(recover=True):
        win = MainWindow()
        win._ask_recover = lambda backup: recover
        win.show()
        windows.append(win)
        return win

    yield _make
    for win in windows:
        win._closing_for_update = True
        win.close()


@pytest.fixture
def pdf(make_pdf):
    return make_pdf([(300, 400)] * 2, name="apuntes.pdf")


def add_note(win, text="sin guardar"):
    """Lo que hace la ventana al crear una nota, sin el cuadro de diálogo."""
    win._apply(lambda: win._doc.add_note(0, (100, 100), text, RED))
    win._page_changed(0)


def crash(win):
    """Simula un cierre inesperado: la ventana desaparece sin cerrar las pestañas ni
    borrar las copias (al morir el proceso, Windows suelta los archivos abiertos)."""
    win._backup_timer.stop()
    for view in win._views:
        view.document.close()
        view.set_document(None)
    win._views.clear()
    win.hide()


def test_a_change_is_backed_up_and_saving_removes_the_copy(make_window, pdf):
    win = make_window()
    win.open_file(pdf)
    folder = win._backup_folder()
    add_note(win)
    assert win._backup_timer.isActive()  # la copia se hará en unos segundos
    win._write_backups()
    assert find_backup(folder, pdf) is not None
    assert win.save()
    assert find_backup(folder, pdf) is None


def test_undoing_everything_removes_the_copy(make_window, pdf):
    win = make_window()
    win.open_file(pdf)
    add_note(win)
    win._write_backups()
    win.undo()
    assert find_backup(win._backup_folder(), pdf) is None


def test_closing_without_saving_removes_the_copy(make_window, pdf):
    win = make_window()
    win.open_file(pdf)
    add_note(win)
    win._write_backups()
    win._remove_tab(0)  # «No guardar» ya contestado
    assert find_backup(win._backup_folder(), pdf) is None


def test_after_a_crash_the_annotations_can_be_recovered(make_window, pdf):
    original = pdf.read_bytes()
    first = make_window()
    first.open_file(pdf)
    add_note(first)
    first._write_backups()
    crash(first)

    win = make_window(recover=True)
    assert win.open_file(pdf)
    QApplication.processEvents()
    doc = win._doc
    assert doc.modified and [a.text for a in doc.annotations(0)] == ["sin guardar"]
    assert win.isWindowModified() and win.act_save.isEnabled()
    assert pdf.read_bytes() == original  # el PDF no cambia hasta Guardar
    assert win.save()
    assert find_backup(win._backup_folder(), pdf) is None
    assert pdf.read_bytes() != original


def test_discarding_the_recovery_opens_the_saved_pdf(make_window, pdf):
    first = make_window()
    first.open_file(pdf)
    add_note(first)
    first._write_backups()
    crash(first)

    win = make_window(recover=False)
    assert win.open_file(pdf)
    assert not win._doc.modified and win._doc.annotations(0) == []
    assert find_backup(win._backup_folder(), pdf) is None


def test_recovered_copy_survives_a_second_crash(make_window, pdf):
    first = make_window()
    first.open_file(pdf)
    add_note(first)
    first._write_backups()
    crash(first)
    second = make_window(recover=True)
    second.open_file(pdf)
    crash(second)  # vuelve a cerrarse antes de guardar
    third = make_window(recover=True)
    third.open_file(pdf)
    assert [a.text for a in third._doc.annotations(0)] == ["sin guardar"]


def test_switching_tabs_does_not_rewrite_an_up_to_date_copy(make_window, pdf, make_pdf):
    win = make_window()
    win.open_file(pdf)
    add_note(win)
    win._write_backups()
    win.open_file(make_pdf([(300, 400)], name="otro.pdf"))
    win.tab_bar.setCurrentIndex(0)  # vuelve al documento con la copia ya hecha
    assert not win._backup_pending
    add_note(win, "otra más")  # un cambio de verdad sí la pide
    assert win._backup_pending == {win._doc}


def test_after_a_crash_the_open_tabs_are_offered(make_window, pdf, make_pdf):
    other = make_pdf([(300, 400)], name="otro.pdf")
    first = make_window()
    first.open_file(pdf)
    first.open_file(other)
    first.close_tab(1)
    crash(first)  # sin pasar por closeEvent, que es donde se apuntaban
    win = make_window()
    assert win.restore_bar.isVisibleTo(win)
    assert win._saved_tabs() == ([str(pdf)], 0)


def test_closing_normally_still_remembers_the_tabs(make_window, pdf, make_pdf):
    first = make_window()
    first.open_file(pdf)
    first.open_file(make_pdf([(300, 400)], name="otro.pdf"))
    first.close()
    win = make_window()
    paths, active = win._saved_tabs()
    assert len(paths) == 2 and active == 1


def test_a_failed_recovery_keeps_the_copy(make_window, pdf, monkeypatch):
    """Si no se puede abrir la copia, no se borra ni se abre el PDF (la siguiente
    copia la sustituiría): se puede reintentar o descartar al volver a abrirlo."""
    first = make_window()
    first.open_file(pdf)
    add_note(first)
    first._write_backups()
    crash(first)
    folder = first._backup_folder()
    find_backup(folder, pdf).copy.write_bytes(b"esto no es un PDF")

    from anotador.ui import main_window
    warnings = []
    monkeypatch.setattr(main_window.QMessageBox, "warning",
                        lambda *args: warnings.append(args[1]))
    win = make_window(recover=True)
    assert not win.open_file(pdf)
    assert warnings == ["No se pudieron recuperar las anotaciones"]
    assert win.documents == []
    assert find_backup(folder, pdf) is not None
    assert not list(folder.glob("*.recuperado*"))  # sin restos de la copia de trabajo

    win._ask_recover = lambda backup: False  # «Descartar»
    assert win.open_file(pdf)
    assert not win._doc.modified
    assert find_backup(folder, pdf) is None
