"""Paketlerin açılış denetimi: `--selftest <klasör>`.

Pencereyi açar, üretilen kısa bir sesi mpv ile çalar (ses kartı kullanmadan),
yt-dlp'yi çalıştırır, HTTPS sertifikalarını sınar, pencerenin görüntüsünü ve
sonucu klasöre yazar. Discord ve kullanıcının kitaplığı kullanılmaz.
"""

import math
import os
import struct
import subprocess
import traceback
import urllib.request
import wave
from pathlib import Path

from gi.repository import Gdk, GLib, Gtk

from . import system
from .controller import Controller
from .store import Store
from .track import Track
from .ui.window import MusicWindow


ICONS = (
    "audio-volume-high-symbolic",
    "audio-x-generic-symbolic",
    "document-open-recent-symbolic",
    "folder-music-symbolic",
    "go-previous-symbolic",
    "list-add-symbolic",
    "list-remove-symbolic",
    "media-playback-pause-symbolic",
    "media-playback-start-symbolic",
    "media-playlist-repeat-song-symbolic",
    "media-playlist-repeat-symbolic",
    "media-playlist-shuffle-symbolic",
    "media-skip-backward-symbolic",
    "media-skip-forward-symbolic",
    "non-starred-symbolic",
    "object-select-symbolic",
    "starred-symbolic",
    "system-search-symbolic",
    "user-trash-symbolic",
    "view-list-symbolic",
    "view-more-symbolic",
    "weather-clear-night-symbolic",
)


class _NoDiscord:
    def set_activity(self, *args):
        pass

    def close(self):
        pass


def _tone(path, seconds=20, rate=8000):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes(b"".join(
            struct.pack("<h", int(3000 * math.sin(i / 3))) for i in range(rate * seconds)))


class _LocalTrack(Track):
    @property
    def play_target(self):
        return self.search_query


def _screenshot(window, path):
    snapshot = Gtk.Snapshot()
    Gtk.WidgetPaintable.new(window).snapshot(snapshot, window.get_width(), window.get_height())
    node = snapshot.to_node()
    if node:
        window.get_native().get_renderer().render_texture(node, None).save_to_png(str(path))


def run(folder):
    from .__main__ import MusicApp, deliver

    folder = Path(folder).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    report = []
    result = {"code": 1}

    class TestApp(MusicApp):
        def make_controller(self, player):
            # Kullanıcının kitaplığı hiç açılmaz; ses kartı yerine --ao=null
            player.extra_args = ["--ao=null"]
            # Açık bir Music'in mpv'sine dokunma
            player.sock_path = (rf"\\.\pipe\kplay-selftest-{os.getpid()}"
                                if system.IS_WINDOWS else str(folder / "mpv.sock"))
            return Controller(
                player, Store(folder / "library.json"), _NoDiscord(),
                background=self._ordered.submit, deliver=deliver,
                fetch_thumb=lambda url: "")

        def do_command_line(self, command_line):
            self.window = MusicWindow(self, self.controller, self.run_task)
            self.window.present()
            self.controller.subscribe(
                lambda event, *args: event == "error" and report.append(f"error: {args[0]}"))
            tone = folder / "tone.wav"
            _tone(tone)
            self.controller.play(
                [_LocalTrack(title="Self test", artist="Music", search_query=str(tone))])
            GLib.timeout_add(6000, self._check)
            return 0

        def _check(self):
            try:
                _screenshot(self.window, folder / "window.png")
                position = self.controller.position
                report.append(f"window {self.window.get_width()}x{self.window.get_height()}")
                theme = Gtk.IconTheme.get_for_display(Gdk.Display.get_default())
                missing = [name for name in ICONS if not theme.has_icon(name)]
                report.append(f"missing icons: {missing}")
                report.append(f"mpv position {position:.1f}")
                mpv = subprocess.run(
                    ["mpv", "--version"], capture_output=True, encoding="utf-8",
                    errors="replace", timeout=60, creationflags=system.NO_WINDOW)
                report.append(f"mpv exit {mpv.returncode}: {mpv.stdout.splitlines()[:1]}")
                version = subprocess.run(
                    ["yt-dlp", "--version"], capture_output=True, encoding="utf-8",
                    timeout=60, creationflags=system.NO_WINDOW).stdout.strip()
                report.append(f"yt-dlp {version}")
                with urllib.request.urlopen("https://github.com", timeout=20) as response:
                    report.append(f"https {response.status}")
                if position > 1 and version and not missing:
                    result["code"] = 0
            except Exception:
                report.append(traceback.format_exc())
            self.quit()
            return False

    app = TestApp()
    app.set_application_id("local.kplay.MusicSelfTest")
    app.run(["selftest"])
    report.append("OK" if result["code"] == 0 else "FAILED")
    (folder / "selftest.txt").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    return result["code"]
