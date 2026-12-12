"""Ortak parçalar: şarkı listesi ve başlıklı koleksiyon görünümü."""

from gi.repository import Adw, Gtk, Pango

from ..i18n import tr
from . import images


def spinner(**properties):
    """libadwaita 1.6 öncesinde (Ubuntu 24.04) GTK'nın döner simgesi."""
    if hasattr(Adw, "Spinner"):
        return Adw.Spinner(**properties)
    return Gtk.Spinner(spinning=True, **properties)


def format_time(seconds):
    if not seconds or seconds < 0:
        return "0:00"
    minutes, secs = divmod(int(seconds), 60)
    return f"{minutes}:{secs:02d}"


def label(text="", *classes, expand=False):
    widget = Gtk.Label(label=text, xalign=0, ellipsize=Pango.EllipsizeMode.END,
                       hexpand=expand)
    for name in classes:
        widget.add_css_class(name)
    return widget


def icon_button(icon, tooltip, on_click, *classes):
    button = Gtk.Button(icon_name=icon, tooltip_text=tooltip, valign=Gtk.Align.CENTER)
    button.add_css_class("flat")
    for name in classes:
        button.add_css_class(name)
    button.connect("clicked", lambda _: on_click())
    return button


def set_favorite_icon(button, favorite):
    button.set_icon_name("starred-symbolic" if favorite else "non-starred-symbolic")
    button.set_tooltip_text(tr("Remove from favorites") if favorite else tr("Add to favorites"))
    if favorite:
        button.add_css_class("favorite")
    else:
        button.remove_css_class("favorite")


class TrackRow(Gtk.ListBoxRow):
    def __init__(self, controller, track, on_remove=None, remove_tooltip=""):
        super().__init__()
        self.controller = controller
        self.track = track
        box = Gtk.Box(spacing=12)
        box.add_css_class("track")
        art = images.cover(44)
        images.show_track(art, track)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER,
                        hexpand=True)
        texts.append(label(track.title, "title"))
        texts.append(label(track.artist, "dim-label", "caption"))
        self.fav = icon_button("non-starred-symbolic", "",
                               lambda: controller.toggle_favorite(track))
        add = icon_button("list-add-symbolic", tr("Add to queue"),
                          lambda: controller.enqueue(track))
        from .menus import track_menu  # menus da widgets'ı kullanır
        more = track_menu(controller, track)
        for child in (art, texts, label(format_time(track.duration) if track.duration else "",
                                        "dim-label", "numeric"), self.fav, add, more):
            box.append(child)
        self.remove = None
        if on_remove:
            self.remove = icon_button("list-remove-symbolic",
                                      remove_tooltip or tr("Remove from queue"),
                                      lambda: on_remove(self.get_index()))
            box.append(self.remove)
        self.set_child(box)
        self.refresh_favorite()

    def refresh_favorite(self):
        set_favorite_icon(self.fav, self.controller.store.is_favorite(self.track))


class TrackList(Gtk.Stack):
    """on_activate(tracks, index) bir satıra tıklanınca çağrılır."""

    def __init__(self, controller, on_activate, empty_icon, empty_title, empty_text="",
                 on_remove=None, remove_tooltip="", lock_current=False):
        super().__init__(vexpand=True)
        self.remove_tooltip = remove_tooltip
        self.lock_current = lock_current  # çalan satır kaldırılamasın (Sıra)
        self.controller = controller
        self.on_remove = on_remove
        self.tracks = []
        self.rows = []
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE,
                                   valign=Gtk.Align.START)
        self.listbox.add_css_class("tracks")
        self.listbox.connect("row-activated",
                             lambda _, row: on_activate(self.tracks, row.get_index()))
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_child(self.listbox)
        self.add_named(Adw.StatusPage(icon_name=empty_icon, title=empty_title,
                                      description=empty_text), "empty")
        self.add_named(scroller, "list")
        self.add_named(spinner(halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                               width_request=36, height_request=36), "loading")

    def set_tracks(self, tracks):
        self.tracks = list(tracks)
        self.listbox.remove_all()
        self.rows = [TrackRow(self.controller, t, self.on_remove, self.remove_tooltip)
                     for t in self.tracks]
        for row in self.rows:
            self.listbox.append(row)
        self.set_visible_child_name("list" if self.tracks else "empty")
        self.mark_playing()

    def set_loading(self):
        self.set_visible_child_name("loading")

    def refresh_favorites(self):
        for row in self.rows:
            row.refresh_favorite()

    def mark_playing(self, by_index=None):
        current = self.controller.current
        for i, row in enumerate(self.rows):
            if by_index is not None:
                playing = i == by_index
            else:
                playing = current is not None and row.track.key == current.key
            if row.remove and self.lock_current:
                row.remove.set_sensitive(not playing)
            if playing:
                row.add_css_class("playing")
            else:
                row.remove_css_class("playing")
