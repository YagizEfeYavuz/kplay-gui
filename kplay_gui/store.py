import json
from pathlib import Path

from . import system
from .track import Track

HISTORY_LIMIT = 200


def default_path():
    return system.data_dir() / "library.json"


class Store:
    """Favoriler, geçmiş ve kayıtlı listeler; her değişiklikte diske yazılır."""

    def __init__(self, path=None):
        self.path = Path(path or default_path())
        self.read_only = False
        self.favorites = []
        self.history = []
        self.playlists = []
        self.settings = {}
        self.lists = []  # kendi listelerim: {"name", "tracks"}
        self.session = {}  # son sıra ve konum
        self._load()

    def _backup_path(self):
        number = 0
        path = self.path.with_name(self.path.name + ".bak")
        while path.exists():
            number += 1
            path = self.path.with_name(f"{self.path.name}.{number}.bak")
        return path

    def _load(self):
        try:
            raw = self.path.read_bytes()
        except FileNotFoundError:
            return
        except OSError:
            self.read_only = True  # okunamayan dosyanın üstüne yazma
            return
        try:
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("not an object")
        except ValueError:
            self.path.replace(self._backup_path())
            return

        dropped = []

        def each(items, build):
            result = []
            for item in items if isinstance(items, list) else []:
                try:
                    result.append(build(item))
                except (TypeError, ValueError, AttributeError, KeyError):
                    dropped.append(item)
            return result

        def playlist(item):
            return {"name": str(item["name"]), "url": str(item["url"])}

        def own_list(item):
            return {"name": str(item["name"]), "tracks": each(item["tracks"], Track.from_dict)}

        self.favorites = each(data.get("favorites"), Track.from_dict)
        self.history = each(data.get("history"), Track.from_dict)
        self.playlists = each(data.get("playlists"), playlist)
        self.lists = each(data.get("lists"), own_list)
        if isinstance(data.get("settings"), dict):
            self.settings = data["settings"]
        session = data.get("session")
        if isinstance(session, dict):
            tracks = each(session.get("tracks"), Track.from_dict)
            if tracks:
                self.session = {**session, "tracks": tracks}
        if dropped:  # atlananlar bir sonraki kayıtta silineceği için özgününü sakla
            self._backup_path().write_bytes(raw)

    def _save(self):
        if self.read_only:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        data = {
            "favorites": [t.to_dict() for t in self.favorites],
            "history": [t.to_dict() for t in self.history],
            "playlists": self.playlists,
            "settings": self.settings,
            "lists": [{"name": item["name"], "tracks": [t.to_dict() for t in item["tracks"]]}
                      for item in self.lists],
            "session": {**self.session,
                        "tracks": [t.to_dict() for t in self.session["tracks"]]}
            if self.session else {},
        }
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def set_session(self, tracks, index, position, order=None):
        self.session = ({"tracks": list(tracks), "index": index, "position": position,
                         "order": order} if tracks else {})
        self._save()

    def _list(self, name):
        return next((item for item in self.lists if item["name"] == name), None)

    def create_list(self, name):
        base = name = name.strip()
        if not base:
            return None
        number = 2
        while self._list(name):
            name = f"{base} {number}"
            number += 1
        self.lists.append({"name": name, "tracks": []})
        self._save()
        return name

    def delete_list(self, name):
        self.lists = [item for item in self.lists if item["name"] != name]
        self._save()

    def add_to_list(self, name, track):
        item = self._list(name)
        if item and not any(t.key == track.key for t in item["tracks"]):
            item["tracks"].append(track)
            self._save()

    def remove_from_list(self, name, index):
        item = self._list(name)
        if item and 0 <= index < len(item["tracks"]):
            del item["tracks"][index]
            self._save()

    def list_tracks(self, name):
        item = self._list(name)
        return list(item["tracks"]) if item else []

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
