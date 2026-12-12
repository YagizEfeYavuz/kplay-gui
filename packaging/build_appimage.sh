#!/bin/sh
# dist/Music-<sürüm>-x86_64.AppImage üretir. Ubuntu 24.04 üzerinde çalıştırılır;
# PyInstaller kurulu bir ortam (PYINSTALLER) ve mpv gerekir.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' kplay_gui/__init__.py)
rm -rf build dist/Music dist/AppDir
"${PYINSTALLER:-pyinstaller}" --noconfirm --log-level WARN packaging/music.spec

curl -fsSL -o dist/Music/_internal/bin/yt-dlp \
    https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux
chmod 755 dist/Music/_internal/bin/yt-dlp

appdir=dist/AppDir
mkdir -p "$appdir/usr/lib"
cp -a dist/Music "$appdir/usr/lib/music"
cp packaging/local.kplay.Music.desktop data/local.kplay.Music.svg "$appdir/"
sed -i 's/^Exec=.*/Exec=AppRun/' "$appdir/local.kplay.Music.desktop"
cat > "$appdir/AppRun" <<'SON'
#!/bin/sh
here=$(dirname "$(readlink -f "$0")")
exec "$here/usr/lib/music/Music" "$@"
SON
chmod 755 "$appdir/AppRun"

curl -fsSL -o build/appimagetool \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x build/appimagetool
ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 build/appimagetool "$appdir" \
    "dist/Music-${version}-x86_64.AppImage"
