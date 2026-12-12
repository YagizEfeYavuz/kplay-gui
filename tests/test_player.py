"""Gerçek mpv ile, ses çıkışı kapalı (--ao=null) çalışır."""

import math
import os
import struct
import sys
import threading
import time
import wave

import pytest

from kplay_gui.player import Player


def make_tone(path, seconds):
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(8000)
        f.writeframes(b"".join(
            struct.pack("<h", int(3000 * math.sin(i / 3))) for i in range(int(8000 * seconds))))
    return str(path)


class Events:
    def __init__(self):
        self.props = {}
        self.ends = []
        self.checks = []
        self.ended = threading.Event()

    def on_property(self, name, value):
        self.props[name] = value

    def on_end(self, reason, still_current):
        self.ends.append(reason)
        self.checks.append(still_current)
        self.ended.set()


def wait_for(condition, timeout=5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if condition():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def setup(tmp_path):
    events = Events()
    address = (rf"\\.\pipe\kplay-test-{os.getpid()}-{tmp_path.name}"
               if sys.platform == "win32" else str(tmp_path / "mpv.sock"))
    player = Player(events.on_property, events.on_end,
                    sock_path=address, extra_args=["--ao=null"])
    yield player, events, tmp_path
    player.quit()


def test_reports_progress_and_end_of_track(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 0.6))
    assert wait_for(lambda: (events.props.get("duration") or 0) > 0.5)
    assert events.ended.wait(5)
    assert events.ends == ["eof"]


def test_pause_seek_and_volume_reach_mpv(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 20))
    assert wait_for(lambda: events.props.get("time-pos") is not None)
    player.toggle_pause()
    assert wait_for(lambda: events.props.get("pause") is True)
    player.seek(10)
    assert wait_for(lambda: (events.props.get("time-pos") or 0) > 9.5)
    player.set_volume(40)
    assert wait_for(lambda: events.props.get("volume") == 40)


def test_replacing_a_track_is_not_reported_as_end_and_unpauses(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 20))
    assert wait_for(lambda: events.props.get("time-pos") is not None)
    player.toggle_pause()
    assert wait_for(lambda: events.props.get("pause") is True)
    player.load(make_tone(tmp_path / "b.wav", 20))
    assert wait_for(lambda: events.props.get("pause") is False)
    time.sleep(0.3)
    assert events.ends == []


def test_unplayable_target_is_reported_as_error(setup):
    player, events, tmp_path = setup
    player.load(str(tmp_path / "yok.wav"))
    assert events.ended.wait(5)
    assert events.ends == ["error"]


def test_restarts_mpv_if_it_died(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 20))
    player.process.kill()
    assert events.ended.wait(5)
    events.ends.clear()
    events.ended.clear()
    player.load(make_tone(tmp_path / "b.wav", 0.4))
    assert events.ended.wait(5)
    assert events.ends == ["eof"]


def test_quit_stops_the_process(setup):
    player, _, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 20))
    process = player.process
    player.quit()
    assert process.poll() is not None
