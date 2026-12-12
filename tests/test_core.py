import json
import os
import re
import socket
import struct
import sys
from pathlib import Path
import threading

import pytest

from kplay_gui import ipc
from kplay_gui.discord import DiscordRPC
from kplay_gui.queue import PlayQueue
from kplay_gui.spotify import parse_embed, parse_link
from kplay_gui.store import Store
from kplay_gui.track import Track


def track(name, video_id=""):
    return Track(title=name, artist="A", url=f"https://x/{name}",
                 search_query=f"A - {name}", video_id=video_id)


# --- Track -----------------------------------------------------------------

def test_track_with_video_id_plays_that_video():
    assert track("s", "abc").play_target == "https://www.youtube.com/watch?v=abc"


def test_track_without_video_id_plays_first_youtube_hit():
    assert track("s").play_target == "ytdl://ytsearch1:A - s"


def test_track_survives_dict_roundtrip_and_ignores_unknown_keys():
    data = track("s", "abc").to_dict()
    data["gelecekteki_alan"] = 1
    assert Track.from_dict(data) == track("s", "abc")


# --- Queue -----------------------------------------------------------------

def test_queue_walks_forward_and_stops_at_end():
    q = PlayQueue()
    q.load([track("1"), track("2")], start=0)
    assert q.current.title == "1"
    assert q.next().title == "2"
    assert q.next() is None
    assert q.current.title == "2"


def test_queue_prev_stays_on_first_track():
    q = PlayQueue()
    q.load([track("1"), track("2")], start=1)
    assert q.prev().title == "1"
    assert q.prev().title == "1"


def test_empty_queue_has_nothing_to_play():
    q = PlayQueue()
    assert q.current is None and q.next() is None and q.prev() is None


def test_adding_to_queue_keeps_current_track():
    q = PlayQueue()
    q.load([track("1")], start=0)
    q.add(track("2"))
    assert q.current.title == "1"
    assert q.next().title == "2"


# --- Store -----------------------------------------------------------------

def test_favorite_toggles_and_persists(tmp_path):
    path = tmp_path / "lib.json"
    store = Store(path)
    assert store.toggle_favorite(track("1")) is True
    assert Store(path).is_favorite(track("1"))
    assert store.toggle_favorite(track("1")) is False
    assert not Store(path).is_favorite(track("1"))


def test_history_is_newest_first_without_duplicates(tmp_path):
    store = Store(tmp_path / "lib.json")
    for name in ("1", "2", "1"):
        store.add_history(track(name))
    assert [t.title for t in store.history] == ["1", "2"]


def test_history_is_capped(tmp_path):
    store = Store(tmp_path / "lib.json")
    for n in range(205):
        store.add_history(track(str(n)))
    assert len(store.history) == 200
    assert store.history[0].title == "204"


def test_playlists_are_unique_by_url_and_removable(tmp_path):
    path = tmp_path / "lib.json"
    store = Store(path)
    store.add_playlist("Eski ad", "u1")
    store.add_playlist("Yeni ad", "u1")
    assert Store(path).playlists == [{"name": "Yeni ad", "url": "u1"}]
    store.remove_playlist("u1")
    assert Store(path).playlists == []


def test_corrupt_library_is_kept_aside_not_overwritten(tmp_path):
    path = tmp_path / "lib.json"
    path.write_text("{bozuk")
    store = Store(path)
    assert store.history == []
    assert (tmp_path / "lib.json.bak").read_text() == "{bozuk"


# --- Spotify ---------------------------------------------------------------

def test_parse_link_accepts_localized_links():
    url = "https://open.spotify.com/intl-tr/track/4uLU6hMCjMI75M1A2tKUQC?si=x"
    assert parse_link(url) == ("track", "4uLU6hMCjMI75M1A2tKUQC")


def test_parse_link_rejects_plain_text():
    assert parse_link("tarkan kuzu kuzu") is None


def embed_html(entity):
    data = {"props": {"pageProps": {"state": {"data": {"entity": entity}}}}}
    return ('<html><script id="__NEXT_DATA__" type="application/json">'
            f"{json.dumps(data)}</script></html>")


def test_parse_embed_reads_playlist_tracks():
    title, tracks = parse_embed(embed_html({
        "title": "Listem",
        "trackList": [{"uri": "spotify:track:abc", "title": "Kuzu Kuzu",
                       "subtitle": "Tarkan", "duration": 231000}],
    }), "listid")
    assert title == "Listem"
    assert tracks == [Track(
        title="Kuzu Kuzu", artist="Tarkan", duration=231.0,
        url="https://open.spotify.com/track/abc",
        search_query="Tarkan - Kuzu Kuzu")]


def test_parse_embed_reads_single_track_artists():
    _, tracks = parse_embed(embed_html({
        "title": "Kuzu Kuzu", "id": "abc", "duration": 231000,
        "artists": [{"name": "Tarkan"}],
    }), "abc")
    assert tracks[0].artist == "Tarkan"
    assert tracks[0].search_query == "Tarkan - Kuzu Kuzu"


def test_parse_embed_returns_empty_on_unknown_page():
    assert parse_embed("<html></html>", "x") == ("", [])


# --- Discord ---------------------------------------------------------------

APPS = {"spotify": {"client_id": "1"}, "youtube": {"client_id": "2"}}


def test_discord_is_off_without_a_local_config(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    connections = []
    monkeypatch.setattr(ipc, "connect", lambda *a, **k: connections.append(a))
    rpc = DiscordRPC(sock_path="x")
    rpc.set_activity(track("Kuzu"), start_time=100.0, is_paused=False)
    rpc.close()
    assert connections == []


def test_discord_reads_the_application_ids_from_the_config(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path))
    (tmp_path / "kplay-gui").mkdir()
    file = tmp_path / "kplay-gui" / "discord.json"
    file.write_text(json.dumps(APPS), encoding="utf-8")
    assert DiscordRPC(sock_path="x").apps == APPS
    for broken in ("{", "[1]", '{"youtube": "2", "spotify": {"logo": "x"}}'):
        file.write_text(broken, encoding="utf-8")
        assert DiscordRPC(sock_path="x").apps == {}


def test_no_application_id_is_shipped_with_the_code():
    package = Path(__file__).parent.parent / "kplay_gui"
    for source in package.rglob("*.py"):
        assert not re.search(r"\d{17,20}", source.read_text(encoding="utf-8")), source.name


def fake_discord(path, frames):
    server = socket.socket(socket.AF_UNIX)
    server.bind(path)
    server.listen(1)

    def serve():
        conn, _ = server.accept()
        with conn, server:
            while True:
                header = conn.recv(8)
                if len(header) < 8:
                    return
                op, length = struct.unpack("<II", header)
                frames.append((op, json.loads(conn.recv(length))))
                reply = b"{}"
                conn.sendall(struct.pack("<II", 1, len(reply)) + reply)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return thread


@pytest.mark.skipif(sys.platform == "win32",
                    reason="sahte sunucu Unix soketi; boru test_system'de sınanıyor")
def test_discord_receives_listening_activity(tmp_path):
    path = os.path.join(tmp_path, "ipc")
    frames = []
    thread = fake_discord(path, frames)
    rpc = DiscordRPC(sock_path=path, apps=APPS)
    rpc.set_activity(track("Kuzu"), start_time=100.0, is_paused=False)
    rpc.close()
    thread.join(2)
    activity = frames[1][1]["args"]["activity"]
    assert activity["details"] == "Kuzu"
    assert activity["type"] == 2
    assert activity["timestamps"] == {"start": 100}


def test_discord_missing_is_silently_ignored(tmp_path):
    rpc = DiscordRPC(sock_path=os.path.join(tmp_path, "yok"), apps=APPS)
    rpc.set_activity(track("s"), start_time=None, is_paused=True)
    rpc.close()
    assert not rpc.connected
