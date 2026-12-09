"""Fuentes con un ascender y un descender absurdos, que dan cajas de texto gigantes.

MuPDF calcula la caja de cada letra (la que usan la selección, las marcas y la
búsqueda) con el ascender y el descender del descriptor de su fuente: ``/Ascent`` y
``/Descent``, en milésimas de em. Al crear un PDF, Word copia ahí el recuadro de la fuente
*entera*: en Cambria, que incluye los símbolos matemáticos, son 3117 y -2464. La caja de
una letra de 10 pt mide entonces 56 pt, se mete en las líneas de al lado y la selección
(y los resaltados que se guardan) salen como bloques enormes.

Aquí se sustituyen esos valores por otros típicos, pero solo en la copia de solo lectura
de la que se extrae el texto (ver ``PdfDocument._text_page``): el archivo PDF y el
documento que se anota no se tocan, y el aspecto de la página no depende de estos valores.
"""

import re

import pymupdf

# Alto de línea (ascender + |descender|) a partir del cual se considera absurdo. Las fuentes
# normales miden entre 1 y 1,5 em; las muy altas (escrituras con acentos apilados) llegan a
# 2 em, y no se tocan. Con más, la caja de una línea ya tapa por entero a la siguiente (las
# líneas están a ~1,2 em), así que no sirve para seleccionar: es el mismo fallo, aunque
# menos exagerado que el de Cambria (5,6 em).
MAX_LINE_HEIGHT = 2000
# Lo que se pone en su lugar: lo típico de una fuente de texto, 1,2 em en total (como la
# separación habitual entre líneas, así las cajas de líneas seguidas no se pisan).
TYPICAL_ASCENT = 950
TYPICAL_DESCENT = -250


def fix_font_metrics(doc: pymupdf.Document, index: int) -> int:
    """Corrige las fuentes de la página ``index`` de ``doc`` con un ascender/descender
    absurdo (cambia ``doc`` en memoria; no lo guardes). Devuelve cuántas ha corregido.

    Hay que llamarla antes de extraer el texto de la página: MuPDF lee las métricas al
    cargar la fuente y la guarda, así que después ya no sirve de nada."""
    # Un PDF mal formado no debe impedir leer su texto: lo que no se pueda corregir se queda
    # como esté. Se captura Exception porque los errores de MuPDF (mupdf.FzErrorBase) no son
    # RuntimeError ni ValueError, y por fuente, para que una rota no frene a las demás.
    try:
        fonts = doc.get_page_fonts(index)  # incluye las fuentes de los XObjects
    except Exception:
        return 0
    fixed = 0
    for font in fonts:
        try:
            for owner, path in _descriptors(doc, font[0]):
                fixed += _fix_descriptor(doc, owner, path)
        except Exception:
            continue
    return fixed


def _descriptors(doc: pymupdf.Document, font: int):
    """Dónde está el descriptor de una fuente, como pares (objeto, ruta de la clave).

    Casi siempre es un objeto aparte (ruta vacía), pero MuPDF también admite que vaya
    dentro del de la fuente. En las fuentes compuestas (Type0, la de los textos CID:
    chino, japonés, símbolos…) el descriptor está en la fuente descendiente."""
    fonts = [font]
    kind, value = doc.xref_get_key(font, "DescendantFonts")
    if kind != "null":
        if kind == "xref":  # la lista es un objeto aparte
            value = doc.xref_object(int(value.split()[0]), compressed=True)
        fonts = [int(n) for n in re.findall(r"(\d+) \d+ R", value)]
    for xref in fonts:
        kind, value = doc.xref_get_key(xref, "FontDescriptor")
        if kind == "xref":
            yield int(value.split()[0]), ""
        elif kind == "dict":
            yield xref, "FontDescriptor/"


def _fix_descriptor(doc: pymupdf.Document, xref: int, path: str) -> int:
    """1 si el descriptor tenía un ascender/descender absurdo y se ha corregido, si no 0.

    ``path`` es la ruta, dentro del objeto ``xref``, hasta el diccionario del descriptor."""
    ascent, descent = _number(doc, xref, path + "Ascent"), _number(doc, xref, path + "Descent")
    if ascent + abs(descent) <= MAX_LINE_HEIGHT:
        return 0
    doc.xref_set_key(xref, path + "Ascent", str(TYPICAL_ASCENT))
    doc.xref_set_key(xref, path + "Descent", str(TYPICAL_DESCENT))
    return 1


def _number(doc: pymupdf.Document, xref: int, key: str) -> float:
    """Valor numérico de una clave del objeto (0 si falta o no es un número)."""
    kind, value = doc.xref_get_key(xref, key)
    if kind in ("int", "float"):
        try:
            return float(value)
        except ValueError:
            pass
    return 0.0
