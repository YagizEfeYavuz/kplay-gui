# Music

[Türkçe](README.tr.md)

A small desktop music player for Linux (GTK4 + libadwaita), grown out of a
terminal script. Track details come from Spotify; the audio is streamed from
YouTube with `mpv` + `yt-dlp`. No Spotify account or API key is needed.

![Search](docs/screenshots/search.png)
![Queue](docs/screenshots/queue.png)

## Features

- Search and pick a result, or paste a Spotify track, album or playlist link
- Queue with shuffle, repeat and "play next"
- **Radio:** when the queue runs out, keep going with similar songs
- Favorites, history, your own playlists and saved Spotify links
- Picks up where you left off after a restart
- Sleep timer (15 / 30 / 60 minutes, or after the current song)
- Discord status, visualizer, media keys (Linux), English and Turkish interface

## Install

Ready-made packages are on the [releases page](../../releases):

| File | For |
|---|---|
| `music-gui_*_all.deb` | Debian 13, Ubuntu 24.04, Mint 22 or newer: `sudo apt install ./music-gui_*.deb` |
| `Music-*-x86_64.AppImage` | other distributions with glibc 2.39+ (Fedora 40+, Arch, ...): `chmod +x`, then run |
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
- The `⋮` menu on a song has "Play next" and your playlists.
- Media keys and `playerctl -p kplaymusic` work (MPRIS).
- The visualizer reacts to all system audio, not only this app.

| Key | Action |
|---|---|
| Space | Play / pause |
| ← → | Seek 5 s |
| Ctrl + ← → | Previous / next |
| Ctrl + ↑ ↓ | Volume |
| Ctrl + F or / | Search |
| Ctrl + S / Ctrl + R | Shuffle / repeat |
| Ctrl + M | Radio on / off |
| Ctrl + D | Favorite the current song |
| Ctrl + Q | Quit |

The interface is in Turkish on Turkish systems and in English elsewhere.
To choose by hand: `KPLAY_LANG=en music-gui` (while the app is closed).

Library: `~/.local/share/kplay-gui/library.json` (Windows: `%APPDATA%\kplay-gui`)

License: [MIT](LICENSE)

This is a personal project. It is not affiliated with or endorsed by Spotify,
YouTube or Discord. Use it in line with their terms and the law where you live.

## Tests

    python -m pytest
