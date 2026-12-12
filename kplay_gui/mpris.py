"""MPRIS: medya tuşları, playerctl ve çubuk (waybar vb.) denetimleri."""

from gi.repository import Gio, GLib

BUS_NAME = "org.mpris.MediaPlayer2.kplaymusic"
PATH = "/org/mpris/MediaPlayer2"
ROOT = "org.mpris.MediaPlayer2"
PLAYER = "org.mpris.MediaPlayer2.Player"
LOOP = {"off": "None", "all": "Playlist", "one": "Track"}

XML = f"""
<node>
  <interface name="{ROOT}">
    <method name="Raise"/><method name="Quit"/>
    <property name="CanQuit" type="b" access="read"/>
    <property name="CanRaise" type="b" access="read"/>
    <property name="HasTrackList" type="b" access="read"/>
    <property name="Identity" type="s" access="read"/>
    <property name="DesktopEntry" type="s" access="read"/>
    <property name="SupportedUriSchemes" type="as" access="read"/>
    <property name="SupportedMimeTypes" type="as" access="read"/>
  </interface>
  <interface name="{PLAYER}">
    <method name="Next"/><method name="Previous"/><method name="Pause"/>
    <method name="PlayPause"/><method name="Stop"/><method name="Play"/>
    <method name="Seek"><arg direction="in" type="x"/></method>
    <method name="SetPosition">
      <arg direction="in" type="o"/><arg direction="in" type="x"/>
    </method>
    <signal name="Seeked"><arg type="x"/></signal>
    <property name="PlaybackStatus" type="s" access="read"/>
    <property name="LoopStatus" type="s" access="readwrite"/>
    <property name="Rate" type="d" access="read"/>
    <property name="Shuffle" type="b" access="readwrite"/>
    <property name="Metadata" type="a{{sv}}" access="read"/>
    <property name="Volume" type="d" access="readwrite"/>
    <property name="Position" type="x" access="read"/>
    <property name="MinimumRate" type="d" access="read"/>
    <property name="MaximumRate" type="d" access="read"/>
    <property name="CanGoNext" type="b" access="read"/>
    <property name="CanGoPrevious" type="b" access="read"/>
    <property name="CanPlay" type="b" access="read"/>
    <property name="CanPause" type="b" access="read"/>
    <property name="CanSeek" type="b" access="read"/>
    <property name="CanControl" type="b" access="read"/>
  </interface>
</node>
"""


class Mpris:
    def __init__(self, controller, connection, on_raise, on_quit):
        self.controller = controller
        self.connection = connection
        self.on_raise = on_raise
        self.on_quit = on_quit
        self._sent = {}
        self._last_position = 0.0
        self._ids = [
            connection.register_object(PATH, interface, self._call, self._get, self._set)
            for interface in Gio.DBusNodeInfo.new_for_xml(XML).interfaces
        ]
        self._name = Gio.bus_own_name_on_connection(
            connection, BUS_NAME, Gio.BusNameOwnerFlags.NONE, None, None)
        controller.subscribe(self._on_event)

    def close(self):
        Gio.bus_unown_name(self._name)
        for registration in self._ids:
            self.connection.unregister_object(registration)
        self._ids = []

    def _track_path(self):
        return f"/local/kplay/track/{max(self.controller.queue.index, 0)}"

    def _metadata(self):
        c = self.controller
        track = c.current
        if not track:
            return {}
        data = {
            "mpris:trackid": GLib.Variant("o", self._track_path()),
            "mpris:length": GLib.Variant("x", int(c.duration * 1e6)),
            "xesam:title": GLib.Variant("s", track.title),
            "xesam:artist": GLib.Variant("as", [track.artist]),
            "xesam:url": GLib.Variant("s", track.url),
        }
        if track.thumb_url:
            data["mpris:artUrl"] = GLib.Variant("s", track.thumb_url)
        return data

    def _player_properties(self):
        c = self.controller
        status = "Stopped" if not c.playing else "Paused" if c.paused else "Playing"
        has_track = c.current is not None
        return {
            "PlaybackStatus": GLib.Variant("s", status),
            "LoopStatus": GLib.Variant("s", LOOP[c.queue.repeat]),
            "Shuffle": GLib.Variant("b", c.queue.shuffle),
            "Metadata": GLib.Variant("a{sv}", self._metadata()),
            "Volume": GLib.Variant("d", c.volume / 100),
            "CanGoNext": GLib.Variant("b", has_track),
            "CanGoPrevious": GLib.Variant("b", has_track),
            "CanPlay": GLib.Variant("b", has_track),
            "CanPause": GLib.Variant("b", has_track),
            "CanSeek": GLib.Variant("b", has_track),
        }

    def _get(self, connection, sender, path, interface, name):
        if interface == ROOT:
            return {
                "CanQuit": GLib.Variant("b", True),
                "CanRaise": GLib.Variant("b", True),
                "HasTrackList": GLib.Variant("b", False),
                "Identity": GLib.Variant("s", "Music"),
                "DesktopEntry": GLib.Variant("s", "local.kplay.Music"),
                "SupportedUriSchemes": GLib.Variant("as", []),
                "SupportedMimeTypes": GLib.Variant("as", []),
            }.get(name)
        if name == "Position":
            return GLib.Variant("x", int(self.controller.position * 1e6))
        if name in ("Rate", "MinimumRate", "MaximumRate"):
            return GLib.Variant("d", 1.0)
        if name == "CanControl":
            return GLib.Variant("b", True)
        return self._player_properties().get(name)

    def _set(self, connection, sender, path, interface, name, value):
        c = self.controller
        if name == "Volume":
            c.set_volume(round(value.get_double() * 100))
        elif name == "Shuffle" and value.get_boolean() != c.queue.shuffle:
            c.toggle_shuffle()
        elif name == "LoopStatus":
            for _ in range(len(LOOP)):
                if LOOP[c.queue.repeat] == value.get_string():
                    break
                c.cycle_repeat()
        return True

    def _call(self, connection, sender, path, interface, method, params, invocation):
        c = self.controller
        if method == "Seek":
            c.seek(max(c.position + params[0] / 1e6, 0))
        elif method == "SetPosition":
            if params[0] == self._track_path():
                c.seek(params[1] / 1e6)
        else:
            action = {
                "Raise": self.on_raise, "Quit": self.on_quit,
                "Next": c.next, "Previous": c.prev, "PlayPause": c.toggle_pause,
                "Play": c.resume, "Pause": c.pause, "Stop": c.stop,
            }.get(method)
            if action:
                action()
        invocation.return_value(None)

    def _emit(self, interface, signal, params):
        try:
            self.connection.emit_signal(None, PATH, interface, signal, params)
        except GLib.Error:
            pass

    def _on_event(self, event, *args):
        c = self.controller
        # Sarma olduysa dinleyicilere bildir (konum normalde yayınlanmaz)
        if event == "state":
            if abs(c.position - self._last_position) > 2:
                self._emit(PLAYER, "Seeked", GLib.Variant("(x)", (int(c.position * 1e6),)))
            self._last_position = c.position
        changed = {name: value for name, value in self._player_properties().items()
                   if self._sent.get(name) != value}
        if changed:
            self._sent.update(changed)
            self._emit("org.freedesktop.DBus.Properties", "PropertiesChanged",
                       GLib.Variant("(sa{sv}as)", (PLAYER, changed, [])))
