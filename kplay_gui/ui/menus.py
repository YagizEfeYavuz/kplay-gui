"""Açılır menüler: şarkı satırındaki ⋮ ve uyku zamanlayıcısı."""

from gi.repository import Gtk

from ..i18n import tr
from .widgets import label

SLEEP_MINUTES = (15, 30, 60)


def _item(popover, text, action, checked=False):
    content = Gtk.Box(spacing=12)
    content.append(label(text, expand=True))
    if checked:
        content.append(Gtk.Image(icon_name="object-select-symbolic"))
    button = Gtk.Button(child=content)
    button.add_css_class("flat")

    def clicked(_):
        popover.popdown()
        action()

    button.connect("clicked", clicked)
    return button


def _menu(icon, tooltip, fill):
    """fill(box, popover) menü her açılışta yeniden doldurulurken çağrılır."""
    button = Gtk.MenuButton(icon_name=icon, tooltip_text=tooltip, valign=Gtk.Align.CENTER)
    button.add_css_class("flat")

    def create(menu_button):
        popover = Gtk.Popover()
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, width_request=200)
        fill(box, popover)
        popover.set_child(box)
        menu_button.set_popover(popover)

    button.set_create_popup_func(create)
    return button


def track_menu(controller, track):
    def fill(box, popover):
        box.append(_item(popover, tr("Play next"), lambda: controller.play_next(track)))
        box.append(label(tr("Add to list"), "dim-label", "caption", "menu-heading"))
        for item in controller.store.lists:
            name = item["name"]
            box.append(_item(popover, name,
                             lambda name=name: controller.add_to_list(name, track),
                             checked=any(t.key == track.key for t in item["tracks"])))
        entry = Gtk.Entry(placeholder_text=tr("New list (Enter)"))

        def create(widget):
            name = controller.create_list(widget.get_text())
            if name:
                popover.popdown()
                controller.add_to_list(name, track)

        entry.connect("activate", create)
        box.append(entry)

    return _menu("view-more-symbolic", tr("More"), fill)


def sleep_menu(controller):
    def fill(box, popover):
        box.append(label(tr("Sleep timer"), "dim-label", "caption", "menu-heading"))
        box.append(_item(popover, tr("Off"), lambda: controller.set_sleep(None),
                         checked=controller.sleep is None))
        for minutes in SLEEP_MINUTES:
            box.append(_item(popover, tr("{minutes} minutes").format(minutes=minutes),
                             lambda minutes=minutes: controller.set_sleep(minutes)))
        box.append(_item(popover, tr("After this song"), lambda: controller.set_sleep("track"),
                         checked=controller.sleep == "track"))

    return _menu("weather-clear-night-symbolic", tr("Sleep timer"), fill)
