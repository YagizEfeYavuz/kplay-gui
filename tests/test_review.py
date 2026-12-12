"""Kod incelemesinde bulunan hatalar."""

import json
import os
import sys
import threading
import time

import pytest

from kplay_gui import search, system
from kplay_gui.queue import PlayQueue
from kplay_gui.store import Store
from kplay_gui.track import Track

from test_controller import env, loaded, track  # noqa: F401 (env bir fixture)
from test_player import make_tone, setup, wait_for  # noqa: F401 (setup bir fixture)


def test_dead_mpv_is_reported(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 20))
    assert wait_for(lambda: events.props.get("time-pos") is not None)
    player.process.kill()
    assert events.ended.wait(5)
    assert events.ends == ["error"]


def test_quitting_is_not_reported_as_a_crash(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 20))
    player.quit()
    time.sleep(0.3)
    assert events.ends == []


def test_end_of_a_replaced_track_is_no_longer_current(setup):
    player, events, tmp_path = setup
    player.load(make_tone(tmp_path / "a.wav", 0.4))
    assert events.ended.wait(5)
    still_current = events.checks[-1]
    assert still_current()
    player.load(make_tone(tmp_path / "b.wav", 20))
    assert not still_current()


def test_failed_start_does_not_leave_mpv_behind(setup):
    player, _, tmp_path = setup
    player.sock_path = str(tmp_path / "olmayan-klasor" / "x.sock")
    player.start_timeout = 0.5
    if sys.platform == "win32":
        pytest.skip("boru adları klasöre bağlı değil")
    with pytest.raises(OSError):
        player.load(make_tone(tmp_path / "a.wav", 5))
    assert player.process.poll() is not None


def test_mpv_can_be_started_ahead_of_time(setup):
    player, events, _ = setup
    player.warm_up()
    first = player.process
    assert first.poll() is None
    player.warm_up()
    assert player.process is first and events.ends == []


def test_end_event_after_stop_is_ignored(env):
    c, player, _, _ = env
    c.play([track("1"), track("2")], 0)
    c.stop()
    c.on_end("eof")
    assert loaded(player) == ["1"] and not c.playing


def test_end_event_of_the_previous_song_is_ignored(env):
    c, player, _, _ = env
    c.play([track("1"), track("2")], 0)
    c.on_end("eof", lambda: False)
    assert loaded(player) == ["1"]


@pytest.mark.parametrize("action", ["next", "prev", "enqueue"])
def test_manual_choice_resets_the_failure_count(env, action):
    c, player, _, _ = env
    c.play([track(str(n)) for n in range(9)], 3)
    c.on_end("error")
    c.on_end("error")
    if action == "enqueue":
        c.queue.load([])
        c.enqueue(track("x"))
        c.enqueue(track("y"))
    else:
        getattr(c, action)()
    c.on_end("error")
    assert c.playing


def test_volume_echo_from_mpv_does_not_move_the_slider_back(env):
    c, _, _, _ = env
    c.play([track("1")])
    c.set_volume(30)
    c.on_property("volume", 85)
    assert c.volume == 30


def test_same_song_added_twice_keeps_its_place_after_shuffle():
    song = Track(title="A", url="a")
    q = PlayQueue()
    q.load([Track(title="0")], 0)
    for t in (song, Track(title="B"), Track(title="C"), song):
        q.add(t)
    q.jump(4)
    q.set_shuffle(True)
    q.set_shuffle(False)
    assert q.index == 4


def test_one_bad_entry_does_not_hide_the_library(tmp_path):
    path = tmp_path / "lib.json"
    good = Track(title="iyi", url="u").to_dict()
    path.write_text(json.dumps({
        "favorites": [{"artist": "başlıksız"}, good],
        "history": [good, 5],
        "playlists": [{"name": "urlsiz"}, {"name": "n", "url": "u"}],
        "lists": [{"tracks": []}, {"name": "L", "tracks": [good, None]}],
    }), encoding="utf-8")
    store = Store(path)
    assert [t.title for t in store.favorites] == ["iyi"]
    assert [t.title for t in store.history] == ["iyi"]
    assert store.playlists == [{"name": "n", "url": "u"}]
    assert [(i["name"], len(i["tracks"])) for i in store.lists] == [("L", 1)]
    assert list(tmp_path.glob("*.bak")), "özgün dosya kopyalanmalı"


def test_older_backups_are_not_overwritten(tmp_path):
    path = tmp_path / "lib.json"
    for content in ("{bir", "{iki"):
        path.write_text(content, encoding="utf-8")
        Store(path)
    assert sorted(p.read_text() for p in tmp_path.glob("*.bak")) == ["{bir", "{iki"]


@pytest.mark.skipif(os.name == "nt", reason="sahte yt-dlp bir kabuk betiği")
def test_running_search_can_be_cancelled(tmp_path, monkeypatch):
    fake = tmp_path / "yt-dlp"
    fake.write_text("#!/bin/sh\nexec sleep 20\n")
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    errors = []

    def work():
        try:
            search.search("x")
        except search.SearchError as e:
            errors.append(e)

    thread = threading.Thread(target=work)
    thread.start()
    time.sleep(0.3)
    search.cancel_running()
    thread.join(3)
    assert not thread.is_alive() and errors


def test_windows_pipe_name_is_per_process():
    assert system.mpv_address({}, windows=True, pid=7) == r"\\.\pipe\kplay-gui-mpv-7"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows adlandırılmış mutex")
def test_second_instance_is_detected():
    name = f"kplay-test-{os.getpid()}"
    assert system.claim_instance(name) is True
    assert system.claim_instance(name) is False
