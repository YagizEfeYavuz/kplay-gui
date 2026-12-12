import random
from dataclasses import replace

REPEAT_MODES = ("off", "all", "one")


class PlayQueue:
    def __init__(self, rng=None):
        self.tracks = []
        self.index = -1
        self.shuffle = False
        self.repeat = "off"
        self._rng = rng or random.Random()
        self._ordered = []  # karıştırma kapatılınca dönülecek sıra

    @property
    def current(self):
        return self.tracks[self.index] if 0 <= self.index < len(self.tracks) else None

    def load(self, tracks, start=0):
        self.tracks = list(tracks)
        self.index = start if self.tracks else -1
        self._ordered = list(self.tracks)
        if self.shuffle and self.current:
            first = self.tracks.pop(self.index)
            self._rng.shuffle(self.tracks)
            self.tracks.insert(0, first)
            self.index = 0

    def add(self, track):
        track = replace(track)  # her giriş ayrı nesne: konumu karışmasın
        self.tracks.append(track)
        self._ordered.append(track)

    def insert_next(self, track):
        track = replace(track)
        current = self.current
        self.tracks.insert(self.index + 1, track)
        where = self._position(self._ordered, current) + 1 if current else len(self._ordered)
        self._ordered.insert(where, track)

    def order(self):
        """Karıştırılmamış sıra, tracks içindeki konumlar olarak (kaydetmek için)."""
        return [self._position(self.tracks, t) for t in self._ordered]

    def restore(self, tracks, index, order=None):
        """Kaydedilen sırayı, yeniden karıştırmadan geri yükle."""
        self.tracks = list(tracks)
        try:
            valid = sorted(order) == list(range(len(self.tracks)))
        except TypeError:
            valid = False
        self._ordered = [self.tracks[i] for i in order] if valid else list(self.tracks)
        self.index = min(max(index, 0), len(self.tracks) - 1)

    def set_shuffle(self, on):
        if on == self.shuffle:
            return
        self.shuffle = on
        current = self.current
        if on:
            self._ordered = list(self.tracks)
            upcoming = self.tracks[self.index + 1:]
            self._rng.shuffle(upcoming)
            self.tracks[self.index + 1:] = upcoming
        else:
            self.tracks = list(self._ordered)
            if current:
                self.index = self._position(self.tracks, current)

    @staticmethod
    def _position(tracks, track):
        # Aynı şarkı iki kez eklenmiş olabilir: eşitliğe değil nesneye bak
        return next(i for i, t in enumerate(tracks) if t is track)

    def remove(self, index):
        if index == self.index or not 0 <= index < len(self.tracks):
            return False
        track = self.tracks.pop(index)
        del self._ordered[self._position(self._ordered, track)]
        if index < self.index:
            self.index -= 1
        return True

    def keep_current(self):
        if self.current:
            self.load([self.current])

    def jump(self, index):
        if not 0 <= index < len(self.tracks):
            return None
        self.index = index
        return self.current

    def next(self, auto=False):
        """auto: parça kendiliğinden bitti (tek parça tekrarı yalnız o zaman geçerli)."""
        if auto and self.repeat == "one":
            return self.current
        if self.repeat == "all" and self.index == len(self.tracks) - 1:
            return self.jump(0)
        return self.jump(self.index + 1)

    def prev(self):
        return self.jump(max(0, self.index - 1))
