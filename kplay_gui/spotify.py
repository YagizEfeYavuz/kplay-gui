"""Spotify bilgisi: API anahtarı gerektirmeyen embed sayfası (kplay'den alındı)."""

import json
import re
import urllib.request

from .i18n import tr
from .track import Track

_LINK = re.compile(r"spotify\.com/(?:intl-[a-zA-Z-]+/)?(playlist|album|track)/([a-zA-Z0-9]+)")
_NEXT_DATA = re.compile(r'<script id="__NEXT_DATA__" type="application/json">([^<]+)</script>')


def parse_link(text):
    m = _LINK.search(text)
    return m.groups() if m else None


def _fetch(url, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def _track(track_id, title, artist, duration_ms):
    artist = artist.replace("\xa0", " ")
    return Track(
        title=title,
        artist=artist,
        duration=float(duration_ms or 0) / 1000.0,
        url=f"https://open.spotify.com/track/{track_id}",
        search_query=f"{artist} - {title}".strip(" -"),
    )


def parse_embed(html, item_id):
    m = _NEXT_DATA.search(html)
    if not m:
        return "", []
    try:
        entity = json.loads(m.group(1))["props"]["pageProps"]["state"]["data"]["entity"]
        title = entity.get("title") or entity.get("name") or tr("Spotify Playlist")
        if "trackList" in entity:
            tracks = [
                _track(t.get("uri", "").split(":")[-1], t.get("title", ""),
                       t.get("subtitle", ""), t.get("duration"))
                for t in entity["trackList"]
            ]
        else:
            artist = entity.get("subtitle") or ", ".join(
                a.get("name", "") for a in entity.get("artists", []))
            tracks = [_track(entity.get("id", item_id), title, artist, entity.get("duration"))]
        return title, tracks
    except (ValueError, KeyError, TypeError, AttributeError):
        return "", []


def get_spotify_playlist_tracks(url):
    link = parse_link(url)
    if not link:
        return "", []
    kind, item_id = link
    try:
        html = _fetch(f"https://open.spotify.com/embed/{kind}/{item_id}", 10)
    except (OSError, ValueError):
        return "", []
    return parse_embed(html, item_id)


def get_spotify_oembed_thumb(track_url):
    try:
        data = json.loads(_fetch(f"https://open.spotify.com/oembed?url={track_url}", 4))
        return data.get("thumbnail_url", "")
    except (OSError, ValueError):
        return ""
