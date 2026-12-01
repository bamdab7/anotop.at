"""Una sola ventana: la primera copia de la app recibe los PDF que abren las demás.

La primera copia que arranca coge un archivo de bloqueo y escucha en un canal
local (``QLocalServer``). Las siguientes no pueden coger el bloqueo: mandan sus
archivos por el canal y se cierran. El bloqueo evita que, si se abren varios PDF
a la vez (Windows arranca una copia por archivo), salgan varias ventanas.
Si la copia principal se cerró de golpe, Qt ve que su proceso ya no existe y
el bloqueo queda libre.
"""

import os
import sys
import time

from PySide6.QtCore import QDir, QLockFile, QObject, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from anotador.core.single_instance import ACK, decode_paths, encode_paths

CONNECT_TIMEOUT_S = 5.0  # la copia principal puede estar aún arrancando
ACK_TIMEOUT_MS = 5000


def _allow_foreground() -> None:
    """Windows solo deja pasar al frente su ventana a quien el usuario acaba de abrir
    (esta copia). Le cedemos ese permiso a la principal."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
        except Exception:
            pass


class SingleInstance(QObject):
    filesReceived = Signal(list)  # rutas que ha pedido abrir otra copia (puede ir vacía)

    def __init__(self, name: str, lock_dir: str | None = None, parent=None):
        super().__init__(parent)
        self._name = name
        self._lock = QLockFile(os.path.join(lock_dir or QDir.tempPath(), f"{name}.lock"))
        self._lock.setStaleLockTime(0)  # no caduca por tiempo; sí si su proceso ya no existe
        self._server: QLocalServer | None = None
        self._buffers: dict[QLocalSocket, bytes] = {}

    def try_become_primary(self) -> bool:
        """True si esta es la primera copia (y se queda escuchando a las demás)."""
        if not self._lock.tryLock(0):
            return False
        QLocalServer.removeServer(self._name)  # restos de una copia que se cerró de golpe
        server = QLocalServer(self)
        server.setSocketOptions(QLocalServer.UserAccessOption)  # solo este usuario
        server.newConnection.connect(self._on_new_connection)
        if server.listen(self._name):
            self._server = server
        return True  # aunque no pueda escuchar, la ventana se abre igual

    def send_to_primary(self, paths) -> bool:
        """Manda los archivos a la copia principal. True si los ha recibido."""
        message = encode_paths(paths)
        socket = QLocalSocket()
        deadline = time.monotonic() + CONNECT_TIMEOUT_S
        while True:
            socket.connectToServer(self._name)
            if socket.waitForConnected(250):
                break
            if time.monotonic() > deadline:
                return False
            time.sleep(0.1)
        _allow_foreground()
        socket.write(message)
        if not socket.waitForBytesWritten(ACK_TIMEOUT_MS):
            return False
        answer = b""
        while ACK not in answer and socket.waitForReadyRead(ACK_TIMEOUT_MS):
            answer += bytes(socket.readAll())
        socket.disconnectFromServer()
        return ACK in answer

    def close(self) -> None:
        """Deja de escuchar y suelta el bloqueo (las conexiones abiertas se cortan)."""
        for socket in list(self._buffers):
            self._forget(socket)
            socket.abort()
        if self._server is not None:
            self._server.close()
            self._server.deleteLater()
            self._server = None
        self._lock.unlock()

    # ---- Copia principal ---------------------------------------------------

    def _on_new_connection(self) -> None:
        while self._server is not None and self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            self._buffers[socket] = b""
            socket.readyRead.connect(lambda s=socket: self._on_ready_read(s))
            # La conexión la cierra la otra copia cuando ha leído la respuesta (si la
            # cerrásemos aquí, la respuesta podría perderse por el camino).
            socket.disconnected.connect(lambda s=socket: self._forget(s))

    def _forget(self, socket: QLocalSocket) -> None:
        if self._buffers.pop(socket, None) is None:
            return  # ya olvidada
        socket.readyRead.disconnect()
        socket.disconnected.disconnect()
        socket.deleteLater()

    def _on_ready_read(self, socket: QLocalSocket) -> None:
        if socket not in self._buffers:
            return
        data = self._buffers[socket] + bytes(socket.readAll())
        if b"\n" not in data:
            self._buffers[socket] = data
            return
        self._buffers[socket] = b""
        paths = decode_paths(data.split(b"\n", 1)[0])
        if paths is None:  # no es de los nuestros
            self._forget(socket)
            socket.abort()
            return
        socket.write(ACK)
        socket.flush()
        # Se abren después de contestar: si sale un aviso («no se pudo abrir»), la
        # otra copia no se queda esperando.
        QTimer.singleShot(0, self, lambda p=paths: self.filesReceived.emit(p))
