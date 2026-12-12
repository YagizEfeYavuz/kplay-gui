"""Sıra, oynatıcı, kitaplık ve Discord'u birbirine bağlar. GTK bilmez."""

import time

from .i18n import tr
from .queue import REPEAT_MODES, PlayQueue

MAX_FAILURES = 3


class Controller:
    """
    background(fn, *args): ağ / Discord işini sırayla arka planda çalıştırır.
    deliver(fn, *args): sonucu ana iş parçacığına geri getirir.
    Tüm public metotlar ana iş parçacığından çağrılmalıdır.
    """

    def __init__(self, player, store, discord, background, deliver, fetch_thumb,
                 clock=time.time):
        self.player = player
        self.store = store
        self.discord = discord
        self.queue = PlayQueue()
        self._background = background
        self._deliver = deliver
        self._fetch_thumb = fetch_thumb
        self._clock = clock
        self._listeners = []
        self._failures = 0
        self.playing = False  # mpv'de bir parça yüklü mü
        self.paused = False
        self.position = 0.0
        self.duration = 0.0
        self.loading = False
        self._started_at = None
        self._restore_settings()

    def _restore_settings(self):
        settings = self.store.settings
        self.volume = int(settings.get("volume", 85))
        if "volume" in settings:
            self.player.set_volume(self.volume)
        self.queue.shuffle = bool(settings.get("shuffle", False))
        if settings.get("repeat") in REPEAT_MODES:
            self.queue.repeat = settings["repeat"]

    @property
    def current(self):
        return self.queue.current

    def subscribe(self, listener):
        self._listeners.append(listener)

    def _emit(self, event, *args):
        for listener in self._listeners:
            listener(event, *args)

    # --- komutlar -------------------------------------------------------

    def play(self, tracks, index=0):
        self.queue.load(tracks, index)
        self._failures = 0
        self._start_current()

    def play_index(self, index):
        if self.queue.jump(index):
            self._failures = 0
            self._start_current()

    def enqueue(self, track):
        was_empty = self.current is None
        self.queue.add(track)
        if was_empty:
            self.queue.jump(0)
            self._start_current()
        else:
            self._emit("queue")

    def next(self):
        if self.queue.next():
            self._start_current()

    def prev(self):
        if self.queue.prev():
            self._start_current()

    def toggle_pause(self):
        if self.playing:
            self.player.toggle_pause()
        elif self.current:
            self._failures = 0
            self._start_current()

    def pause(self):
        if self.playing and not self.paused:
            self.player.toggle_pause()

    def resume(self):
        if not self.playing or self.paused:
            self.toggle_pause()

    def stop(self):
        if self.playing:
            self.player.stop()
            self._stopped()

    def seek(self, seconds):
        if self.playing:
            self.player.seek(seconds)

    def set_volume(self, volume):
        self.volume = max(0, min(100, int(volume)))
        self.player.set_volume(self.volume)
        self._emit("state")

    def toggle_favorite(self, track):
        self.store.toggle_favorite(track)
        self._emit("library")

    def toggle_shuffle(self):
        self.queue.set_shuffle(not self.queue.shuffle)
        self.store.set_setting("shuffle", self.queue.shuffle)
        self._emit("queue")

    def cycle_repeat(self):
        step = REPEAT_MODES.index(self.queue.repeat) + 1
        self.queue.repeat = REPEAT_MODES[step % len(REPEAT_MODES)]
        self.store.set_setting("repeat", self.queue.repeat)
        self._emit("queue")

    def remove_from_queue(self, index):
        if self.queue.remove(index):
            self._emit("queue")

    def clear_queue(self):
        self.queue.keep_current()
        self._emit("queue")

    def add_playlist(self, name, url):
        self.store.add_playlist(name, url)
        self._emit("library")

    def remove_playlist(self, url):
        self.store.remove_playlist(url)
        self._emit("library")

    def shutdown(self):
        self.store.set_setting("volume", self.volume)
        self.player.quit()
        self._background(self.discord.close)

    # --- oynatıcıdan gelenler ------------------------------------------

    def on_property(self, name, value):
        if value is None or not self.playing:
            return
        if name == "time-pos":
            self.loading = False
            self.position = float(value)
            start = self._clock() - self.position
            # İlk ses geldiğinde ya da sarma olduğunda Discord zamanlayıcısını eşitle
            if self._started_at is None or (not self.paused and abs(start - self._started_at) > 2):
                self._started_at = start
                self._update_discord()
        elif name == "duration":
            self.duration = float(value)
            self.current.duration = self.duration
        elif name == "pause" and bool(value) != self.paused:
            self.paused = bool(value)
            if self._started_at is not None:
                self._started_at = self._clock() - self.position
                self._update_discord()
        elif name == "volume":
            self.volume = int(value)
        self._emit("state")

    def on_end(self, reason):
        if reason == "error":
            self._failures += 1
            self._emit("error", tr("Could not play “{title}”").format(title=self.current.title))
        else:
            self._failures = 0
        auto = reason == "eof"
        if self._failures < MAX_FAILURES and self.queue.next(auto=auto):
            self._start_current()
        else:
            self._stopped()

    # --- iç ------------------------------------------------------------

    def _start_current(self):
        track = self.current
        self.playing = True
        self.paused = False
        self.loading = True
        self.position = 0.0
        self.duration = track.duration
        self._started_at = None
        try:
            self.player.load(track.play_target)
        except OSError as e:
            self._emit("error", str(e))
            self._stopped()
            return
        self.store.add_history(track)
        self._emit("track")
        self._emit("library")
        if not track.thumb_url:
            self._background(self._lookup_thumb, track)

    def _stopped(self):
        self.playing = False
        self.paused = False
        self.loading = False
        self.position = 0.0
        self._background(self.discord.close)
        self._emit("track")

    def _lookup_thumb(self, track):
        url = self._fetch_thumb(track.url)
        if url:
            self._deliver(self._thumb_ready, track, url)

    def _thumb_ready(self, track, url):
        track.thumb_url = url
        if track is self.current and self.playing:
            self._emit("track")
            if self._started_at is not None:
                self._update_discord()

    def _update_discord(self):
        self._background(self.discord.set_activity, self.current,
                         self._started_at, self.paused)
