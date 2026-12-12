import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("GdkPixbuf", "2.0")

from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import search, system  # noqa: E402
from .controller import Controller  # noqa: E402
from .discord import DiscordRPC  # noqa: E402
from .player import Player  # noqa: E402
from .spotify import get_spotify_oembed_thumb  # noqa: E402
from .store import Store  # noqa: E402
from .ui import images  # noqa: E402
from .ui.window import MusicWindow  # noqa: E402

APP_ID = "local.kplay.Music"


def deliver(fn, *args):
    """İş parçacığından ana döngüye geçiş."""
    def once():
        fn(*args)
        return GLib.SOURCE_REMOVE
    GLib.idle_add(once)


class MusicApp(Adw.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID,
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None
        self.controller = None
        self.mpris = None
        # Discord ve kapak işleri sırayla; aramalar ayrı havuzda
        self._ordered = ThreadPoolExecutor(max_workers=1)
        self._tasks = ThreadPoolExecutor(max_workers=2)
        self._radio = ThreadPoolExecutor(max_workers=1)  # aramalar radyoyu bekletmesin

    def run_task(self, work, done):
        """work() arka planda çalışır; done(sonuç, hata) ana döngüde."""
        def job():
            try:
                result, error = work(), None
            except Exception as e:  # hata arayüzde gösterilir
                result, error = None, e
            deliver(done, result, error)
        self._tasks.submit(job)

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        css = Gtk.CssProvider()
        css.load_from_path(str(Path(__file__).parent / "ui" / "style.css"))
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        player = Player(
            on_property=lambda n, v: deliver(self.controller.on_property, n, v),
            on_end=lambda reason, current: deliver(self.controller.on_end, reason, current))
        self.controller = self.make_controller(player)
        self._tasks.submit(player.warm_up)
        GLib.timeout_add_seconds(5, self._tick)  # uyku zamanlayıcısı
        if system.IS_WINDOWS:
            return  # MPRIS ve Unix sinyalleri Windows'ta yok
        from .mpris import Mpris
        connection = self.get_dbus_connection()
        if connection:
            self.mpris = Mpris(self.controller, connection,
                               on_raise=self.activate, on_quit=self.quit)
        for number in (2, 15):  # SIGINT, SIGTERM: mpv arkada kalmasın
            GLib.unix_signal_add(GLib.PRIORITY_HIGH, number, self._on_signal)

    def _tick(self):
        self.controller.tick()
        return GLib.SOURCE_CONTINUE

    def make_controller(self, player):
        return Controller(
            player, Store(), DiscordRPC(),
            background=self._ordered.submit, deliver=deliver,
            fetch_thumb=get_spotify_oembed_thumb,
            fetch_related=search.related, slow_background=self._radio.submit)

    def _on_signal(self):
        self.quit()
        return GLib.SOURCE_REMOVE

    def do_command_line(self, command_line):
        self.activate()
        query = " ".join(command_line.get_arguments()[1:]).strip()
        if query:
            self.window.show_search()
            self.window.search.run(query, autoplay=True)
        return 0

    def do_activate(self):
        if not self.window:
            self.window = MusicWindow(self, self.controller, self.run_task)
        self.window.present()

    def do_shutdown(self):
        if self.mpris:
            self.mpris.close()
        if self.window:
            self.window.close_visualizer()
        if self.controller:
            self.controller.shutdown()
        self._ordered.shutdown(wait=True)
        self._tasks.shutdown(wait=False, cancel_futures=True)
        self._radio.shutdown(wait=False, cancel_futures=True)
        images.shutdown()
        search.cancel_running()
        Adw.Application.do_shutdown(self)


def bundle_roots():
    """Paketlenmiş kurulumlarda araçların arandığı klasörler."""
    package = Path(__file__).resolve().parent
    frozen = getattr(sys, "_MEIPASS", None)
    return [package.parent, *([Path(frozen)] if frozen else [])]


def main():
    system.add_bundled_tools(bundle_roots())
    frozen = getattr(sys, "_MEIPASS", None)
    if frozen:
        system.use_certificates(frozen)
        # Paketteki yt-dlp de PyInstaller ile paketli: temiz bir ortamla başlasın
        os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    if len(sys.argv) == 3 and sys.argv[1] == "--selftest":
        from .selftest import run
        return run(sys.argv[2])
    if system.IS_WINDOWS and not system.claim_instance("kplay-Music"):
        system.focus_window("Music")
        return 0
    code = MusicApp().run(sys.argv)
    # Her şey do_shutdown'da kaydedildi; süren kapak indirmeleri süreci bekletmesin
    sys.stdout.flush()
    os._exit(code)


if __name__ == "__main__":
    sys.exit(main())
