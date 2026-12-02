"""Mientras se hace scroll, las páginas lentas de dibujar esperan a que se pare."""

import time

import pytest
from PySide6.QtWidgets import QApplication

from anotador.ui.page_view import PAGE_IMAGE, SLOW_RENDER_MS


@pytest.fixture
def view(qapp, tmp_path, monkeypatch, make_pdf):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(900, 800)
    win.show()
    win.open_file(make_pdf([(300, 400)] * 20))
    win.view.set_zoom(1.0)
    view = win.view
    yield view
    win._closing_for_update = True
    win.close()


def scroll_to_page(view, page):
    view.go_to_page(page)  # mueve la barra: cuenta como scroll
    view._render_timer.stop()


def rendered(view, page):
    return (page, PAGE_IMAGE) in view._cache


def wait_until(condition, timeout_ms=5000):
    """Espera a que se cumpla ``condition`` (con un límite holgado): en GitHub Actions
    el ordenador es más lento y un tiempo fijo no siempre basta."""
    end = time.monotonic() + timeout_ms / 1000
    while not condition() and time.monotonic() < end:
        QApplication.processEvents()
        time.sleep(0.005)
    return condition()


def test_render_time_is_measured(view):
    assert wait_until(lambda: rendered(view, 0))
    assert 0 in view._render_ms


def test_slow_pages_wait_until_scrolling_stops(view):
    for page in range(20):
        view._note_render_time(page, SLOW_RENDER_MS * 4)  # como un escaneo pesado
    scroll_to_page(view, 10)
    view._render_next()
    assert not rendered(view, 10)  # aún se está haciendo scroll
    assert view._render_timer.isActive()  # pero queda pendiente para cuando pare
    assert wait_until(lambda: rendered(view, 10))


def test_fast_pages_render_while_scrolling(view):
    for page in range(20):
        view._note_render_time(page, 1)
    view._slowest_render_ms = 1
    scroll_to_page(view, 12)
    view._render_next()
    assert rendered(view, 12)


def test_unmeasured_pages_are_as_slow_as_the_slowest(view):
    view._note_render_time(0, SLOW_RENDER_MS * 4)
    scroll_to_page(view, 15)  # nunca dibujada
    view._render_next()
    assert not rendered(view, 15)


def test_setting_the_document_again_forgets_the_times(view):
    view._note_render_time(0, SLOW_RENDER_MS * 4)
    view.set_document(view.document)
    assert view._render_ms == {}
    assert view._slowest_render_ms == 0
