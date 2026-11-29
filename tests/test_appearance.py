"""Tema y color de acento (sin Qt)."""

import re

from anotador.core.appearance import (ACCENTS, DEFAULT_ACCENT, ThemeMode, accent, theme_mode,
                                      translucent)


def test_saved_values_are_read_with_safe_defaults():
    assert theme_mode("dark") == ThemeMode.DARK
    assert theme_mode(None) == ThemeMode.AUTO
    assert theme_mode("morado") == ThemeMode.AUTO
    assert accent("green").label == "Verde"
    assert accent(None) is DEFAULT_ACCENT
    assert accent("amarillo_que_ya_no_existe") is DEFAULT_ACCENT


def test_accents_are_valid_and_readable_with_white_text():
    keys = [a.key for a in ACCENTS]
    assert len(keys) == len(set(keys))
    for a in ACCENTS:
        for color in (a.light, a.dark):
            assert re.fullmatch(r"#[0-9a-f]{6}", color)
            r, g, b = (int(color[i:i + 2], 16) / 255 for i in (1, 3, 5))
            assert 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.65  # no demasiado claro


def test_translucent():
    assert translucent("#007aff", 0.5) == "rgba(0, 122, 255, 0.5)"
