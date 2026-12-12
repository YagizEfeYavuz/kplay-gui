import pytest

from kplay_gui.controller import Controller
from kplay_gui.store import Store
from kplay_gui.track import Track


class FakePlayer:
    """mpv yerine: yalnızca verilen komutları kaydeder."""

    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        return lambda *args: self.calls.append((name, *args))


class FakeDiscord:
    def __init__(self):
        self.activities = []

    def set_activity(self, track, start_time, is_paused):
        self.activities.append((track.title, start_time, is_paused))

    def close(self):
        self.activities.append("kapandı")


def track(name, thumb="t"):
    return Track(title=name, url=f"u/{name}", video_id=name, thumb_url=thumb)


@pytest.fixture
def env(tmp_path):
    player, discord, events = FakePlayer(), FakeDiscord(), []
    c = Controller(player, Store(tmp_path / "lib.json"), discord,
                   background=lambda fn, *a: fn(*a), deliver=lambda fn, *a: fn(*a),
                   fetch_thumb=lambda url: "kapak:" + url, clock=lambda: 1000.0)
    c.subscribe(lambda event, *args: events.append((event, *args)))
    return c, player, discord, events


def loaded(player):
    return [call[1].rsplit("=", 1)[1] for call in player.calls if call[0] == "load"]


def test_playing_a_list_starts_the_chosen_track_and_records_history(env):
    c, player, _, events = env
    c.play([track("1"), track("2")], 1)
    assert loaded(player) == ["2"]
    assert [t.title for t in c.store.history] == ["2"]
    assert ("track",) in events


def test_end_of_track_advances_then_stops_at_the_end(env):
    c, player, discord, _ = env
    c.play([track("1"), track("2")], 0)
    c.on_end("eof")
    c.on_end("eof")
    assert loaded(player) == ["1", "2"]
    assert c.playing is False
    assert discord.activities[-1] == "kapandı"


def test_toggle_after_queue_finished_replays_current(env):
    c, player, _, _ = env
    c.play([track("1")], 0)
    c.on_end("eof")
    c.toggle_pause()
    assert loaded(player) == ["1", "1"]


def test_gives_up_after_three_failures_in_a_row(env):
    c, player, _, events = env
    c.play([track(str(n)) for n in range(10)], 0)
    for _ in range(3):
        c.on_end("error")
    assert loaded(player) == ["0", "1", "2"]
    assert c.playing is False
    assert len([e for e in events if e[0] == "error"]) == 3


def test_discord_follows_audio_position_and_pause(env):
    c, _, discord, _ = env
    c.play([track("1")], 0)
    c.on_property("time-pos", 0.0)
    c.on_property("time-pos", 1.0 - 1.0)
    c.on_property("pause", True)
    assert discord.activities == [("1", 1000.0, False), ("1", 1000.0, True)]


def test_missing_cover_is_looked_up_once_the_track_starts(env):
    c, _, _, _ = env
    c.play([track("1", thumb="")], 0)
    assert c.current.thumb_url == "kapak:u/1"


def test_favoriting_notifies_library_change(env):
    c, _, _, events = env
    c.toggle_favorite(track("1"))
    assert c.store.is_favorite(track("1"))
    assert ("library",) in events


def test_queueing_onto_empty_player_starts_playing(env):
    c, player, _, _ = env
    c.enqueue(track("1"))
    c.enqueue(track("2"))
    assert loaded(player) == ["1"]
    assert [t.title for t in c.queue.tracks] == ["1", "2"]


def test_mpv_start_failure_is_reported_not_raised(env):
    c, player, _, events = env

    def boom(target):
        raise OSError("mpv başlatılamadı")

    player.load = boom
    c.play([track("1")], 0)
    assert c.playing is False
    assert ("error", "mpv başlatılamadı") in events


def test_loading_until_first_audio(env):
    c, _, _, _ = env
    c.play([track("1")], 0)
    assert c.loading is True
    c.on_property("time-pos", 0.0)
    assert c.loading is False


def test_volume_shuffle_and_repeat_are_restored(env, tmp_path):
    c, _, _, _ = env
    c.set_volume(30)
    c.toggle_shuffle()
    c.cycle_repeat()
    c.shutdown()
    again = Controller(FakePlayer(), Store(tmp_path / "lib.json"), FakeDiscord(),
                       background=None, deliver=None, fetch_thumb=None)
    assert (again.volume, again.queue.shuffle, again.queue.repeat) == (30, True, "all")
    assert again.player.calls == [("set_volume", 30)]


def test_repeat_one_replays_finished_track(env):
    c, player, _, _ = env
    c.play([track("1"), track("2")], 0)
    c.cycle_repeat()
    c.cycle_repeat()
    c.on_end("eof")
    assert loaded(player) == ["1", "1"]


def test_failed_track_is_not_repeated(env):
    c, player, _, _ = env
    c.play([track("1"), track("2")], 0)
    c.cycle_repeat()
    c.cycle_repeat()
    c.on_end("error")
    assert loaded(player) == ["1", "2"]


def test_clearing_queue_keeps_only_the_playing_track(env):
    c, _, _, _ = env
    c.play([track("1"), track("2"), track("3")], 1)
    c.clear_queue()
    assert [t.title for t in c.queue.tracks] == ["2"]
