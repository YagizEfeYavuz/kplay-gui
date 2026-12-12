"""Alttaki oynatma çubuğu."""

from gi.repository import Adw, Gtk

from ..i18n import tr
from . import images
from .widgets import format_time, icon_button, label, set_favorite_icon

REPEAT_UI = {
    "off": ("media-playlist-repeat-symbolic", tr("Repeat: off")),
    "all": ("media-playlist-repeat-symbolic", tr("Repeat: whole queue")),
    "one": ("media-playlist-repeat-song-symbolic", tr("Repeat: this song")),
}


def set_mode(button, active):
    if active:
        button.add_css_class("active-mode")
    else:
        button.remove_css_class("active-mode")


class PlayerBar(Gtk.CenterBox):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.add_css_class("player-bar")

        now = Gtk.Box(spacing=12)
        self.art = images.cover(64)
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.title = label(tr("Pick a song"), "title")
        self.artist = label("", "dim-label", "caption")
        for widget in (self.title, self.artist):
            widget.set_width_chars(20)
            widget.set_max_width_chars(20)
            texts.append(widget)
        self.fav = icon_button("non-starred-symbolic", "", self._toggle_favorite)
        for widget in (self.art, texts, self.fav):
            now.append(widget)

        middle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
                         valign=Gtk.Align.CENTER, hexpand=True, margin_start=12,
                         margin_end=12)
        buttons = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        self.shuffle = icon_button("media-playlist-shuffle-symbolic", tr("Shuffle (Ctrl+S)"),
                                   controller.toggle_shuffle)
        self.repeat = icon_button("media-playlist-repeat-symbolic", "", controller.cycle_repeat)
        self.play = Gtk.Button(tooltip_text=tr("Play / pause (Space)"), valign=Gtk.Align.CENTER)
        for name in ("circular", "play"):
            self.play.add_css_class(name)
        self.play.connect("clicked", lambda _: controller.toggle_pause())
        self.play_icon = Gtk.Stack()
        self.play_icon.add_named(Gtk.Image(icon_name="media-playback-start-symbolic"), "play")
        self.play_icon.add_named(Gtk.Image(icon_name="media-playback-pause-symbolic"), "pause")
        self.play_icon.add_named(Adw.Spinner(), "loading")
        self.play.set_child(self.play_icon)
        for widget in (
                self.shuffle,
                icon_button("media-skip-backward-symbolic", tr("Previous (Ctrl+←)"), controller.prev),
                self.play,
                icon_button("media-skip-forward-symbolic", tr("Next (Ctrl+→)"), controller.next),
                self.repeat):
            buttons.append(widget)

        progress = Gtk.Box(spacing=8)
        self.elapsed = label("0:00", "dim-label", "caption", "numeric")
        self.total = label("0:00", "dim-label", "caption", "numeric")
        self.seek = Gtk.Scale(hexpand=True, width_request=120)
        self.seek.set_range(0, 1)
        self.seek.connect("change-value", self._seek)
        for widget in (self.elapsed, self.seek, self.total):
            progress.append(widget)
        middle.append(buttons)
        middle.append(progress)

        end = Gtk.Box()
        self.volume_box = Gtk.Box(spacing=4, hexpand=True, halign=Gtk.Align.END)
        self.volume_box.append(Gtk.Image(icon_name="audio-volume-high-symbolic"))
        self.volume = Gtk.Scale(width_request=110)
        self.volume.set_range(0, 100)
        self.volume.set_value(controller.volume)
        self.volume.connect("value-changed", lambda s: controller.set_volume(s.get_value()))
        self.volume_box.append(self.volume)
        end.append(self.volume_box)

        # İki yan aynı genişlikte: orta bölüm şarkı adına göre kaymasın
        self.sides = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)
        self.sides.add_widget(now)
        self.sides.add_widget(end)

        self.set_start_widget(now)
        self.set_center_widget(middle)
        self.set_end_widget(end)
        self.end = end
        self.update_modes()
        self.update_track()

    def _seek(self, scale, scroll, value):
        self.controller.seek(value)
        return False

    def _toggle_favorite(self):
        if self.controller.current:
            self.controller.toggle_favorite(self.controller.current)

    def update_modes(self):
        queue = self.controller.queue
        set_mode(self.shuffle, queue.shuffle)
        icon, tooltip = REPEAT_UI[queue.repeat]
        self.repeat.set_icon_name(icon)
        self.repeat.set_tooltip_text(f"{tooltip} (Ctrl+R)")
        set_mode(self.repeat, queue.repeat != "off")

    def update_track(self):
        track = self.controller.current
        self.fav.set_sensitive(track is not None)
        if track:
            self.title.set_label(track.title)
            self.title.set_tooltip_text(track.title)
            self.artist.set_label(track.artist)
            images.show(self.art, track.thumb_url)
        self.update_favorite()
        self.update_state()

    def update_favorite(self):
        track = self.controller.current
        set_favorite_icon(self.fav, bool(track) and self.controller.store.is_favorite(track))

    def update_state(self):
        c = self.controller
        if c.loading:
            self.play_icon.set_visible_child_name("loading")
        else:
            self.play_icon.set_visible_child_name(
                "pause" if c.playing and not c.paused else "play")
        self.seek.set_range(0, max(c.duration, 1))
        self.seek.set_value(c.position)
        self.volume.set_value(c.volume)
        self.elapsed.set_label(format_time(c.position))
        self.total.set_label(format_time(c.duration))
