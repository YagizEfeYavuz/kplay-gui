"""Discord Rich Presence: yalnızca yerel ayar dosyası varsa çalışır.

Uygulama Discord kimliğiyle gelmez, kimlik yoksa Discord'a hiç bağlanmaz.
Açmak için ayar klasörüne kplay-gui/discord.json koyulur:
{"spotify": {"client_id": "...", "logo": "https://..."}, "youtube": {...}}
"""

import json
import os
import struct
import threading
import time

from . import ipc, system

from .i18n import tr


def load_apps(path=None):
    """Ayardaki Discord uygulamaları; dosya yoksa ya da bozuksa boş."""
    try:
        with open(path or system.config_dir() / "discord.json", encoding="utf-8") as f:
            data = json.load(f)
        return {key: app for key, app in data.items()
                if isinstance(app, dict) and app.get("client_id")}
    except (OSError, ValueError, AttributeError):
        return {}


class DiscordRPC:
    def __init__(self, sock_path=None, apps=None):
        self.apps = load_apps() if apps is None else apps
        self.sock_path = sock_path or system.discord_address()
        self.client_id = None
        self.sock = None
        self.connected = False
        self._lock = threading.Lock()

    def _send(self, op, payload):
        data = json.dumps(payload).encode()
        self.sock.sendall(struct.pack("<II", op, len(data)) + data)
        header = self.sock.recv(8)
        if len(header) < 8:
            raise OSError(tr("Discord connection closed"))
        _, length = struct.unpack("<II", header)
        self.sock.recv(length)

    def _connect(self, client_id):
        if self.connected and self.client_id == client_id:
            return True
        self._disconnect()
        try:
            self.sock = ipc.connect(self.sock_path, timeout=1.5)
            self._send(0, {"v": 1, "client_id": client_id})
        except OSError:
            self._disconnect()
            return False
        self.client_id = client_id
        self.connected = True
        return True

    def _disconnect(self):
        if self.sock:
            self.sock.close()
        self.sock = None
        self.connected = False

    def _set(self, activity):
        try:
            self._send(1, {
                "cmd": "SET_ACTIVITY",
                "args": {"pid": os.getpid(), "activity": activity},
                "nonce": str(time.time()),
            })
        except OSError:
            self._disconnect()

    def set_activity(self, track, start_time, is_paused):
        spotify = track.source == "Spotify"
        app = self.apps.get("spotify" if spotify else "youtube")
        if not app:
            return
        logo = app.get("logo")
        artist = track.artist[:120] or "Spotify"
        assets = {}
        if track.thumb_url or logo:
            assets["large_image"] = track.thumb_url or logo
        if logo:
            assets.update(small_image=logo, small_text=track.source)
        activity = {
            "type": 2,  # Listening
            "name": artist,
            "details": track.title[:120],
            "state": artist,
            "assets": assets,
        }
        if track.url:
            label = tr("Listen on Spotify") if spotify else tr("Listen on YouTube Music")
            activity["buttons"] = [{"label": label, "url": track.url}]
        if start_time and not is_paused:
            activity["timestamps"] = {"start": int(start_time)}
            if track.duration > 0:
                activity["timestamps"]["end"] = int(start_time + track.duration)
        with self._lock:
            if self._connect(app["client_id"]):
                self._set(activity)

    def close(self):
        with self._lock:
            if self.connected:
                self._set(None)
            self._disconnect()
