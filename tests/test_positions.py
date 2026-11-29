"""Página en la que se quedó cada documento (sin Qt)."""

import os

from anotador.core.positions import last_page, remember_page


def test_remember_and_find_page(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    entries = remember_page([], a, 4)
    entries = remember_page(entries, b, 9)
    assert last_page(entries, a) == 4
    assert last_page(entries, str(b).upper() if os.name == "nt" else b) == 9
    assert last_page(entries, tmp_path / "c.pdf") == 0


def test_latest_first_without_duplicates(tmp_path):
    a, b = tmp_path / "a.pdf", tmp_path / "b.pdf"
    entries = remember_page(remember_page(remember_page([], a, 1), b, 2), a, 7)
    assert len(entries) == 2
    assert last_page(entries, a) == 7
    assert entries[0].endswith("a.pdf")


def test_first_page_is_not_stored(tmp_path):
    a = tmp_path / "a.pdf"
    assert remember_page(remember_page([], a, 5), a, 0) == []


def test_limit_and_broken_entries_are_ignored(tmp_path):
    entries = ["basura", "x\tc:/y.pdf", ""]
    for i in range(5):
        entries = remember_page(entries, tmp_path / f"{i}.pdf", i + 1, limit=3)
    assert len(entries) == 3
    assert last_page(entries, tmp_path / "4.pdf") == 5
    assert last_page(entries, tmp_path / "0.pdf") == 0  # el más antiguo se ha ido
