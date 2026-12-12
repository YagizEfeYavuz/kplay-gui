import json

from kplay_gui.search import parse_search_output


def entry(**kw):
    base = {"id": "abc", "title": "Kuzu Kuzu", "channel": "Tarkan - Topic", "duration": 231.0}
    return json.dumps({**base, **kw})


def test_result_becomes_playable_track_with_cover_and_share_link():
    [t] = parse_search_output(entry())
    assert (t.title, t.artist, t.duration, t.video_id) == ("Kuzu Kuzu", "Tarkan", 231.0, "abc")
    assert t.thumb_url == "https://i.ytimg.com/vi/abc/mqdefault.jpg"
    assert t.url == "https://open.spotify.com/search/Tarkan%20Kuzu%20Kuzu"


def test_artist_is_taken_from_title_when_it_has_a_dash():
    [t] = parse_search_output(entry(title="Tarkan - Kuzu Kuzu", channel="Kanal"))
    assert (t.artist, t.title) == ("Tarkan", "Kuzu Kuzu")


def test_broken_lines_and_entries_without_id_are_skipped():
    out = "\n".join(["uyarı: bir şey", entry(id=None), entry(duration=None)])
    [t] = parse_search_output(out)
    assert t.duration == 0.0
