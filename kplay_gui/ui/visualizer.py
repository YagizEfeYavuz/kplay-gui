"""Müzikle hareket eden çubuklar."""

import shutil

from gi.repository import GLib, Gtk

from ..cava import CavaReader

MAUVE = (0xCB / 255, 0xA6 / 255, 0xF7 / 255)
BLUE = (0x89 / 255, 0xB4 / 255, 0xFA / 255)


class Visualizer(Gtk.DrawingArea):
    def __init__(self):
        super().__init__(height_request=36, hexpand=True)
        self.add_css_class("visualizer")
        self.set_visible(shutil.which("cava") is not None)
        self.frame = []
        self.active = False
        self._pending = False
        self.reader = CavaReader(self._from_thread)
        self.set_draw_func(self._draw)

    def set_active(self, active):
        if active == self.active:
            return
        self.active = active
        if active:
            self.reader.start()
        else:
            self.reader.stop()
            self.frame = []
            self.queue_draw()

    def _from_thread(self, frame):
        self.frame = frame
        if not self._pending:
            self._pending = True
            GLib.idle_add(self._redraw)

    def _redraw(self):
        self._pending = False
        if self.active:
            self.queue_draw()
        return False

    def _draw(self, _, cr, width, height):
        if not self.active or not self.frame:
            return
        pad = 16
        step = (width - 2 * pad) / len(self.frame)
        for i, value in enumerate(self.frame):
            mix = i / max(len(self.frame) - 1, 1)
            cr.set_source_rgb(*(a + (b - a) * mix for a, b in zip(MAUVE, BLUE)))
            bar = max(2.0, value * height)
            cr.rectangle(pad + i * step, height - bar, max(step - 3, 1), bar)
            cr.fill()
