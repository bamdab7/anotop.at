"""Zoom con el gesto de pellizcar (pantalla táctil y touchpad)."""

import pytest
from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtGui import QNativeGestureEvent, QPointingDevice, QWheelEvent
from PySide6.QtWidgets import QApplication

from anotador.core.layout import DocumentPoint


@pytest.fixture
def view(qapp, tmp_path, monkeypatch, make_pdf):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.resize(900, 800)
    win.show()
    win.open_file(make_pdf([(300, 400)] * 3))
    win.view.set_zoom(1.0)
    QApplication.processEvents()
    yield win.view
    win._closing_for_update = True
    win.close()


def doc_point_under(view, pos: QPointF) -> DocumentPoint:
    content = pos - view._origin()
    return view._layout.to_document(content.x(), content.y())


def test_pinch_zooms_around_the_fingers(view):
    center = QPointF(300, 200)
    before = doc_point_under(view, center)
    view.pinch(Qt.GestureStarted, 1.0, center)
    view.pinch(Qt.GestureUpdated, 1.5, center)
    view.pinch(Qt.GestureUpdated, 2.0, center)  # la escala es desde el principio
    view.pinch(Qt.GestureFinished, 2.0, center)
    assert view.zoom == pytest.approx(2.0)
    after = doc_point_under(view, center)
    # En vertical, lo que hay entre los dedos se queda quieto. En horizontal no
    # siempre: mientras la página cabe a lo ancho, va centrada.
    assert after.page == before.page
    assert after.y == pytest.approx(before.y, abs=1)
    view.pinch(Qt.GestureStarted, 1.0, center)  # un pellizco nuevo parte del zoom actual
    view.pinch(Qt.GestureFinished, 0.5, center)
    assert view.zoom == pytest.approx(1.0)


def test_pinch_cancels_a_selection_drag_started_by_the_first_finger(view):
    view._drag = view._drag.__class__.TEXT
    view.pinch(Qt.GestureStarted, 1.0, QPointF(100, 100))
    assert not view.is_busy


def test_touchpad_native_zoom_gesture(view):
    event = QNativeGestureEvent(Qt.ZoomNativeGesture, QPointingDevice.primaryPointingDevice(),
                                2, QPointF(300, 200), QPointF(300, 200),
                                QPointF(view.viewport().mapToGlobal(QPoint(300, 200))),
                                0.25, QPointF(), 0)
    QApplication.sendEvent(view.viewport(), event)
    assert view.zoom == pytest.approx(1.25)


def test_touchpad_pinch_as_small_ctrl_wheel_steps(view):
    pos = QPointF(300, 200)
    for _ in range(10):  # diez pasitos de 1/10 equivalen a un «clic» de rueda
        event = QWheelEvent(pos, QPointF(view.viewport().mapToGlobal(pos.toPoint())),
                            QPoint(), QPoint(0, 12), Qt.NoButton, Qt.ControlModifier,
                            Qt.NoScrollPhase, False)
        QApplication.sendEvent(view.viewport(), event)
    from anotador.ui.page_view import WHEEL_ZOOM_FACTOR
    assert view.zoom == pytest.approx(WHEEL_ZOOM_FACTOR, rel=0.01)
