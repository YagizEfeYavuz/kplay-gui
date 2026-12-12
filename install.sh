#!/bin/sh
# music-gui komutunu, menü girişini ve simgeyi kurar / installs command, menu entry and icon.
# Kaldırmak için / to remove: ./install.sh --uninstall
set -eu

case "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}" in
    tr*) kaldirildi="Kaldırıldı. Kitaplığın duruyor:"
         kuruldu="Kuruldu: uygulama menüsünde 'Music', terminalde 'music-gui [şarkı]'." ;;
    *)   kaldirildi="Removed. Your library is kept in:"
         kuruldu="Installed: 'Music' in your app menu, 'music-gui [song]' in the terminal." ;;
esac

proje=$(cd "$(dirname "$0")" && pwd)
veri=${XDG_DATA_HOME:-$HOME/.local/share}
komut=$HOME/.local/bin/music-gui
giris=$veri/applications/local.kplay.Music.desktop
simge=$veri/icons/hicolor/scalable/apps/local.kplay.Music.svg

if [ "${1:-}" = "--uninstall" ] || [ "${1:-}" = "--kaldir" ]; then
    rm -f "$komut" "$giris" "$simge"
    echo "$kaldirildi $veri/kplay-gui"
    exit 0
fi

mkdir -p "$(dirname "$komut")" "$(dirname "$giris")" "$(dirname "$simge")"

cat > "$komut" <<SON
#!/bin/sh
# yt-dlp ~/.local/bin altında; menüden açılınca PATH'te olmayabilir
PATH="\$HOME/.local/bin:\$PATH" PYTHONPATH="$proje" exec python3 -P -m kplay_gui "\$@"
SON
chmod +x "$komut"

cat > "$giris" <<SON
[Desktop Entry]
Type=Application
Name=Music
Comment=Search and play songs
Comment[tr]=Şarkı ara ve çal
Exec="$komut"
Icon=local.kplay.Music
Categories=AudioVideo;Audio;Player;
StartupWMClass=local.kplay.Music
Terminal=false
SON

cp "$proje/data/local.kplay.Music.svg" "$simge"
command -v update-desktop-database >/dev/null && update-desktop-database "$veri/applications" || true
echo "$kuruldu"
