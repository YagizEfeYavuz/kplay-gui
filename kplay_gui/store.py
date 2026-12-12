import json
import os
from pathlib import Path

from .track import Track

HISTORY_LIMIT = 200


def default_path():
    base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(base) / "kplay-gui" / "library.json"


class Store:
    """Favoriler, geçmiş ve kayıtlı listeler; her değişiklikte diske yazılır."""

    def __init__(self, path=None):
        self.path = Path(path or default_path())
        self.favorites = []
        self.history = []
        self.playlists = []
        self.settings = {}
        self._load()

    def _load(self):
        if not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.favorites = [Track.from_dict(t) for t in data.get("favorites", [])]
            self.history = [Track.from_dict(t) for t in data.get("history", [])]
            self.playlists = list(data.get("playlists", []))
            self.settings = dict(data.get("settings", {}))
        except (ValueError, TypeError, AttributeError):
            # Bozuk dosyanın üstüne yazma; kenara al
            self.path.replace(self.path.with_name(self.path.name + ".bak"))

    def _save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "favorites": [t.to_dict() for t in self.favorites],
            "history": [t.to_dict() for t in self.history],
            "playlists": self.playlists,
            "settings": self.settings,
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def set_setting(self, name, value):
        self.settings[name] = value
        self._save()

    def is_favorite(self, track):
        return any(t.key == track.key for t in self.favorites)

    def toggle_favorite(self, track):
        added = not self.is_favorite(track)
        if added:
            self.favorites.insert(0, track)
        else:
            self.favorites = [t for t in self.favorites if t.key != track.key]
        self._save()
        return added

    def add_history(self, track):
        rest = [t for t in self.history if t.key != track.key]
        self.history = [track, *rest][:HISTORY_LIMIT]
        self._save()

    def add_playlist(self, name, url):
        self.playlists = [p for p in self.playlists if p["url"] != url]
        self.playlists.append({"name": name, "url": url})
        self._save()

    def remove_playlist(self, url):
        self.playlists = [p for p in self.playlists if p["url"] != url]
        self._save()
