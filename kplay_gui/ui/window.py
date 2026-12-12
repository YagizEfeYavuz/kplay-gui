"""Ana pencere: sol menü, sayfalar, görselleştirici ve oynatma çubuğu."""

from gi.repository import Adw, Gdk, GLib, Gtk

from ..i18n import tr
from .pages import LibraryPage, PlaylistsPage, QueuePage, SearchPage
from .player_bar import PlayerBar
from .visualizer import Visualizer
from .widgets import label


class MusicWindow(Adw.ApplicationWindow):
    def __init__(self, app, controller, run_task):
        super().__init__(application=app, title="Music", default_width=1100,
                         default_height=720, width_request=560, height_request=420)
        self.controller = controller
        self.toasts = Adw.ToastOverlay()

        store = controller.store
        self.search = SearchPage(controller, run_task, self.toast)
        pages = [
            ("system-search-symbolic", self.search),
            ("view-list-symbolic", QueuePage(controller)),
            ("starred-symbolic", LibraryPage(
                controller, tr("Favorites"), lambda: store.favorites,
                "non-starred-symbolic", tr("No favorites yet"))),
            ("document-open-recent-symbolic", LibraryPage(
                controller, tr("History"), lambda: store.history,
                "document-open-recent-symbolic", tr("Nothing played yet"))),
            ("folder-music-symbolic", PlaylistsPage(controller, run_task, self.toast)),
        ]
        self.pages = [page for _, page in pages]

        self.stack = Gtk.Stack(hexpand=True, vexpand=True)
        self.menu = Gtk.ListBox()
        self.menu.add_css_class("navigation-sidebar")
        self.menu_labels = []
        for i, (icon, page) in enumerate(pages):
            self.stack.add_named(page, str(i))
            row_box = Gtk.Box(spacing=12, tooltip_text=page.heading.get_label())
            row_box.append(Gtk.Image(icon_name=icon))
            text = label(page.heading.get_label())
            self.menu_labels.append(text)
            row_box.append(text)
            self.menu.append(row_box)
        self.menu.connect("row-selected", self._show_page)
        self.menu.select_row(self.menu.get_row_at_index(0))

        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        sidebar.add_css_class("sidebar")
        brand = Gtk.Box(spacing=10)
        brand.add_css_class("brand")
        brand.append(Gtk.Image(icon_name="audio-x-generic-symbolic", pixel_size=22))
        brand_text = label("Music", "title-2")
        brand_text.set_width_chars(9)
        brand.append(brand_text)
        self.menu_labels.append(brand_text)
        sidebar.append(brand)
        sidebar.append(self.menu)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        header = Adw.HeaderBar(show_title=False)
        header.add_css_class("flat")
        content.append(header)
        content.append(self.stack)

        upper = Gtk.Box(vexpand=True)
        upper.append(sidebar)
        upper.append(content)

        self.bar = PlayerBar(controller)
        self.visualizer = Visualizer()
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for widget in (upper, self.visualizer, self.bar):
            root.append(widget)
        self.toasts.set_child(root)
        self.set_content(self.toasts)

        narrow = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 900px"))
        for text in self.menu_labels:
            narrow.add_setter(text, "visible", False)
        narrow.add_setter(self.bar.volume_box, "visible", False)
        for text in (self.bar.title, self.bar.artist):
            narrow.add_setter(text, "width-chars", 10)
            narrow.add_setter(text, "max-width-chars", 10)
        self.add_breakpoint(narrow)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._key)
        self.add_controller(keys)

        controller.subscribe(self._on_event)
        self.search.entry.grab_focus()

    def _show_page(self, _, row):
        if row:
            self.stack.set_visible_child_name(str(row.get_index()))

    def show_search(self):
        self.menu.select_row(self.menu.get_row_at_index(0))

    def toast(self, message):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(message), timeout=4))

    def _key(self, _, keyval, code, state):
        c = self.controller
        focus = self.get_focus()
        typing = isinstance(focus, Gtk.Editable)
        if state & Gdk.ModifierType.CONTROL_MASK:
            actions = {
                Gdk.KEY_f: self.focus_search,
                Gdk.KEY_k: self.focus_search,
                Gdk.KEY_q: self.get_application().quit,
                Gdk.KEY_s: c.toggle_shuffle,
                Gdk.KEY_r: c.cycle_repeat,
                Gdk.KEY_m: c.toggle_radio,
                Gdk.KEY_d: lambda: c.current and c.toggle_favorite(c.current),
            }
            if not typing:  # yazarken Ctrl+ok imleci kelime kelime taşır
                actions.update({
                    Gdk.KEY_Right: c.next,
                    Gdk.KEY_Left: c.prev,
                    Gdk.KEY_Up: lambda: c.set_volume(c.volume + 5),
                    Gdk.KEY_Down: lambda: c.set_volume(c.volume - 5),
                })
        elif typing:
            if keyval == Gdk.KEY_Escape:
                self.set_focus(None)
                return True
            return False
        else:
            actions = {Gdk.KEY_space: c.toggle_pause, Gdk.KEY_slash: self.focus_search}
            if not isinstance(focus, Gtk.Scale):
                actions.update({
                    Gdk.KEY_Right: lambda: c.seek(min(c.position + 5, c.duration)),
                    Gdk.KEY_Left: lambda: c.seek(max(c.position - 5, 0)),
                })
        action = actions.get(keyval)
        if not action:
            return False
        action()
        return True

    def focus_search(self):
        self.show_search()
        self.search.entry.grab_focus()

    def _on_event(self, event, *args):
        if event == "error":
            self.toast(args[0])
            return
        if event == "track":
            self.bar.update_track()
        elif event == "state":
            self.bar.update_state()
        elif event == "library":
            self.bar.update_favorite()
        elif event == "queue":
            self.bar.update_modes()
        if event in ("track", "state"):
            self.visualizer.set_active(self.controller.playing and not self.controller.paused)
        if event != "state":
            for page in self.pages:
                page.on_event(event)

    def close_visualizer(self):
        self.visualizer.set_active(False)
