"""Aspecto de la app elegido por el usuario: tema (claro, oscuro o el de Windows) y
color de acento. Sin Qt: la interfaz guarda estos valores y los aplica.
"""

from dataclasses import dataclass
from enum import Enum


class ThemeMode(Enum):
    AUTO = "auto"    # como Windows
    LIGHT = "light"
    DARK = "dark"


THEME_LABELS = {
    ThemeMode.AUTO: "Automático (como Windows)",
    ThemeMode.LIGHT: "Claro",
    ThemeMode.DARK: "Oscuro",
}


@dataclass(frozen=True)
class Accent:
    key: str     # lo que se guarda en las preferencias
    label: str   # nombre en la interfaz
    light: str   # color con el tema claro
    dark: str    # con el oscuro: algo más luminoso, como hace macOS

    def color(self, dark: bool) -> str:
        return self.dark if dark else self.light


# Colores de acento, ordenados por tono (los de macOS y algunos más). Todos se leen
# bien con texto blanco encima: por eso el amarillo es mostaza y no amarillo limón.
# Las claves no se pueden cambiar: son las que se guardan en las preferencias.
ACCENTS = [
    Accent("blue", "Azul", "#007aff", "#0a84ff"),
    Accent("indigo", "Índigo", "#5856d6", "#5e5ce6"),
    Accent("purple", "Morado", "#a550a7", "#b85cba"),
    Accent("pink", "Rosa", "#e0457b", "#ec5f93"),
    Accent("red", "Rojo", "#e0383e", "#ff453a"),
    Accent("orange", "Naranja", "#e8711c", "#f0861c"),
    Accent("mustard", "Mostaza", "#b8860b", "#c9971c"),
    Accent("brown", "Marrón", "#a2845e", "#ac8e68"),
    Accent("lime", "Lima", "#5f9e0f", "#6dab1a"),
    Accent("green", "Verde", "#28a745", "#30b350"),
    Accent("teal", "Turquesa", "#0e9aa7", "#22a8b4"),
    Accent("cyan", "Cian", "#0891b2", "#22a3c4"),
    Accent("graphite", "Grafito", "#8c8c8c", "#98989d"),
]
DEFAULT_ACCENT = ACCENTS[0]


def theme_mode(value) -> ThemeMode:
    """Interpreta lo guardado; si no hay nada o no se entiende, el de Windows."""
    try:
        return ThemeMode(value)
    except ValueError:
        return ThemeMode.AUTO


def accent(value) -> Accent:
    return next((a for a in ACCENTS if a.key == value), DEFAULT_ACCENT)


def translucent(color: str, alpha: float) -> str:
    """«#rrggbb» con transparencia, en el formato de las hojas de estilo de Qt."""
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r}, {g}, {b}, {alpha})"
