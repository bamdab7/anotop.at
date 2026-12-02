"""Tests de las funciones de pestañas (sin Qt)."""

from anotador.core.tabs import MODIFIED_MARK, find_open, same_file, tab_title


def test_find_open_matches_the_same_file_written_differently(tmp_path):
    a = tmp_path / "Uno.pdf"
    b = tmp_path / "dos.pdf"
    a.write_bytes(b"%PDF")
    b.write_bytes(b"%PDF")
    paths = [a, b]
    assert find_open(paths, b) == 1
    assert find_open(paths, str(tmp_path / "sub" / ".." / "Uno.pdf")) == 0
    assert find_open(paths, tmp_path / "tres.pdf") is None


def test_same_file_works_when_the_file_no_longer_exists(tmp_path):
    missing = tmp_path / "borrado.pdf"
    assert same_file(missing, str(missing))
    assert not same_file(missing, tmp_path / "otro.pdf")


def test_tab_title_marks_unsaved_changes_and_escapes_ampersand():
    assert tab_title("C:/docs/Informe.pdf", False) == "Informe.pdf"
    assert tab_title("C:/docs/Informe.pdf", True) == MODIFIED_MARK + "Informe.pdf"
    assert tab_title("C:/docs/A & B.pdf", False) == "A && B.pdf"


def test_tabs_to_restore_skips_missing_and_repeated_files(tmp_path):
    from anotador.core.tabs import tabs_to_restore
    a, b, c = (tmp_path / f"{n}.pdf" for n in "abc")
    a.write_bytes(b"x")
    c.write_bytes(b"x")
    paths = [str(a), str(b), str(a), str(c)]  # b ya no existe; a está dos veces
    assert tabs_to_restore(paths, 3) == ([str(a), str(c)], 1)
    assert tabs_to_restore(paths, 0) == ([str(a), str(c)], 0)
    # La activa ya no existe: queda la anterior que sí está.
    assert tabs_to_restore(paths, 1) == ([str(a), str(c)], 0)
    assert tabs_to_restore([str(b)], 0) == ([], 0)
    assert tabs_to_restore([], 0) == ([], 0)
