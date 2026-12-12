"""CAVA'yı ham ASCII çıktıyla çalıştırır ve kareleri okur."""

import os
import subprocess
import tempfile
import threading

MAX_RANGE = 1000
BARS = 48

CONFIG = f"""
[general]
bars = {BARS}
framerate = 30

[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = {MAX_RANGE}
bar_delimiter = 59
"""


def parse_frame(line):
    try:
        values = [int(v) for v in line.strip().split(";") if v]
    except ValueError:
        return None
    return [min(v / MAX_RANGE, 1.0) for v in values] or None


def _write_config():
    base = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    path = os.path.join(base, "kplay-gui-cava.conf")
    with open(path, "w", encoding="utf-8") as f:
        f.write(CONFIG)
    return path


class CavaReader:
    """on_frame okuyucu iş parçacığından çağrılır."""

    def __init__(self, on_frame, command=None, restart_delay=2.0):
        self.on_frame = on_frame
        self.command = command
        self.restart_delay = restart_delay
        self._process = None
        self._stop = None

    def start(self):
        if self._stop:
            return
        self._stop = threading.Event()
        threading.Thread(target=self._run, args=(self._stop,), daemon=True).start()

    def stop(self):
        if not self._stop:
            return
        self._stop.set()
        self._stop = None
        if self._process:
            self._process.terminate()

    def _run(self, stop):
        command = self.command or ["cava", "-p", _write_config()]
        while not stop.is_set():
            try:
                process = subprocess.Popen(command, stdin=subprocess.DEVNULL,
                                           stdout=subprocess.PIPE,
                                           stderr=subprocess.DEVNULL, text=True)
            except OSError:
                return  # cava kurulu değil: görselleştirici boş kalır
            self._process = process
            if stop.is_set():
                process.terminate()
            with process:
                for line in process.stdout:
                    if stop.is_set():
                        break
                    frame = parse_frame(line)
                    if frame:
                        self.on_frame(frame)
                process.terminate()
            # Terminaldeki `music` "killall cava" yaptığı için yeniden başlat
            stop.wait(self.restart_delay)
