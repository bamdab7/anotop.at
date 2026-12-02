"""Informar de errores: enlace a la issue, privacidad y registro (sin Qt)."""

import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from anotador.core.report import (MAX_DETAILS_CHARS, ReportKind, anonymize,
                                  append_to_log, format_error, issue_url, report_text,
                                  shorten, system_summary)

TEMPLATES = Path(__file__).parent.parent / ".github" / "ISSUE_TEMPLATE"


def query(url):
    return {k: v[0] for k, v in parse_qs(urlparse(url).query).items()}


def test_bug_url_fills_the_template_fields():
    url = issue_url("duena/repo", ReportKind.BUG, "Anotop.at: 1.0", "  Se cierra ",
                    "Traceback…")
    assert url.startswith("https://github.com/duena/repo/issues/new?")
    assert query(url) == {"template": "error.yml", "title": "[Error] Se cierra",
                          "version": "Anotop.at: 1.0", "detalles": "Traceback…"}


def test_idea_url_has_no_technical_details():
    params = query(issue_url("a/b", ReportKind.IDEA, "v", "", "Traceback…"))
    assert params["template"] == "mejora.yml"
    assert params["title"] == "[Idea] "
    assert "detalles" not in params


def test_url_fields_exist_in_the_github_templates():
    """Si se cambia el «id» de un campo en la plantilla, la app dejaría de rellenarlo."""
    for kind, fields in ((ReportKind.BUG, {"version", "detalles"}),
                         (ReportKind.IDEA, {"version"})):
        text = (TEMPLATES / kind.value).read_text(encoding="utf-8")
        ids = set(re.findall(r"^\s+id:\s*(\S+)", text, flags=re.MULTILINE))
        assert fields <= ids, kind


def test_long_details_keep_the_end_and_fit_in_a_url():
    details = "inicio\n" + "x" * 20000 + "\nValueError: lo importante"
    short = shorten(details, where="errores.log")
    assert len(short) <= MAX_DETAILS_CHARS
    assert short.endswith("ValueError: lo importante")
    assert "errores.log" in short
    assert len(issue_url("a/b", ReportKind.BUG, "v", "t", details)) < 8000
    assert shorten("corto") == "corto"


def test_anonymize_hides_the_user_folder_whatever_the_slashes():
    home = r"C:\Users\Nerea"
    text = r'File "C:\Users\Nerea\AppData\x.py", C:/users/nerea/Docs/a.pdf'
    assert anonymize(text, home) == r'File "~\AppData\x.py", ~/Docs/a.pdf'
    assert anonymize("C:\\algo", "C:\\") == "C:\\algo"  # sin nombre que ocultar


def test_format_error_and_report_text():
    try:
        raise ValueError("vaya")
    except ValueError as exc:
        text = format_error(type(exc), exc, exc.__traceback__)
    assert text.startswith("Traceback") and text.endswith("ValueError: vaya")
    assert report_text("sistema", " Título ", "detalle") == "Título\n\nsistema\n\ndetalle"
    assert report_text("sistema") == "sistema"


def test_system_summary_lists_versions():
    text = system_summary("9.9.9", {"Qt": "6.0"})
    assert text.splitlines()[0] == "Anotop.at: 9.9.9"
    assert "PyMuPDF: " in text and "Qt: 6.0" in text and "Sistema: " in text


def test_log_is_appended_and_trimmed(tmp_path):
    path = append_to_log(tmp_path / "carpeta", "primero", "2026-12-02 10:00:00")
    append_to_log(tmp_path / "carpeta", "segundo", "2026-12-02 10:01:00")
    text = path.read_text(encoding="utf-8")
    assert text.index("primero") < text.index("segundo")
    for i in range(40):
        append_to_log(path.parent, f"error {i} " + "x" * 100, "hoy", max_bytes=2000)
    text = path.read_text(encoding="utf-8")
    assert len(text.encode("utf-8")) <= 2000
    assert text.startswith("==== ")  # se corta por una entrada entera
    assert "error 39" in text and "primero" not in text
