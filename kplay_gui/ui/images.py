"""Kapakları arka planda indirir, kare kırpar ve önbellekte tutar."""

import urllib.request
from concurrent.futures import ThreadPoolExecutor

from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk

from ..spotify import get_spotify_oembed_thumb

PLACEHOLDER = "audio-x-generic-symbolic"
_pool = ThreadPoolExecutor(max_workers=4)
_lookup_pool = ThreadPoolExecutor(max_workers=3)
_cache = {}
_lookups = {}  # şarkı linki -> kapak adresi


def _download(url, size):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        data = resp.read()
    stream = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(data))
    pixbuf = GdkPixbuf.Pixbuf.new_from_stream(stream, None)
    side = min(pixbuf.get_width(), pixbuf.get_height())
    square = pixbuf.new_subpixbuf((pixbuf.get_width() - side) // 2,
                                  (pixbuf.get_height() - side) // 2, side, side)
    square = square.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
    fmt = (Gdk.MemoryFormat.R8G8B8A8 if square.get_has_alpha()
           else Gdk.MemoryFormat.R8G8B8)
    return Gdk.MemoryTexture.new(size, size, fmt, square.read_pixel_bytes(),
                                 square.get_rowstride())


def _apply(image, url, texture):
    _cache[url] = texture
    if image.cover_url == url:  # satır bu arada başka kapağa geçmiş olabilir
        image.set_from_paintable(texture)
    return False


def _work(image, url, size):
    try:
        texture = _download(url, size)
    except (OSError, ValueError, GLib.Error):
        return
    GLib.idle_add(_apply, image, url, texture)


def cover(size):
    image = Gtk.Image.new_from_icon_name(PLACEHOLDER)
    image.set_pixel_size(size)
    image.add_css_class("cover")
    image.set_overflow(Gtk.Overflow.HIDDEN)
    image.cover_url = ""
    return image


def show(image, url):
    if url == image.cover_url:
        return
    image.cover_url = url
    if url in _cache:
        image.set_from_paintable(_cache[url])
        return
    image.set_from_icon_name(PLACEHOLDER)
    if url:
        _pool.submit(_work, image, url, image.get_pixel_size() * 2)


def show_track(image, track):
    """Kapağı olmayan Spotify liste şarkıları için adresi sonradan bulur."""
    if not track.thumb_url and track.url in _lookups:
        track.thumb_url = _lookups[track.url]
    if track.thumb_url or "open.spotify.com/track/" not in track.url:
        show(image, track.thumb_url)
        return
    image.cover_url = None
    image.set_from_icon_name(PLACEHOLDER)

    def found(url):
        _lookups[track.url] = url
        track.thumb_url = track.thumb_url or url
        if image.cover_url is None:
            show(image, track.thumb_url)
        return False

    def work():
        url = get_spotify_oembed_thumb(track.url)
        if url:
            GLib.idle_add(found, url)

    _lookup_pool.submit(work)


def shutdown():
    for pool in (_pool, _lookup_pool):
        pool.shutdown(wait=False, cancel_futures=True)
