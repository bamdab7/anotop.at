"""Una sola ventana: los PDF abiertos con la app ya abierta van a esa ventana."""

import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import pytest

from anotador.core.single_instance import channel_name, decode_paths, encode_paths


# ---- Mensaje y nombre del canal (sin Qt) ------------------------------------

def test_message_round_trip_with_absolute_paths(tmp_path):
    message = encode_paths(["a.pdf", str(tmp_path / "canción & más.pdf")], cwd=str(tmp_path))
    assert message.endswith(b"\n")
    assert decode_paths(message.strip()) == [
        str(tmp_path / "a.pdf"), str(tmp_path / "canción & más.pdf")]


def test_empty_message_just_brings_the_window_to_front():
    assert decode_paths(encode_paths([]).strip()) == []


@pytest.mark.parametrize("data", [b"", b"hola", b"[1, 2]", b'{"open": "x"}',
                                  b'{"open": [1]}', b"\xff\xfe"])
def test_garbage_is_ignored(data):
    assert decode_paths(data) is None


def test_channel_depends_on_settings_dir():
    assert channel_name() == channel_name(None)
    assert channel_name("C:/pruebas") != channel_name()
    assert channel_name("C:/pruebas").startswith("AnotadorPDF-")


# ---- Con Qt -----------------------------------------------------------------

@pytest.fixture
def name():
    return f"AnotadorPDF-test-{uuid.uuid4().hex[:8]}"


def _wait_for(condition, qapp, seconds=5.0):
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        qapp.processEvents()
        time.sleep(0.01)
    return condition()


# La segunda copia corre en otro proceso, como en la realidad (Windows arranca
# otro .exe al hacer doble clic en un PDF).
SECOND_COPY = """
import sys
sys.path.insert(0, sys.argv[1])
from PySide6.QtCore import QCoreApplication
app = QCoreApplication([])
from anotador.ui.single_instance import SingleInstance
copy = SingleInstance(sys.argv[2], sys.argv[3])
print(copy.try_become_primary(), copy.send_to_primary(sys.argv[4:]))
"""


def test_second_copy_sends_files_to_the_first(qapp, tmp_path, name):
    from anotador.ui.single_instance import SingleInstance
    primary = SingleInstance(name, str(tmp_path))
    assert primary.try_become_primary()
    received = []
    primary.filesReceived.connect(received.append)

    root = str(Path(__file__).resolve().parent.parent)
    second = subprocess.Popen(
        [sys.executable, "-c", SECOND_COPY, root, name, str(tmp_path), "b.pdf"],
        cwd=tmp_path, stdout=subprocess.PIPE, text=True)
    # La principal necesita su bucle de eventos para contestar.
    assert _wait_for(lambda: second.poll() is not None, qapp, seconds=20)
    qapp.processEvents()
    # La segunda no consigue el bloqueo, y la principal ha recibido el archivo.
    assert second.stdout.read().split() == ["False", "True"]
    assert received == [[str(tmp_path / "b.pdf")]]
    primary.close()


def test_lock_is_free_after_the_first_copy_closes(qapp, tmp_path, name):
    from anotador.ui.single_instance import SingleInstance
    first = SingleInstance(name, str(tmp_path))
    assert first.try_become_primary()
    first.close()
    again = SingleInstance(name, str(tmp_path))
    assert again.try_become_primary()
    again.close()


def test_sending_without_primary_gives_up(qapp, tmp_path, name, monkeypatch):
    from anotador.ui import single_instance
    monkeypatch.setattr(single_instance, "CONNECT_TIMEOUT_S", 0.3)
    lonely = single_instance.SingleInstance(name, str(tmp_path))
    assert lonely.send_to_primary(["x.pdf"]) is False  # y la app abre su propia ventana


def test_window_opens_received_files_as_tabs(qapp, tmp_path, monkeypatch, make_pdf):
    monkeypatch.setenv("ANOTADOR_SETTINGS_DIR", str(tmp_path / "ajustes"))
    from anotador.ui.main_window import MainWindow
    win = MainWindow()
    win.show()
    paths = [str(make_pdf([(300, 400)], name=f"r{i}.pdf")) for i in range(2)]
    win.open_from_other_instance(paths)
    assert [os.path.normcase(str(d.path)) for d in win.documents] == [
        os.path.normcase(p) for p in paths]
    win.open_from_other_instance([])  # sin archivos: solo pasa al frente
    assert win.tab_bar.count() == 2
    win._closing_for_update = True
    win.close()
