"""Copias de seguridad de las anotaciones sin guardar."""

import os
import re
from datetime import datetime, timedelta

import pymupdf
import pytest

from anotador.core.annotations import MARKUP_COLORS, MarkupKind
from anotador.core.backup import (backup_key, delete_backup, find_backup, remove_old_backups,
                                  working_copy, write_backup)
from anotador.core.document import PdfDocument

RED = MARKUP_COLORS[4][1]
BLACK = MARKUP_COLORS[5][1]
NOW = datetime(2026, 12, 3, 14, 5)


@pytest.fixture
def pdf(tmp_path):
    doc = pymupdf.open()
    for i in range(2):
        doc.new_page(width=300, height=400).insert_text((20, 40), f"Página {i + 1}")
    doc[1].set_rotation(90)
    path = tmp_path / "libro.pdf"
    doc.save(path)
    doc.close()
    return path


@pytest.fixture
def folder(tmp_path):
    return tmp_path / "copias"


def texts(doc, page=0):
    return [a.text for a in doc.annotations(page)]


def test_key_ignores_case_and_relative_paths(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert backup_key("libro.pdf") == backup_key(tmp_path / "libro.pdf")
    assert backup_key(tmp_path / "LIBRO.PDF") == backup_key(tmp_path / "libro.pdf") or \
        os.path.normcase("A") == "A"  # fuera de Windows, las mayúsculas sí cuentan
    assert backup_key(tmp_path / "otro.pdf") != backup_key(tmp_path / "libro.pdf")


def test_backup_keeps_unsaved_annotations_and_never_touches_the_original(pdf, folder):
    original_bytes = pdf.read_bytes()
    doc = PdfDocument(pdf)
    doc.add_note(0, (100, 100), "sin guardar", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.close()  # como si la app se cerrara de golpe
    assert pdf.read_bytes() == original_bytes

    backup = find_backup(folder, pdf)
    assert backup is not None and backup.saved_at == NOW
    assert not backup.original_changed
    recovered = PdfDocument(pdf, source=working_copy(backup))
    assert recovered.path == pdf
    assert recovered.modified  # lo recuperado aún no está en el PDF
    assert texts(recovered) == ["sin guardar"]
    recovered.save()
    assert not recovered.modified
    recovered.close()
    reopened = PdfDocument(pdf)
    assert texts(reopened) == ["sin guardar"]
    reopened.close()


def test_backup_does_not_break_undo_or_the_next_save(pdf, folder):
    """La copia se escribe a mitad del trabajo: después, deshacer, rehacer y el
    guardado incremental tienen que seguir funcionando con todas las anotaciones."""
    doc = PdfDocument(pdf)
    doc.add_note(0, (100, 100), "una", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.add_note(0, (150, 100), "dos", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.add_ink(1, [[(10, 10), (90, 10)]], BLACK, 1)
    assert doc.undo().label == "dibujar"
    assert doc.redo() is not None
    doc.undo()
    doc.save()
    doc.close()
    reopened = PdfDocument(pdf)
    assert texts(reopened) == ["una", "dos"]
    assert reopened.annotations(1) == []
    reopened.close()


def test_recovered_document_can_be_closed_without_saving(pdf, folder):
    doc = PdfDocument(pdf)
    doc.add_note(0, (100, 100), "nota", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.close()
    copy = working_copy(find_backup(folder, pdf))
    recovered = PdfDocument(pdf, source=copy)
    recovered.close()
    assert not copy.exists()  # la copia de trabajo se borra al cerrar
    assert find_backup(folder, pdf) is not None  # la de seguridad, no


def test_changed_original_is_detected(pdf, folder):
    doc = PdfDocument(pdf)
    doc.add_note(0, (100, 100), "nota", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.close()
    pdf.write_bytes(pdf.read_bytes() + b"\n%otro programa\n")
    assert find_backup(folder, pdf).original_changed


def test_delete_and_missing_backups(pdf, folder):
    assert find_backup(folder, pdf) is None  # ni siquiera existe la carpeta
    doc = PdfDocument(pdf)
    doc.add_note(0, (100, 100), "nota", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.close()
    delete_backup(folder, pdf)
    assert find_backup(folder, pdf) is None
    assert list(folder.iterdir()) == []


def test_damaged_info_file_is_ignored(pdf, folder):
    doc = PdfDocument(pdf)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.close()
    next(folder.glob("*.json")).write_text("{roto", encoding="utf-8")
    assert find_backup(folder, pdf) is None


def test_backup_is_refused_in_the_middle_of_a_gesture(pdf, folder):
    from anotador.core.document import DocumentError
    doc = PdfDocument(pdf)
    doc.begin_operation("borrar")
    assert doc.busy
    with pytest.raises(DocumentError):
        write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.end_operation()
    doc.close()


def test_old_backups_are_removed(pdf, folder):
    doc = PdfDocument(pdf)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.close()
    files = list(folder.iterdir())
    remove_old_backups(folder, datetime.now())
    assert sorted(folder.iterdir()) == sorted(files)  # recientes: se quedan
    remove_old_backups(folder, datetime.now() + timedelta(days=31))
    assert list(folder.iterdir()) == []


def test_undone_change_does_not_come_back_after_a_backup(pdf, folder):
    doc = PdfDocument(pdf)
    doc.add_note(0, (100, 100), "deshecha", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.undo()
    doc.add_note(0, (150, 100), "buena", RED)
    write_backup(folder, doc.path, doc.save_copy, NOW)
    doc.save()
    doc.close()
    reopened = PdfDocument(pdf)
    assert texts(reopened) == ["buena"]
    reopened.close()
    recovered = PdfDocument(pdf, source=working_copy(find_backup(folder, pdf)))
    assert texts(recovered) == ["buena"]
    recovered.close()


@pytest.fixture
def busy_pdf(tmp_path):
    """Tres páginas con texto (la segunda, rotada) y una nota que ya venía en el PDF."""
    doc = pymupdf.open()
    for i in range(3):
        page = doc.new_page(width=300, height=400)
        page.insert_text((20, 40), f"Texto de la pagina {i + 1} para resaltar")
    doc[1].set_rotation(90)
    doc[2].add_text_annot((200, 200), "nota de antes")
    path = tmp_path / "lleno.pdf"
    doc.save(path)
    doc.close()
    return path


def _same_as_backup(doc, folder):
    write_backup(folder, doc.path, doc.save_copy, NOW)
    copy = PdfDocument(doc.path, source=working_copy(find_backup(folder, doc.path)))
    try:
        assert copy.all_annotations() == doc.all_annotations()
        for page in range(doc.page_count):
            assert copy.render_page(page, 1.0).samples == doc.render_page(page, 1.0).samples
    finally:
        copy.close()


def test_backup_matches_the_open_document_after_every_kind_of_change(busy_pdf, folder):
    yellow = MARKUP_COLORS[0][1]
    doc = PdfDocument(busy_pdf)
    steps = [
        lambda: doc.add_text_markup(doc.select_text(0, (15, 25), (250, 45)),
                                    MarkupKind.HIGHLIGHT, yellow),
        lambda: doc.add_text_markup(doc.select_text(1, (15, 25), (390, 45)),
                                    MarkupKind.UNDERLINE, RED),
        lambda: doc.add_text_box(0, (40, 100, 200, 160), "  cuadro\ncon dos líneas ", RED),
        lambda: doc.add_ink(1, [[(10, 100), (90, 120), (150, 100)]], BLACK, 2),
        lambda: doc.add_ink(1, [[(10, 200), (90, 220)]], BLACK, 2),
        lambda: doc.add_note(1, (200, 250), "nota girada", RED),
    ]
    for step in steps:
        step()
        _same_as_backup(doc, folder)

    box = next(a for a in doc.annotations(0) if a.kind == "FreeText")
    old_note = next(a for a in doc.annotations(2) if a.kind == "Text")
    edits = [
        lambda: doc.set_annotation_text(0, box.xref, "texto nuevo", 14),
        lambda: doc.set_annotation_color(0, box.xref, BLACK),
        lambda: doc.resize_text_box(0, box.xref, (40, 100, 260, 200)),
        lambda: doc.move_annotation(2, old_note.xref, 20, -30),
        lambda: doc.set_annotation_text(2, old_note.xref, "nota de antes, editada"),
        lambda: doc.erase_ink(1, (10, 210), (90, 210), 5),
        lambda: doc.delete_annotation(1, doc.annotations(1)[-1].xref),
    ]
    for edit in edits:
        edit()
        _same_as_backup(doc, folder)

    # Las copias no han estropeado el historial: se puede deshacer todo...
    while doc.undo() is not None:
        _same_as_backup(doc, folder)
    assert not doc.modified
    assert [a.text for a in doc.all_annotations()] == ["nota de antes"]
    # ...y rehacerlo, y guardarlo.
    while doc.redo() is not None:
        pass
    expected = doc.all_annotations()
    doc.save()
    doc.close()
    reopened = PdfDocument(busy_pdf)
    assert [(a.kind, a.text) for a in reopened.all_annotations()] == \
        [(a.kind, a.text) for a in expected]
    reopened.close()


@pytest.fixture
def linked_pdf(tmp_path):
    """Cuatro páginas. La primera tiene un enlace a la última, que trae una nota; la
    lista de anotaciones de la primera es un objeto aparte («/Annots 12 0 R»)."""
    doc = pymupdf.open()
    for i in range(4):
        doc.new_page(width=300, height=400).insert_text((20, 40), f"Página {i + 1}")
    doc[3].add_text_annot((200, 200), "nota de la última")
    doc[0].insert_link({"kind": pymupdf.LINK_GOTO, "from": pymupdf.Rect(20, 20, 120, 50),
                        "page": 3})
    page_xref = doc.page_xref(0)
    annots = doc.get_new_xref()
    doc.update_object(annots, doc.xref_get_key(page_xref, "Annots")[1])
    doc.xref_set_key(page_xref, "Annots", f"{annots} 0 R")
    path = tmp_path / "enlazado.pdf"
    doc.save(path)
    doc.close()
    return path


def test_backup_only_looks_at_the_changed_pages(linked_pdf):
    from anotador.core.document import _annotation_objects
    doc = PdfDocument(linked_pdf)
    raw = doc._doc
    objects = _annotation_objects(raw, [0])
    assert raw.page_xref(0) in objects
    assert raw.xref_get_key(raw.page_xref(0), "Annots")[0] == "xref"
    link = raw[0].first_link
    assert link is not None
    # La página del destino del enlace entra (es una referencia), pero no se recorre:
    # su nota y su contenido se quedan fuera.
    last_note = doc.annotations(3)[0].xref
    assert last_note not in objects
    contents = raw.xref_get_key(raw.page_xref(3), "Contents")[1]
    assert not objects & {int(x) for x in re.findall(r"(\d+) 0 R", contents)}
    doc.close()


def test_backup_with_a_separate_annotation_list(linked_pdf, folder):
    doc = PdfDocument(linked_pdf)
    doc.add_note(0, (100, 150), "nueva", RED)
    _same_as_backup(doc, folder)
    old_note = doc.annotations(3)[0]
    doc.move_annotation(3, old_note.xref, 10, 10)
    doc.set_annotation_text(3, old_note.xref, "editada")
    _same_as_backup(doc, folder)
    doc.delete_annotation(0, next(a for a in doc.annotations(0) if a.text == "nueva").xref)
    _same_as_backup(doc, folder)
    doc.close()
