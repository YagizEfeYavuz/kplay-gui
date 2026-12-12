"""YouTube araması (sesin geldiği yer) - yt-dlp ile."""

import json
import re
import subprocess
import urllib.parse

from . import system
from .i18n import tr
from .track import Track


class SearchError(Exception):
    pass


def thumb_for(video_id):
    return f"https://i.ytimg.com/vi/{video_id}/mqdefault.jpg"


_NOISE = re.compile(
    r"\s*[\(\[][^\)\]]*\b(official|resmi|lyrics?|video|klip|audio|sözleri|visuali[sz]er|4k|hd)\b"
    r"[^\)\]]*[\)\]]", re.IGNORECASE)


def clean_title(title):
    """"(Official Music Video)" gibi ekleri atar."""
    return _NOISE.sub("", title).strip() or title


def _to_track(entry):
    title = clean_title(entry.get("title") or "")
    artist = (entry.get("channel") or entry.get("uploader") or "").removesuffix(" - Topic")
    if " - " in title:
        artist, title = (part.strip() for part in title.split(" - ", 1))
    query = urllib.parse.quote(f"{artist} {title}".strip())
    return Track(
        title=title,
        artist=artist,
        duration=float(entry.get("duration") or 0),
        url=f"https://open.spotify.com/search/{query}",
        search_query=f"{artist} - {title}".strip(" -"),
        video_id=entry["id"],
        thumb_url=thumb_for(entry["id"]),
    )


def parse_search_output(output):
    tracks = []
    for line in output.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("id"):
            tracks.append(_to_track(entry))
    return tracks


def search(query, limit=10):
    cmd = ["yt-dlp", "--flat-playlist", "--dump-json", "--no-warnings",
           "--encoding", "utf-8", "--", f"ytsearch{limit}:{query}"]
    try:
        done = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace",
                              timeout=30, stdin=subprocess.DEVNULL,
                              creationflags=system.NO_WINDOW)
    except FileNotFoundError as e:
        raise SearchError(tr("yt-dlp was not found")) from e
    except subprocess.TimeoutExpired as e:
        raise SearchError(tr("The search timed out")) from e
    tracks = parse_search_output(done.stdout)
    if not tracks and done.returncode != 0:
        raise SearchError(tr("Search failed; check your internet connection"))
    return tracks
