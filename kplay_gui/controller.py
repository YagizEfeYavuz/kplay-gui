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
                 clock=time.time, fetch_related=None, slow_background=None):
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
        self._fetch_related = fetch_related
        self._slow_background = slow_background or background
        self._seed = None  # benzerleri aranan şarkı
        self._waiting_for_radio = False
        self._radio_generation = 0  # artınca bekleyen radyo sonucu geçersiz
        self.sleep = None  # None, "track" ya da bitiş zamanı
        self._resume = None  # (şarkı, saniye): önceki oturumdan
        self._seek_on_start = 0.0
        self._saved_position = 0.0
        self._restore_settings()
        self._restore_session()

    def _restore_settings(self):
        settings = self.store.settings
        self.volume = int(settings.get("volume", 85))
        if "volume" in settings:
            self.player.set_volume(self.volume)
        self.queue.shuffle = bool(settings.get("shuffle", False))
        if settings.get("repeat") in REPEAT_MODES:
            self.queue.repeat = settings["repeat"]
        self.radio = bool(settings.get("radio", False))

    def _restore_session(self):
        session = self.store.session
        if not session:
            return
        self.queue.restore(session["tracks"], int(session.get("index", 0)),
                           session.get("order"))
        self.position = float(session.get("position", 0.0))
        self.duration = self.current.duration
        self._resume = (self.current, self.position)

    def _save_session(self):
        self._saved_position = self.position
        self.store.set_session(self.queue.tracks, self.queue.index, self.position,
                               self.queue.order())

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
        self._drop_expired_sleep()
        self.queue.load(tracks, index)
        self._failures = 0
        self._start_current()

    def play_index(self, index):
        self._drop_expired_sleep()
        if self.queue.jump(index):
            self._failures = 0
            self._start_current()

    def enqueue(self, track):
        was_empty = self.current is None
        self.queue.add(track)
        if was_empty:
            self._failures = 0
            self.queue.jump(0)
            self._start_current()
        else:
            self._emit("queue")

    def next(self):
        self._failures = 0
        if self.queue.next():
            self._start_current()
        elif self.radio and self.current:
            self._waiting_for_radio = True
            self._extend_with_radio()

    def prev(self):
        self._failures = 0
        if self.queue.prev():
            self._start_current()

    def toggle_pause(self):
        if self._waiting_for_radio:
            self._stop_waiting()  # dönen simgeye basmak beklemeyi iptal eder
            return
        self._drop_expired_sleep()
        if self.playing:
            self.player.toggle_pause()
        elif self.current:
            self._failures = 0
            self._start_current()

    def pause(self):
        self._stop_waiting()
        if self.playing and not self.paused:
            self.player.toggle_pause()

    def resume(self):
        if self._waiting_for_radio:
            return
        if not self.playing or self.paused:
            self.toggle_pause()

    def stop(self):
        self._stop_waiting()
        if self.playing:
            self.player.stop()
            self._stopped()

    def play_next(self, track):
        if self.current is None:
            self.enqueue(track)
            return
        self.queue.insert_next(track)
        self._emit("queue")

    def seek(self, seconds):
        if self.playing:
            self.player.seek(seconds)
        elif self._resume:
            self.position = seconds
            self._resume = (self._resume[0], seconds)
            self._emit("state")

    def toggle_radio(self):
        self.radio = not self.radio
        self.store.set_setting("radio", self.radio)
        if not self.radio:
            self._drop_radio_request()
            self._stop_waiting()
        elif self.playing:
            self._extend_with_radio()
        self._emit("queue")

    def set_sleep(self, choice):
        """choice: dakika sayısı, "track" (şarkı bitince) ya da None."""
        if isinstance(choice, int):
            choice = self._clock() + choice * 60
        self.sleep = choice
        self._emit("queue")

    def create_list(self, name):
        name = self.store.create_list(name)
        if name:
            self._emit("library")
        return name

    def delete_list(self, name):
        self.store.delete_list(name)
        self._emit("library")

    def add_to_list(self, name, track):
        self.store.add_to_list(name, track)
        self._emit("library")

    def remove_from_list(self, name, index):
        self.store.remove_from_list(name, index)
        self._emit("library")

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
        self._drop_radio_request()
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
        self._save_session()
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
            self._after_position()
        elif name == "duration":
            self.duration = float(value)
            self.current.duration = self.duration
        elif name == "pause" and bool(value) != self.paused:
            self.paused = bool(value)
            if self._started_at is not None:
                self._started_at = self._clock() - self.position
                self._update_discord()
        self._emit("state")

    def _after_position(self):
        if self._seek_on_start:
            seconds, self._seek_on_start = self._seek_on_start, 0.0
            self.position = seconds
            self.player.seek(seconds)
            return
        if abs(self.position - self._saved_position) >= 15:
            self._save_session()

    # --- uyku zamanlayıcısı ----------------------------------------------

    def _sleep_expired(self):
        return isinstance(self.sleep, float) and self._clock() >= self.sleep

    def _drop_expired_sleep(self):
        """Çalmazken süresi dolan zamanlayıcı sonraki dinlemeyi duraklatmasın."""
        if self._sleep_expired() and (self.paused or not self.playing):
            self.sleep = None
            self._emit("queue")

    def tick(self):
        """Birkaç saniyede bir çağrılır."""
        if not self._sleep_expired():
            return
        self.sleep = None
        self._stop_waiting()
        if self.playing and not self.paused:
            self.player.toggle_pause()
        self._emit("queue")

    # --- radyo ----------------------------------------------------------

    def _extend_with_radio(self):
        """Sıranın son şarkısındaysak benzerlerini arka planda ara."""
        at_end = self.queue.index == len(self.queue.tracks) - 1
        if (not self.radio or self._seed or not self._fetch_related or not at_end
                or self.queue.repeat != "off"):
            return
        self._seed = self.current
        self._slow_background(self._search_related, self._seed, self._radio_generation)

    def _drop_radio_request(self):
        self._radio_generation += 1
        self._seed = None

    def _search_related(self, seed, generation):
        try:
            tracks = self._fetch_related(seed)
        except Exception as e:  # radyo isteğe bağlı: hata çalmayı bozmasın
            tracks = []
            self._deliver(self._emit, "error", str(e))
        self._deliver(self._related_ready, seed, tracks, generation)

    def _related_ready(self, seed, tracks, generation):
        if generation != self._radio_generation:
            return  # radyo kapatıldı ya da sıra temizlendi
        self._seed = None
        if not any(t is seed for t in self.queue.tracks):
            self._extend_with_radio()  # sıra bu arada değişti
            return
        known = {t.video_id for t in self.queue.tracks if t.video_id}
        names = {(t.artist.lower(), t.title.lower()) for t in self.queue.tracks}
        for track in tracks:
            name = (track.artist.lower(), track.title.lower())
            if track.video_id not in known and name not in names:
                self.queue.add(track)
                names.add(name)
        self._emit("queue")
        if self._waiting_for_radio:
            if self.queue.next():
                self._start_current()
            else:
                self._stop_waiting()

    def _stop_waiting(self):
        if self._waiting_for_radio:
            self._waiting_for_radio = False
            if not self.playing:
                self.loading = False
                self._emit("state")

    def on_end(self, reason, still_current=None):
        if not self.playing or (still_current and not still_current()):
            return  # durdurulduktan ya da başka şarkı seçildikten sonra gelen olay
        if reason == "error":
            self._failures += 1
            self._emit("error", tr("Could not play “{title}”").format(title=self.current.title))
        else:
            self._failures = 0
        auto = reason == "eof"
        if self.sleep == "track":
            self.sleep = None
            self._stopped()
        elif self._failures < MAX_FAILURES and self.queue.next(auto=auto):
            self._start_current()
        elif self._failures < MAX_FAILURES and self.radio and self.queue.repeat == "off":
            self._stopped()
            self._waiting_for_radio = True
            self.loading = True
            self._emit("state")
            self._extend_with_radio()
        else:
            self._stopped()

    # --- iç ------------------------------------------------------------

    def _start_current(self):
        track = self.current
        self.playing = True
        self.paused = False
        self.loading = True
        self.duration = track.duration
        self._started_at = None
        self._waiting_for_radio = False
        resume, self._resume = self._resume, None
        self._seek_on_start = resume[1] if resume and resume[0] is track else 0.0
        # Sarma yapılana dek hedef konum korunur: erken çıkılırsa kaybolmasın
        self.position = self._seek_on_start
        try:
            self.player.load(track.play_target)
        except OSError as e:
            self._emit("error", str(e))
            self._stopped()
            return
        self.store.add_history(track)
        self._emit("track")
        self._emit("library")
        self._save_session()
        if not track.thumb_url:
            self._background(self._lookup_thumb, track)
        self._extend_with_radio()

    def _stopped(self):
        self.playing = False
        self.paused = False
        self.loading = False
        self.position = 0.0
        if self._seek_on_start and self.current:  # devam edilemedi: yeri sakla
            self.position = self._seek_on_start
            self._resume = (self.current, self._seek_on_start)
            self._seek_on_start = 0.0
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
