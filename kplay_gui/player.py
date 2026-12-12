"""Açık kalan tek bir mpv süreci; JSON IPC soketi üzerinden yönetilir."""

import json
import os
import subprocess
import threading
import time

from . import ipc, system

from .i18n import tr

OBSERVED = ("time-pos", "duration", "pause", "volume")


class Player:
    """on_property ve on_end geri çağrıları okuyucu iş parçacığından gelir.

    on_end(reason, still_current): still_current() yanlışsa bu arada başka bir
    parça yüklenmiş ya da durdurulmuştur; olay artık geçersizdir.
    """

    def __init__(self, on_property, on_end, sock_path=None, extra_args=()):
        self.on_property = on_property
        self.on_end = on_end
        self.sock_path = sock_path or system.mpv_address()
        self.extra_args = list(extra_args)
        self.volume = 85
        self.start_timeout = 5
        self.serial = 0  # her yükleme / durdurmada artar
        self.process = None
        self._loaded = False
        self._closed = False
        self._last_started = 0  # mpv'nin son başlattığı giriş numarası
        self._floor = 0  # bu numara ve öncesi eski parçalara ait
        self._sock = None
        self._lock = threading.RLock()

    def _connect(self):
        try:
            return ipc.connect(self.sock_path)
        except OSError:
            return None

    def _remove_socket_file(self):
        if not system.IS_WINDOWS and os.path.exists(self.sock_path):
            os.remove(self.sock_path)

    def _quit_stale(self):
        """Önceki oturum çöktüyse arkada çalmaya devam eden mpv'yi kapat."""
        sock = self._connect()
        if sock:
            try:
                sock.sendall(b'{"command": ["quit"]}\n')
                time.sleep(0.2)
            except OSError:
                pass
            sock.close()
        self._remove_socket_file()

    def _running(self):
        return bool(self.process and self.process.poll() is None and self._sock)

    def _reap(self):
        if self.process and self.process.poll() is None:
            self.process.kill()
            self.process.wait()

    def _start(self):
        self._close_socket()
        self._reap()
        self._quit_stale()
        self._loaded = False
        self._last_started = self._floor = 0
        self.process = subprocess.Popen(
            ["mpv", "--no-video", "--idle=yes", "--really-quiet", "--no-terminal",
             f"--volume={self.volume}", f"--input-ipc-server={self.sock_path}",
             *self.extra_args],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=system.NO_WINDOW)
        deadline = time.time() + self.start_timeout
        while time.time() < deadline and self.process.poll() is None:
            self._sock = self._connect()
            if self._sock:
                break
            time.sleep(0.05)
        if not self._sock:
            self._reap()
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
                chunk = b""
            if not chunk:
                self._lost(sock)
                return
            *lines, buffer = (buffer + chunk).split(b"\n")
            for line in lines:
                if sock is self._sock:
                    self._handle(line)

    def _lost(self, sock):
        """Bağlantı bizim kapatmamız dışında koptuysa mpv çökmüştür."""
        with self._lock:
            if sock is not self._sock:
                return
            loaded, self._loaded = self._loaded, False
            self._close_socket()
        if loaded:
            self._report("error")

    def _report(self, reason):
        serial = self.serial
        self.on_end(reason, lambda: serial == self.serial)

    def _handle(self, line):
        try:
            message = json.loads(line)
        except ValueError:
            return
        event = message.get("event")
        if event == "property-change":
            self.on_property(message.get("name"), message.get("data"))
        elif event == "start-file":
            self._last_started = message.get("playlist_entry_id", self._last_started)
        elif event == "end-file" and message.get("reason") in ("eof", "error"):
            entry = message.get("playlist_entry_id")
            if entry is not None and entry <= self._floor:
                return
            self._loaded = False
            self._report(message["reason"])

    def _command(self, *args):
        with self._lock:
            if not self._sock:
                return
            try:
                self._sock.sendall(json.dumps({"command": list(args)}).encode() + b"\n")
            except OSError:
                pass  # okuyucu kopmayı görüp bildirir

    def _close_socket(self):
        if self._sock:
            sock, self._sock = self._sock, None
            sock.close()

    def warm_up(self):
        """mpv'yi ilk şarkıdan önce, arka planda başlat: pencere beklemesin."""
        with self._lock:
            if self._closed or self._running():
                return
            try:
                self._start()
            except OSError:
                pass  # ilk çalmada yeniden denenir ve hata gösterilir

    def load(self, target):
        with self._lock:
            if not self._running():
                self._start()
            self.serial += 1
            self._floor = self._last_started
            self._loaded = True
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
        with self._lock:
            self.serial += 1
            self._loaded = False
            self._command("stop")

    def quit(self):
        with self._lock:
            self._closed = True
            self._loaded = False
            self._command("quit")
            self._close_socket()
            if self.process:
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    self.process.kill()
                    self.process.wait()
            self._remove_socket_file()
