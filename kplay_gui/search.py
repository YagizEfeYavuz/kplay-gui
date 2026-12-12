"""YouTube araması (sesin geldiği yer) - yt-dlp ile."""

import json
import re
import subprocess
import threading
import urllib.parse

from . import system
from .i18n import tr
from .track import Track


class SearchError(Exception):
    pass


_running = set()
_lock = threading.Lock()


def cancel_running():
    """Uygulama kapanırken süren aramaları beklemeden sonlandır."""
    with _lock:
        for process in _running:
            process.kill()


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


def mix_url(video_id):
    """YouTube'un bu videodan ürettiği benzer şarkılar listesi."""
    return f"https://www.youtube.com/watch?v={video_id}&list=RD{video_id}"


def without_seed(tracks, video_id):
    return [t for t in tracks if t.video_id != video_id]


def related(track, limit=20):
    video_id = track.video_id
    if not video_id:  # Spotify listesi şarkısı: önce YouTube karşılığını bul
        hits = search(track.search_query, limit=1)
        if not hits:
            return []
        video_id = hits[0].video_id
    return without_seed(_run(["--playlist-end", str(limit), "--", mix_url(video_id)]), video_id)


def search(query, limit=10):
    return _run(["--", f"ytsearch{limit}:{query}"])


def _run(arguments):
    cmd = ["yt-dlp", "--flat-playlist", "--dump-json", "--no-warnings",
           "--encoding", "utf-8", *arguments]
    try:
        process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.DEVNULL, encoding="utf-8",
                                   errors="replace", creationflags=system.NO_WINDOW)
    except FileNotFoundError as e:
        raise SearchError(tr("yt-dlp was not found")) from e
    with _lock:
        _running.add(process)
    try:
        output, _ = process.communicate(timeout=30)
    except subprocess.TimeoutExpired as e:
        process.kill()
        process.communicate()
        raise SearchError(tr("The search timed out")) from e
    finally:
        with _lock:
            _running.discard(process)
    tracks = parse_search_output(output)
    if not tracks and process.returncode != 0:
        raise SearchError(tr("Search failed; check your internet connection"))
    return tracks
