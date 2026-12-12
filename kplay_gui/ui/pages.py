"""Sol menüdeki sayfalar: Ara, Sıra, Favoriler, Geçmiş, Listeler."""

from gi.repository import Adw, Gtk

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
            on_remove=controller.remove_from_queue, lock_current=True))
        self.clear = Gtk.Button(label=tr("Clear"), valign=Gtk.Align.CENTER, sensitive=False,
                                tooltip_text=tr("Remove everything except the current song"))
        self.clear.connect("clicked", lambda _: controller.clear_queue())
        self.header.append(self.clear)
        self.on_event("queue")  # önceki oturumdan kalan sıra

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
    """Kendi listelerim ve kayıtlı Spotify listeleri."""

    title = tr("Playlists")

    def __init__(self, controller, run_task, toast):
        super().__init__()
        self.controller = controller
        self.run_task = run_task
        self.toast = toast
        self._request = 0
        self._shown = None
        self._open_list = None  # açık olan kendi listemin adı

        self.back = icon_button("go-previous-symbolic", tr("Back to playlists"),
                                self.show_index)
        self.header.prepend(self.back)
        self.delete = Gtk.Button(label=tr("Delete list"), valign=Gtk.Align.CENTER)
        self.delete.add_css_class("destructive-action")
        self.delete.connect("clicked", lambda _: self._delete_open())
        self.play_all = Gtk.Button(label=tr("Play all"), valign=Gtk.Align.CENTER)
        self.play_all.add_css_class("suggested-action")
        self.play_all.connect("clicked", lambda _: self._play_all())
        self.header.append(self.delete)
        self.header.append(self.play_all)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.name_entry, self.own = self._section(
            content, tr("My lists"), tr("New list (Enter)"), self._create)
        self.entry, self.spotify = self._section(
            content, tr("Spotify playlists"),
            tr("Add a Spotify playlist or album link (Enter)"), self._add)
        self.own.connect("row-activated", lambda _, row: self.open_own(row.item["name"]))
        self.spotify.connect("row-activated", lambda _, row: self.open(row.item))
        self.index_scroller = Gtk.ScrolledWindow(vexpand=True,
                                                 hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.index_scroller.set_child(content)
        self.append(self.index_scroller)

        self.songs = self.add_list(TrackList(
            controller, play_from(controller), "view-list-symbolic",
            tr("Could not open the playlist")))
        self.own_songs = self.add_list(TrackList(
            controller, play_from(controller), "view-list-symbolic", tr("This list is empty"),
            tr("Add songs from the ⋮ menu"), remove_tooltip=tr("Remove from list"),
            on_remove=lambda index: controller.remove_from_list(self._open_list, index)))
        self._rebuild()
        self.show_index()

    def _section(self, content, heading, placeholder, on_enter):
        content.append(label(heading, "heading"))
        entry = Gtk.Entry(placeholder_text=placeholder)
        entry.connect("activate", lambda e: on_enter(e.get_text().strip()))
        content.append(entry)
        listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        listbox.add_css_class("tracks")
        content.append(listbox)
        return entry, listbox

    def show_index(self):
        self._request += 1
        self._open_list = None
        self.heading.set_label(self.title)
        for widget in (self.back, self.play_all, self.delete, self.songs, self.own_songs):
            widget.set_visible(False)
        self.index_scroller.set_visible(True)

    def _show_songs(self, heading, track_list):
        self._request += 1
        self.heading.set_label(heading)
        self.index_scroller.set_visible(False)
        self.back.set_visible(True)
        track_list.set_visible(True)

    def open_own(self, name):
        self._show_songs(name, self.own_songs)
        self._open_list = name
        self.delete.set_visible(True)
        self._refresh_own()

    def _refresh_own(self):
        tracks = self.controller.store.list_tracks(self._open_list)
        if self.own_songs.tracks != tracks or not tracks:
            self.own_songs.set_tracks(tracks)
        self.play_all.set_visible(bool(tracks))

    def open(self, playlist):
        self._show_songs(playlist["name"], self.songs)
        request = self._request
        self.songs.set_loading()

        def done(result, error):
            if request != self._request:
                return
            tracks = result[1] if result else []
            self.songs.set_tracks(tracks)
            self.play_all.set_visible(bool(tracks))

        self.run_task(lambda: get_spotify_playlist_tracks(playlist["url"]), done)

    def _play_all(self):
        shown = self.own_songs if self._open_list else self.songs
        self.controller.play(shown.tracks, 0)

    def _create(self, name):
        if self.controller.create_list(name):
            self.name_entry.set_text("")

    def _delete_open(self):
        name = self._open_list
        dialog = Adw.AlertDialog(
            heading=tr("Delete “{name}”?").format(name=name),
            body=tr("The songs stay in your history and favorites."))
        dialog.add_response("cancel", tr("Cancel"))
        dialog.add_response("delete", tr("Delete list"))
        dialog.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_default_response("cancel")
        dialog.set_close_response("cancel")

        def answered(_, response):
            if response != "delete":
                return
            if self._open_list == name:
                self.show_index()
            self.controller.delete_list(name)

        dialog.connect("response", answered)
        dialog.present(self.get_root())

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

    def _state(self):
        store = self.controller.store
        return ([(item["name"], len(item["tracks"])) for item in store.lists],
                [dict(p) for p in store.playlists])

    def _rebuild(self):
        self._shown = self._state()
        store = self.controller.store
        self._fill(self.own, [
            (item, item["name"], tr("{count} songs").format(count=len(item["tracks"])),
             "view-list-symbolic", None) for item in store.lists])
        self._fill(self.spotify, [
            (p, p["name"], "", "folder-music-symbolic",
             lambda url=p["url"]: self.controller.remove_playlist(url))
            for p in store.playlists])

    def _fill(self, listbox, rows):
        listbox.remove_all()
        listbox.set_visible(bool(rows))
        for item, name, detail, icon, remove in rows:
            row = Gtk.ListBoxRow()
            row.item = item
            box = Gtk.Box(spacing=12)
            box.add_css_class("track")
            box.append(Gtk.Image(icon_name=icon, pixel_size=28))
            box.append(label(name, "title", expand=True))
            if detail:
                box.append(label(detail, "dim-label", "caption"))
            if remove:
                box.append(icon_button("user-trash-symbolic", tr("Remove playlist"), remove))
            row.set_child(box)
            listbox.append(row)

    def on_event(self, event):
        if event == "library":
            if self._shown != self._state():
                self._rebuild()
            if self._open_list:
                self._refresh_own()
        super().on_event(event)
