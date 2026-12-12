import pytest

from kplay_gui.controller import Controller
from kplay_gui.queue import PlayQueue
from kplay_gui.search import mix_url, without_seed
from kplay_gui.store import Store
from kplay_gui.track import Track

from test_controller import FakeDiscord, FakePlayer, loaded, track


class Env:
    def __init__(self, path):
        self.path = path
        self.now = 1000.0
        self.related = {}
        self.jobs = []
        self.events = []
        self.start()

    def start(self):
        self.player = FakePlayer()
        self.c = Controller(
            self.player, Store(self.path), FakeDiscord(),
            background=lambda fn, *a: fn(*a), deliver=lambda fn, *a: fn(*a),
            fetch_thumb=lambda url: "", clock=lambda: self.now,
            fetch_related=lambda seed: self.related.get(seed.title, []),
            slow_background=lambda fn, *a: self.jobs.append((fn, a)))
        self.c.subscribe(lambda event, *args: self.events.append(event))

    def run_jobs(self):
        jobs, self.jobs = self.jobs, []
        for fn, args in jobs:
            fn(*args)


@pytest.fixture
def env(tmp_path):
    return Env(tmp_path / "lib.json")


def titles(c):
    return [t.title for t in c.queue.tracks]


# --- radyo ------------------------------------------------------------------

def test_radio_extends_the_queue_while_the_last_song_plays(env):
    env.related["1"] = [track("2"), track("3"), track("1")]
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.run_jobs()
    assert titles(env.c) == ["1", "2", "3"]
    env.c.on_end("eof")
    assert loaded(env.player) == ["1", "2"]


def test_radio_result_arriving_after_the_song_ended_starts_playing(env):
    env.related["1"] = [track("2")]
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.c.on_end("eof")
    assert env.c.loading and not env.c.playing
    env.run_jobs()
    assert loaded(env.player) == ["1", "2"]


def test_radio_result_for_a_replaced_queue_is_dropped(env):
    env.related["1"] = [track("x")]
    env.related["9"] = [track("y")]
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.c.play([track("9")])
    env.run_jobs()
    env.run_jobs()
    assert titles(env.c) == ["9", "y"]


def test_radio_off_stops_at_the_end_and_is_remembered(env):
    env.c.play([track("1")])
    env.c.on_end("eof")
    assert env.jobs == [] and not env.c.loading
    env.c.toggle_radio()
    env.start()
    assert env.c.radio is True


def test_radio_with_nothing_to_offer_stops_waiting(env):
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.c.on_end("eof")
    env.run_jobs()
    assert not env.c.loading and not env.c.playing
    assert env.jobs == []


def test_mix_list_drops_the_seed_song():
    assert mix_url("abc") == "https://www.youtube.com/watch?v=abc&list=RDabc"
    tracks = [Track(title="a", video_id="abc"), Track(title="b", video_id="d")]
    assert [t.title for t in without_seed(tracks, "abc")] == ["b"]


# --- kaldığı yerden devam ----------------------------------------------------

def test_restart_shows_the_last_song_and_resumes_at_its_position(env):
    env.c.play([track("1"), track("2")], 1)
    env.c.on_property("time-pos", 0.0)
    env.c.on_property("time-pos", 42.0)
    env.c.shutdown()
    env.start()
    assert env.c.current.title == "2" and not env.c.playing
    assert env.c.position == 42.0
    env.c.toggle_pause()
    assert loaded(env.player) == ["2"]
    env.c.on_property("time-pos", 0.0)
    assert ("seek", 42.0) in env.player.calls


def test_picking_another_song_forgets_the_saved_position(env):
    env.c.play([track("1")])
    env.c.on_property("time-pos", 30.0)
    env.c.shutdown()
    env.start()
    env.c.play([track("2")])
    env.c.on_property("time-pos", 0.0)
    assert not [c for c in env.player.calls if c[0] == "seek"]


def test_seeking_before_resuming_changes_the_start_point(env):
    env.c.play([track("1")])
    env.c.on_property("time-pos", 30.0)
    env.c.shutdown()
    env.start()
    env.c.seek(90)
    env.c.toggle_pause()
    env.c.on_property("time-pos", 0.0)
    assert ("seek", 90) in env.player.calls


# --- uyku zamanlayıcısı -----------------------------------------------------

def test_sleep_timer_pauses_when_time_is_up(env):
    env.c.play([track("1")])
    env.c.set_sleep(15)
    env.now += 14 * 60
    env.c.on_property("time-pos", 1.0)
    assert ("toggle_pause",) not in env.player.calls
    env.now += 2 * 60
    env.c.on_property("time-pos", 2.0)
    assert env.player.calls.count(("toggle_pause",)) == 1
    assert env.c.sleep is None


def test_sleep_after_this_song(env):
    env.c.play([track("1"), track("2")])
    env.c.set_sleep("track")
    env.c.on_end("eof")
    assert loaded(env.player) == ["1"]
    assert env.c.sleep is None and not env.c.playing


# --- sıradaki olarak çal ve kendi listelerim ---------------------------------

def test_play_next_inserts_after_the_current_song():
    q = PlayQueue()
    q.load([Track(title="1"), Track(title="3")], 0)
    q.insert_next(Track(title="2"))
    assert [t.title for t in q.tracks] == ["1", "2", "3"]
    q.set_shuffle(True)
    q.set_shuffle(False)
    assert [t.title for t in q.tracks] == ["1", "2", "3"]


def test_own_lists_are_saved_without_duplicate_songs(env):
    name = env.c.create_list("Yol")
    assert env.c.create_list("Yol") == "Yol 2"
    env.c.add_to_list(name, track("1"))
    env.c.add_to_list(name, track("1"))
    env.c.add_to_list(name, track("2"))
    env.c.remove_from_list(name, 0)
    env.c.delete_list("Yol 2")
    lists = Store(env.path).lists
    assert [(item["name"], [t.title for t in item["tracks"]]) for item in lists] == [("Yol", ["2"])]
    assert "library" in env.events


def test_blank_list_name_is_refused(env):
    assert env.c.create_list("   ") is None
    assert env.c.store.lists == []
