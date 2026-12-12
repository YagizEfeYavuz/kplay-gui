"""mpv ve Discord ile konuşma: Linux'ta Unix soketi, Windows'ta adlandırılmış boru.

connect() her iki durumda da sendall / recv / close sunan bir nesne döndürür.
"""

import socket
import sys
import threading
import time


def connect(address, timeout=None):
    if sys.platform == "win32":
        return _Pipe(address, timeout)
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        conn.settimeout(timeout)
        conn.connect(address)
    except OSError:
        conn.close()
        raise
    return _Socket(conn)


class _Socket:
    def __init__(self, conn):
        self._conn = conn
        self.sendall = conn.sendall
        self.recv = conn.recv

    def close(self):
        try:
            self._conn.shutdown(socket.SHUT_RDWR)  # bekleyen recv uyansın
        except OSError:
            pass
        self._conn.close()


class _Pipe:
    """Örtüşmeli G/Ç: bir iş parçacığı okurken diğeri yazabilsin."""

    def __init__(self, address, timeout):
        import _winapi
        self._api = _winapi
        self._timeout = timeout
        self._closed = threading.Event()
        self._reading = threading.Lock()
        self._handle = _winapi.CreateFile(
            address, _winapi.GENERIC_READ | _winapi.GENERIC_WRITE, 0, _winapi.NULL,
            _winapi.OPEN_EXISTING, _winapi.FILE_FLAG_OVERLAPPED, _winapi.NULL)

    def _finish(self, overlapped):
        deadline = None if self._timeout is None else time.monotonic() + self._timeout
        while self._api.WaitForSingleObject(overlapped.event, 50) != self._api.WAIT_OBJECT_0:
            late = deadline is not None and time.monotonic() > deadline
            if late or self._closed.is_set():
                overlapped.cancel()
                overlapped.GetOverlappedResult(True)
                raise OSError("pipe timed out or closed")
        return overlapped.GetOverlappedResult(True)[0]

    def sendall(self, data):
        if self._closed.is_set():
            raise OSError("pipe is closed")
        while data:
            overlapped, _ = self._api.WriteFile(self._handle, data, overlapped=True)
            data = data[self._finish(overlapped):]

    def recv(self, size):
        with self._reading:
            if self._closed.is_set():
                return b""
            try:
                overlapped, _ = self._api.ReadFile(self._handle, size, overlapped=True)
                count = self._finish(overlapped)
            except BrokenPipeError:
                return b""
            return bytes(overlapped.getbuffer()) if count else b""

    def close(self):
        if self._closed.is_set():
            return
        self._closed.set()
        with self._reading:  # okuyan iş parçacığı vazgeçsin
            self._api.CloseHandle(self._handle)
