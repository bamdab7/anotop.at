"""Textos de la ventana «Atajos de teclado» (sin Qt, para poder probarlos).

Qt escribe los atajos con los nombres ingleses de las teclas («Ctrl+Shift+PgUp»).
Aquí se traducen a los que trae impreso un teclado español («Ctrl+Mayús+RePág»).
"""

from .search import fold

SPANISH_KEYS = {
    "Shift": "Mayús",
    "Del": "Supr",
    "Delete": "Supr",
    "Ins": "Insert",
    "Home": "Inicio",
    "End": "Fin",
    "PgUp": "RePág",
    "PgDown": "AvPág",
    "Return": "Intro",
    "Enter": "Intro",
    "Backspace": "Retroceso",
    "Space": "Espacio",
    "Left": "←",
    "Right": "→",
    "Up": "↑",
    "Down": "↓",
}


def split_keys(sequence: str) -> list[str]:
    """«Ctrl+Shift+A» → ["Ctrl", "Shift", "A"]. «Ctrl++» → ["Ctrl", "+"]."""
    if not sequence:
        return []
    if sequence == "+":
        return ["+"]
    if sequence.endswith("++"):
        return split_keys(sequence[:-2]) + ["+"]
    return sequence.split("+")


def spanish_shortcut(sequence: str) -> str:
    """Un atajo en el formato de Qt (``QKeySequence.PortableText``), con los nombres
    de las teclas en español. Si hay varios separados por «, », los une con « o »."""
    combos = [part.strip() for part in sequence.split(", ") if part.strip()]
    return " o ".join("+".join(SPANISH_KEYS.get(key, key) for key in split_keys(combo))
                      for combo in combos)


def clean_label(text: str) -> str:
    """Texto de un menú sin la «&» del acelerador ni los puntos suspensivos finales."""
    text = text.replace("&&", "\0").replace("&", "").replace("\0", "&")
    for suffix in ("…", "..."):
        if text.endswith(suffix):
            text = text[: -len(suffix)]
    return text.strip()


def matches_filter(query: str, *texts: str) -> bool:
    """¿Aparece ``query`` en alguno de los textos? Sin distinguir mayúsculas ni tildes."""
    query = fold(query.strip())
    return not query or any(query in fold(text) for text in texts)
