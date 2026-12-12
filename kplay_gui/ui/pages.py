"""Sol menüdeki sayfalar: Ara, Sıra, Favoriler, Geçmiş, Listeler."""

from gi.repository import Gtk

from ..i18n import tr
from ..search import SearchError, search
from ..spotify import get_spotify_playlist_tracks, parse_link
from .widgets import TrackList, icon_button, label


def play_from(controller):
    return lambda tracks, index: controller.play(tracks, index)


class Page(Gtk.Box):
    title = ""

    def __init__(self, heading=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.add_css_class("page")
        self.header = Gtk.Box(spacing=8)
        self.heading = label(heading or self.title, "title-1", expand=True)
        self.header.append(self.heading)
        self.append(self.header)
        self.lists = []

    def add_list(self, track_list):
        self.lists.append(track_list)
        self.append(track_list)
        return track_list

    def on_event(self, event):
        for track_list in self.lists:
            if event == "library":
                track_list.refresh_favorites()
            elif event == "track":
                track_list.mark_playing()


class SearchPage(Page):
    title = tr("Search")

    def __init__(self, controller, run_task, toast):
        super().__init__()
        self.controller = controller
        self.run_task = run_task
        self.toast = toast
        self._request = 0
        self._link = None  # şu an gösterilen Spotify linki (ad, url)

        self.entry = Gtk.SearchEntry(placeholder_text=tr("Type a song name or paste a Spotify link"))
        self.entry.connect("activate", lambda e: self.run(e.get_text()))
        self.append(self.entry)

        self.play_all = Gtk.Button(label=tr("Play all"), valign=Gtk.Align.CENTER, visible=False)
        self.play_all.add_css_class("suggested-action")
        self.play_all.connect("clicked", lambda _: controller.play(self.results.tracks, 0))
        self.save = Gtk.Button(label=tr("Save to playlists"), valign=Gtk.Align.CENTER, visible=False)
        self.save.connect("clicked", lambda _: self._save_link())
        self.header.append(self.save)
        self.header.append(self.play_all)

        self.results = self.add_list(TrackList(
            controller, self._activate, "system-search-symbolic", tr("What do you want to hear?"),
            tr("A song name, or a Spotify track, album or playlist link")))

    def _activate(self, tracks, index):
        # Arama sonuçları aynı şarkının sürümleri olabilir: yalnız seçileni çal
        if self._link:
            self.controller.play(tracks, index)
        else:
            self.controller.play([tracks[index]], 0)

    def run(self, query, autoplay=False):
        query = query.strip()
        if not query:
            return
        self.entry.set_text(query)
        self._request += 1
        request = self._request
        link = query if parse_link(query) else None
        self.results.set_loading()
        self.play_all.set_visible(False)
        self.save.set_visible(False)

        def work():
            if link:
                return get_spotify_playlist_tracks(link)
            return "", search(query)

        def done(result, error):
            if request != self._request:
                return  # daha yeni bir arama başladı
            title, tracks = result or ("", [])
            self._link = (title, link) if link and tracks else None
            self.results.set_tracks(tracks)
            self.heading.set_label(title or self.title)
            self.play_all.set_visible(self._link is not None)
            self.save.set_visible(self._link is not None)
            if isinstance(error, SearchError):
                self.toast(str(error))
            elif error or not tracks:
                self.toast(tr("Could not read the Spotify link (the playlist may be private)") if link
                           else tr("No results"))
            elif autoplay:
                self.controller.play(tracks, 0) if link else self._activate(tracks, 0)

        self.run_task(work, done)

    def _save_link(self):
        if self._link:
            self.controller.add_playlist(*self._link)
            self.toast(tr("Added to playlists"))


class QueuePage(Page):
    title = tr("Queue")

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.tracks = self.add_list(TrackList(
            controller, lambda _, index: controller.play_index(index),
            "view-list-symbolic", tr("The queue is empty"), tr("Add songs with the + next to them"),
            on_remove=controller.remove_from_queue))
        self.clear = Gtk.Button(label=tr("Clear"), valign=Gtk.Align.CENTER, sensitive=False,
                                tooltip_text=tr("Remove everything except the current song"))
        self.clear.connect("clicked", lambda _: controller.clear_queue())
        self.header.append(self.clear)

    def on_event(self, event):
        queue = self.controller.queue
        if event in ("track", "queue") and self.tracks.tracks != queue.tracks:
            self.tracks.set_tracks(queue.tracks)
        if event == "library":
            self.tracks.refresh_favorites()
        # Aynı şarkı sırada iki kez olabilir: konuma göre işaretle
        self.tracks.mark_playing(by_index=queue.index)
        self.clear.set_sensitive(len(queue.tracks) > 1)


class LibraryPage(Page):
    """Favoriler ya da Geçmiş: kitaplık değişince yeniden kurulur."""

    def __init__(self, controller, title, get_tracks, icon, empty_title):
        super().__init__(title)
        self.get_tracks = get_tracks
        self.tracks = self.add_list(TrackList(controller, play_from(controller),
                                              icon, empty_title))
        self.tracks.set_tracks(get_tracks())

    def on_event(self, event):
        if event == "library" and self.tracks.tracks != self.get_tracks():
            self.tracks.set_tracks(self.get_tracks())
        else:
            super().on_event(event)


class PlaylistsPage(Page):
    title = tr("Playlists")

    def __init__(self, controller, run_task, toast):
        super().__init__()
        self.controller = controller
        self.run_task = run_task
        self.toast = toast
        self._request = 0
        self._shown = []

        self.back = icon_button("go-previous-symbolic", tr("Back to playlists"), self.show_index)
        self.header.prepend(self.back)
        self.play_all = Gtk.Button(label=tr("Play all"), valign=Gtk.Align.CENTER)
        self.play_all.add_css_class("suggested-action")
        self.play_all.connect("clicked", lambda _: controller.play(self.songs.tracks, 0))
        self.header.append(self.play_all)

        self.entry = Gtk.Entry(placeholder_text=tr("Add a Spotify playlist or album link (Enter)"))
        self.entry.connect("activate", lambda e: self._add(e.get_text().strip()))
        self.append(self.entry)

        self.index = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START)
        self.index.add_css_class("tracks")
        self.index.connect("row-activated", lambda _, row: self.open(row.playlist))
        self.index_scroller = Gtk.ScrolledWindow(vexpand=True,
                                                 hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.index_scroller.set_child(self.index)
        self.append(self.index_scroller)

        self.songs = self.add_list(TrackList(controller, play_from(controller),
                                             "view-list-symbolic", tr("Could not open the playlist")))
        self._rebuild()
        self.show_index()

    def show_index(self):
        self._request += 1
        self.heading.set_label(self.title)
        for widget in (self.back, self.play_all, self.songs):
            widget.set_visible(False)
        self.entry.set_visible(True)
        self.index_scroller.set_visible(True)

    def open(self, playlist):
        self._request += 1
        request = self._request
        self.heading.set_label(playlist["name"])
        self.entry.set_visible(False)
        self.index_scroller.set_visible(False)
        self.back.set_visible(True)
        self.songs.set_visible(True)
        self.songs.set_loading()

        def done(result, error):
            if request != self._request:
                return
            tracks = result[1] if result else []
            self.songs.set_tracks(tracks)
            self.play_all.set_visible(bool(tracks))

        self.run_task(lambda: get_spotify_playlist_tracks(playlist["url"]), done)

    def _add(self, url):
        if not parse_link(url):
            self.toast(tr("That is not a Spotify link"))
            return
        self.entry.set_sensitive(False)

        def done(result, error):
            self.entry.set_sensitive(True)
            title, tracks = result or ("", [])
            if not tracks:
                self.toast(tr("Could not read the playlist (it may be private)"))
                return
            self.entry.set_text("")
            self.controller.add_playlist(title, url)

        self.run_task(lambda: get_spotify_playlist_tracks(url), done)

    def _rebuild(self):
        self._shown = [dict(p) for p in self.controller.store.playlists]
        self.index.remove_all()
        for playlist in self._shown:
            row = Gtk.ListBoxRow()
            row.playlist = playlist
            box = Gtk.Box(spacing=12)
            box.add_css_class("track")
            box.append(Gtk.Image(icon_name="view-list-symbolic", pixel_size=28))
            box.append(label(playlist["name"], "title", expand=True))
            box.append(icon_button("user-trash-symbolic", tr("Remove playlist"),
                                   lambda url=playlist["url"]: self._remove(url)))
            row.set_child(box)
            self.index.append(row)

    def _remove(self, url):
        self.controller.remove_playlist(url)

    def on_event(self, event):
        if event == "library" and self._shown != self.controller.store.playlists:
            self._rebuild()
        super().on_event(event)
