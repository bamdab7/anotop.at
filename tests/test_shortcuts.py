"""Textos de la ventana «Atajos de teclado»."""

from anotador.core.shortcuts import clean_label, matches_filter, spanish_shortcut, split_keys


def test_split_keys_handles_the_plus_key():
    assert split_keys("Ctrl+Shift+A") == ["Ctrl", "Shift", "A"]
    assert split_keys("Ctrl++") == ["Ctrl", "+"]
    assert split_keys("F1") == ["F1"]
    assert split_keys("") == []


def test_spanish_key_names():
    assert spanish_shortcut("Ctrl+Shift+A") == "Ctrl+Mayús+A"
    assert spanish_shortcut("Ctrl+PgUp") == "Ctrl+RePág"
    assert spanish_shortcut("Ctrl+PgDown") == "Ctrl+AvPág"
    assert spanish_shortcut("Del") == "Supr"
    assert spanish_shortcut("Shift+F3") == "Mayús+F3"


def test_several_shortcuts_are_joined_with_o():
    assert spanish_shortcut("Ctrl+Y, Ctrl+Shift+Z") == "Ctrl+Y o Ctrl+Mayús+Z"
    assert spanish_shortcut("Ctrl++, Ctrl+=") == "Ctrl++ o Ctrl+="


def test_clean_label_removes_accelerator_and_ellipsis():
    assert clean_label("&Abrir…") == "Abrir"
    assert clean_label("Guardar &como...") == "Guardar como"
    assert clean_label("Notas && dibujos") == "Notas & dibujos"


def test_filter_ignores_case_and_accents():
    assert matches_filter("pagina", "Página siguiente")
    assert matches_filter("MAYÚS", "Ctrl+Mayús+A")
    assert matches_filter("", "lo que sea")
    assert not matches_filter("zoom", "Guardar", "Ctrl+S")
