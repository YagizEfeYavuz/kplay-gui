#!/bin/sh
# dist/Music-Setup-<sürüm>.exe üretir. MSYS2 UCRT64 kabuğunda çalıştırılır.
set -eu
cd "$(dirname "$0")/.."
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' kplay_gui/__init__.py)
rm -rf build dist/Music
mkdir -p build dist

rsvg-convert -w 256 -h 256 data/local.kplay.Music.svg -o build/music.png
python packaging/make_ico.py build/music.png build/music.ico
# --clean build/music.ico dosyasını silmesin diye kullanılmıyor
pyinstaller --noconfirm --log-level WARN packaging/music.spec

curl -fsSL -o dist/Music/_internal/bin/yt-dlp.exe \
    https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp.exe
cp LICENSE packaging/THIRD-PARTY-NOTICES.txt dist/Music/_internal/
mkdir -p dist/Music/_internal/certs
cp "$MINGW_PREFIX/etc/ssl/certs/ca-bundle.crt" dist/Music/_internal/certs/

makensis -DVERSION="$version" -DSOURCE="$(cygpath -w "$PWD/dist/Music")" \
    -DOUTPUT="$(cygpath -w "$PWD/dist/Music-Setup-$version.exe")" \
    -DICON="$(cygpath -w "$PWD/build/music.ico")" packaging/installer.nsi
