import random

from kplay_gui.queue import PlayQueue
from kplay_gui.search import clean_title
from kplay_gui.store import Store
from kplay_gui.track import Track


def tracks(n):
    return [Track(title=str(i), url=f"u/{i}") for i in range(n)]


def titles(queue):
    return [t.title for t in queue.tracks]


def test_repeat_all_wraps_to_start():
    q = PlayQueue()
    q.load(tracks(2), 1)
    q.repeat = "all"
    assert q.next().title == "0"


def test_repeat_one_only_applies_when_track_ends_by_itself():
    q = PlayQueue()
    q.load(tracks(2), 0)
    q.repeat = "one"
    assert q.next(auto=True).title == "0"
    assert q.next().title == "1"


def test_shuffle_keeps_current_and_can_be_undone():
    q = PlayQueue(rng=random.Random(1))
    q.load(tracks(8), 2)
    q.set_shuffle(True)
    assert q.current.title == "2"
    assert titles(q)[:3] == ["0", "1", "2"]
    assert titles(q)[3:] != ["3", "4", "5", "6", "7"]
    q.add(Track(title="8"))
    q.set_shuffle(False)
    assert titles(q) == [str(i) for i in range(9)]
    assert q.current.title == "2"


def test_loading_while_shuffled_starts_with_chosen_track():
    q = PlayQueue(rng=random.Random(1))
    q.set_shuffle(True)
    q.load(tracks(6), 3)
    assert (q.index, q.current.title) == (0, "3")
    assert sorted(titles(q)) == [str(i) for i in range(6)]


def test_remove_keeps_current_and_refuses_the_playing_track():
    q = PlayQueue()
    q.load(tracks(3), 1)
    assert q.remove(1) is False
    assert q.remove(0) is True
    assert q.current.title == "1" and titles(q) == ["1", "2"]


def test_settings_persist(tmp_path):
    path = tmp_path / "lib.json"
    Store(path).set_setting("volume", 40)
    assert Store(path).settings == {"volume": 40}


def test_video_noise_is_removed_from_titles():
    assert clean_title("Kuzu Kuzu (Official Music Video)") == "Kuzu Kuzu"
    assert clean_title("Song [Official Audio] (Lyrics)") == "Song"
    assert clean_title("Kuzu Kuzu (Resmi Video Klip)") == "Kuzu Kuzu"
    assert clean_title("Kuzu Kuzu (Acoustic)") == "Kuzu Kuzu (Acoustic)"
    assert clean_title("(Official Video)") == "(Official Video)"


def test_versions_with_the_same_name_stay_separate(tmp_path):
    share = "https://open.spotify.com/search/Tarkan%20Kuzu%20Kuzu"
    first = Track(title="Kuzu Kuzu", url=share, video_id="a")
    second = Track(title="Kuzu Kuzu", url=share, video_id="b")
    store = Store(tmp_path / "lib.json")
    store.toggle_favorite(first)
    store.add_history(first)
    store.add_history(second)
    assert not store.is_favorite(second)
    assert [t.video_id for t in store.history] == ["b", "a"]
