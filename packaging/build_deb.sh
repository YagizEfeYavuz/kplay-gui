#!/bin/sh
# dist/music-gui_<sürüm>_all.deb üretir (Debian 13 / Ubuntu 24.04 ve sonrası)
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' kplay_gui/__init__.py)
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
chmod 755 "$stage"

lib=$stage/usr/lib/music-gui
mkdir -p "$lib/bin" "$stage/usr/bin" "$stage/DEBIAN" "$stage/usr/share/applications" \
    "$stage/usr/share/icons/hicolor/scalable/apps" "$stage/usr/share/doc/music-gui" dist

cp -r kplay_gui "$lib/"
find "$lib" -name __pycache__ -exec rm -rf {} +
# Dağıtımların yt-dlp'si YouTube için eski kalıyor: güncel sürümü paketle
curl -fsSL -o "$lib/bin/yt-dlp" https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp
chmod 755 "$lib/bin/yt-dlp"

cat > "$stage/usr/bin/music-gui" <<'SON'
#!/bin/sh
PYTHONPATH=/usr/lib/music-gui exec python3 -P -m kplay_gui "$@"
SON
chmod 755 "$stage/usr/bin/music-gui"

cp packaging/local.kplay.Music.desktop "$stage/usr/share/applications/"
cp data/local.kplay.Music.svg "$stage/usr/share/icons/hicolor/scalable/apps/"
mkdir -p "$stage/usr/share/metainfo"
cp data/local.kplay.Music.metainfo.xml "$stage/usr/share/metainfo/"
cp LICENSE "$stage/usr/share/doc/music-gui/copyright"
cp packaging/THIRD-PARTY-NOTICES.txt "$stage/usr/share/doc/music-gui/"

cat > "$stage/DEBIAN/control" <<SON
Package: music-gui
Version: $version
Architecture: all
Maintainer: $(git log -1 --format='%an <%ae>')
Section: sound
Priority: optional
Depends: python3 (>= 3.11), python3-gi, python3-gi-cairo, gir1.2-gtk-4.0 (>= 4.14), gir1.2-adw-1 (>= 1.5), gir1.2-gdkpixbuf-2.0, mpv
Recommends: cava
Description: Small GTK4 music player
 Search a song or paste a Spotify link. Track details come from Spotify,
 audio is streamed from YouTube with mpv and yt-dlp.
SON

dpkg-deb --root-owner-group --build "$stage" "dist/music-gui_${version}_all.deb"
