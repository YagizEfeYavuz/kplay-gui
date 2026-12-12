from dataclasses import asdict, dataclass, fields


@dataclass
class Track:
    title: str
    artist: str = ""
    duration: float = 0.0
    url: str = ""  # Paylaşım / Discord linki
    search_query: str = ""
    video_id: str = ""
    thumb_url: str = ""
    source: str = "Spotify"

    @property
    def key(self):
        return self.video_id or self.url or self.search_query

    @property
    def play_target(self):
        if self.video_id:
            return f"https://www.youtube.com/watch?v={self.video_id}"
        return f"ytdl://ytsearch1:{self.search_query}"

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, data):
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})
