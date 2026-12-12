# Music

[Türkçe](README.tr.md)

A small desktop music player for Linux (GTK4 + libadwaita), grown out of a
terminal script. Track details come from Spotify; the audio is streamed from
YouTube with `mpv` + `yt-dlp`. No Spotify account or API key is needed.

## Install

Ready-made packages are on the [releases page](../../releases):

| File | For |
|---|---|
| `music-gui_*_all.deb` | Debian 13, Ubuntu 24.04, Mint 22 or newer: `sudo apt install ./music-gui_*.deb` |
| `Music-*-x86_64.AppImage` | other Linux distributions: `chmod +x`, then run |
| `Music-Setup-*.exe` | Windows 10/11, installs for the current user |

The Windows installer is not code-signed, so SmartScreen may warn about it.
On Windows there is no visualizer and no media key support yet.

The AppImage and the Windows installer include third-party programs; see
[THIRD-PARTY-NOTICES](packaging/THIRD-PARTY-NOTICES.txt).

### From source (Linux)

    ./install.sh              # adds "Music" to the app menu and the music-gui command
    ./install.sh --uninstall

The installed command runs from this folder, so keep it where it is.

Requirements: python-gobject, gtk4, libadwaita, python-cairo, mpv, yt-dlp.
Optional: cava (visualizer).

## Usage

    music-gui                      # open the window
    music-gui daft punk one more time   # open and play the first result
    music-gui <spotify link>       # track, album or playlist

- Clicking a search result plays just that song; `+` adds it to the queue.
- In a playlist, favorites or history, playback continues from the clicked song.
- Media keys and `playerctl -p kplaymusic` work (MPRIS).
- Discord shows what you are listening to.
- The visualizer reacts to all system audio, not only this app.

| Key | Action |
|---|---|
| Space | Play / pause |
| ← → | Seek 5 s |
| Ctrl + ← → | Previous / next |
| Ctrl + ↑ ↓ | Volume |
| Ctrl + F or / | Search |
| Ctrl + S / Ctrl + R | Shuffle / repeat |
| Ctrl + D | Favorite the current song |
| Ctrl + Q | Quit |

The interface is in Turkish on Turkish systems and in English elsewhere.
To choose by hand: `KPLAY_LANG=en music-gui` (while the app is closed).

Library: `~/.local/share/kplay-gui/library.json` (Windows: `%APPDATA%\kplay-gui`)

License: [MIT](LICENSE)

## Tests

    python -m pytest
