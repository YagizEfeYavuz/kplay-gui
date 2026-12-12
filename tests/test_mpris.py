"""Ayrı bir D-Bus üzerinde gerçek playerctl ile (kullanıcının oturumuna dokunmaz)."""

import os
import shutil
import subprocess
import time

import pytest
from gi.repository import Gio, GLib

from kplay_gui.controller import Controller
from kplay_gui.mpris import Mpris
from kplay_gui.store import Store
from kplay_gui.track import Track

from test_controller import FakeDiscord, FakePlayer

pytestmark = pytest.mark.skipif(
    not (shutil.which("playerctl") and shutil.which("dbus-daemon")),
    reason="playerctl ya da dbus-daemon yok")


def pump(seconds=0.1):
    context = GLib.MainContext.default()
    end = time.time() + seconds
    while time.time() < end:
        context.iteration(False)
        time.sleep(0.005)


@pytest.fixture
def env(tmp_path):
    daemon = subprocess.Popen(["dbus-daemon", "--session", "--nofork", "--print-address"],
                              stdout=subprocess.PIPE, text=True)
    address = daemon.stdout.readline().strip()
    connection = Gio.DBusConnection.new_for_address_sync(
        address, Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT
        | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    player = FakePlayer()
    c = Controller(player, Store(tmp_path / "lib.json"), FakeDiscord(),
                   background=lambda fn, *a: fn(*a), deliver=lambda fn, *a: fn(*a),
                   fetch_thumb=lambda url: "", clock=lambda: 1000.0)
    mpris = Mpris(c, connection, on_raise=lambda: None, on_quit=lambda: None)
    pump(0.3)

    def playerctl(*args):
        process = subprocess.Popen(
            ["playerctl", "--player=kplaymusic", *args], stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True,
            env={**os.environ, "DBUS_SESSION_BUS_ADDRESS": address})
        while process.poll() is None:
            pump(0.02)
        pump()
        return process.stdout.read().strip()

    yield c, player, playerctl
    mpris.close()
    connection.close_sync(None)
    daemon.kill()
    daemon.wait()


def start(c):
    c.play([Track(title="Kuzu Kuzu", artist="Tarkan", url="u/1", video_id="1",
                  duration=231, thumb_url="https://x/k.jpg"),
            Track(title="İkinci", url="u/2", video_id="2", thumb_url="t")], 0)
    c.on_property("time-pos", 12.0)


def test_shows_what_is_playing(env):
    c, _, playerctl = env
    assert playerctl("status") == "Stopped"
    start(c)
    assert playerctl("status") == "Playing"
    assert playerctl("metadata", "--format", "{{artist}} - {{title}}") == "Tarkan - Kuzu Kuzu"
    assert float(playerctl("position")) == pytest.approx(12.0, abs=0.5)  # playerctl konumu ileri tahmin eder


def test_media_keys_control_the_player(env):
    c, player, playerctl = env
    start(c)
    playerctl("play-pause")
    assert ("toggle_pause",) in player.calls
    playerctl("next")
    assert c.current.title == "İkinci"
    playerctl("previous")
    assert c.current.title == "Kuzu Kuzu"
    playerctl("volume", "0.5")
    assert c.volume == 50


def test_stop_stops_playback(env):
    c, player, playerctl = env
    start(c)
    playerctl("stop")
    assert ("stop",) in player.calls
    assert playerctl("status") == "Stopped"
