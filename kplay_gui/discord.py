"""Discord Rich Presence (kplay'den alındı; kimlikler ve görseller aynı)."""

import json
import os
import socket
import struct
import threading
import time

from .i18n import tr

SPOTIFY_CLIENT_ID = "1576609128598601868"
PREMID_SPOTIFY_LOGO = "https://cdn.rcd.gg/PreMiD/websites/S/Spotify/assets/logo.png"
PREMID_YTMUSIC_ID = "463151177836658699"
PREMID_YTMUSIC_LOGO = "https://cdn.rcd.gg/PreMiD/websites/Y/YouTube%20Music/assets/logo.png"


class DiscordRPC:
    def __init__(self, sock_path=None):
        self.sock_path = sock_path or f"/run/user/{os.getuid()}/discord-ipc-0"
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
        if not os.path.exists(self.sock_path):
            return False
        try:
            self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self.sock.settimeout(1.5)
            self.sock.connect(self.sock_path)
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
        logo = PREMID_SPOTIFY_LOGO if spotify else PREMID_YTMUSIC_LOGO
        artist = track.artist[:120] or "Spotify"
        activity = {
            "type": 2,  # Listening
            "name": artist,
            "details": track.title[:120],
            "state": artist,
            "assets": {
                "large_image": track.thumb_url or logo,
                "small_image": logo,
                "small_text": track.source,
            },
        }
        if track.url:
            label = tr("Listen on Spotify") if spotify else tr("Listen on YouTube Music")
            activity["buttons"] = [{"label": label, "url": track.url}]
        if start_time and not is_paused:
            activity["timestamps"] = {"start": int(start_time)}
            if track.duration > 0:
                activity["timestamps"]["end"] = int(start_time + track.duration)
        with self._lock:
            if self._connect(SPOTIFY_CLIENT_ID if spotify else PREMID_YTMUSIC_ID):
                self._set(activity)

    def close(self):
        with self._lock:
            if self.connected:
                self._set(None)
            self._disconnect()
