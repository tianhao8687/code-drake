from __future__ import annotations

import hashlib
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket


class SingleInstance(QObject):
    message_received = Signal(str)

    def __init__(self, app_name: str) -> None:
        super().__init__()
        user_key = hashlib.sha256(str(Path.home()).encode("utf-8")).hexdigest()[:12]
        self.server_name = f"{app_name.replace(' ', '-')}-{user_key}"
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._accept_connections)
        self._connections: set[QLocalSocket] = set()

    def acquire(self) -> bool:
        probe = QLocalSocket()
        probe.connectToServer(self.server_name)
        if probe.waitForConnected(250):
            probe.write(b"SHOW")
            probe.waitForBytesWritten(250)
            probe.disconnectFromServer()
            return False
        probe.abort()

        # Remove only a stale endpoint. A live endpoint would have connected above.
        QLocalServer.removeServer(self.server_name)
        if not self.server.listen(self.server_name):
            raise RuntimeError(f"Unable to create single-instance endpoint: {self.server.errorString()}")
        return True

    def _accept_connections(self) -> None:
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            if socket is None:
                continue
            self._connections.add(socket)
            socket.readyRead.connect(lambda s=socket: self._read_socket(s))
            socket.disconnected.connect(lambda s=socket: self._discard_socket(s))
            if socket.bytesAvailable():
                self._read_socket(socket)

    def _read_socket(self, socket: QLocalSocket) -> None:
        message = bytes(socket.readAll()).decode("utf-8", errors="replace").strip()
        if message:
            self.message_received.emit(message)
        socket.disconnectFromServer()

    def _discard_socket(self, socket: QLocalSocket) -> None:
        self._connections.discard(socket)
        socket.deleteLater()
