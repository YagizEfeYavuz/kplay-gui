"""Açık kalan tek bir mpv süreci; JSON IPC soketi üzerinden yönetilir."""

import json
import os
import socket
import subprocess
import tempfile
import threading
import time

from .i18n import tr

OBSERVED = ("time-pos", "duration", "pause", "volume")


def default_sock_path():
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return os.path.join(base, "kplay-gui-mpv.sock")


class Player:
    """on_property ve on_end geri çağrıları okuyucu iş parçacığından gelir."""

    def __init__(self, on_property, on_end, sock_path=None, extra_args=()):
        self.on_property = on_property
        self.on_end = on_end
        self.sock_path = sock_path or default_sock_path()
        self.extra_args = list(extra_args)
        self.volume = 85
        self.process = None
        self._sock = None
        self._lock = threading.RLock()

    def _connect(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            sock.connect(self.sock_path)
        except OSError:
            sock.close()
            return None
        return sock

    def _quit_stale(self):
        """Önceki oturum çöktüyse arkada çalmaya devam eden mpv'yi kapat."""
        sock = self._connect() if os.path.exists(self.sock_path) else None
        if sock:
            with sock:
                sock.sendall(b'{"command": ["quit"]}\n')
        if os.path.exists(self.sock_path):
            os.remove(self.sock_path)

    def _start(self):
        self._close_socket()
        self._quit_stale()
        self.process = subprocess.Popen(
            ["mpv", "--no-video", "--idle=yes", "--really-quiet", "--no-terminal",
             f"--volume={self.volume}", f"--input-ipc-server={self.sock_path}",
             *self.extra_args],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 5
        while time.time() < deadline and self.process.poll() is None:
            self._sock = self._connect()
            if self._sock:
                break
            time.sleep(0.05)
        if not self._sock:
            raise OSError(tr("Could not start mpv"))
        threading.Thread(target=self._read, args=(self._sock,), daemon=True).start()
        for i, name in enumerate(OBSERVED, 1):
            self._command("observe_property", i, name)

    def _read(self, sock):
        buffer = b""
        while True:
            try:
                chunk = sock.recv(4096)
            except OSError:
                return
            if not chunk:
                return
            *lines, buffer = (buffer + chunk).split(b"\n")
            for line in lines:
                if sock is self._sock:
                    self._handle(line)

    def _handle(self, line):
        try:
            message = json.loads(line)
        except ValueError:
            return
        event = message.get("event")
        if event == "property-change":
            self.on_property(message.get("name"), message.get("data"))
        elif event == "end-file" and message.get("reason") in ("eof", "error"):
            self.on_end(message["reason"])

    def _command(self, *args):
        with self._lock:
            if not self._sock:
                return
            try:
                self._sock.sendall(json.dumps({"command": list(args)}).encode() + b"\n")
            except OSError:
                self._close_socket()

    def _close_socket(self):
        if self._sock:
            try:
                self._sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._sock.close()
            self._sock = None

    def load(self, target):
        with self._lock:
            if not self.process or self.process.poll() is not None or not self._sock:
                self._start()
            self._command("set_property", "pause", False)
            self._command("loadfile", target, "replace")

    def toggle_pause(self):
        self._command("cycle", "pause")

    def seek(self, seconds):
        self._command("seek", seconds, "absolute")

    def set_volume(self, volume):
        self.volume = int(volume)
        self._command("set_property", "volume", self.volume)

    def stop(self):
        self._command("stop")

    def quit(self):
        with self._lock:
            self._command("quit")
            self._close_socket()
            if self.process:
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            if os.path.exists(self.sock_path):
                os.remove(self.sock_path)
