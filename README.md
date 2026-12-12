# Music

[Türkçe](README.tr.md)

A small desktop music player for Linux (GTK4 + libadwaita), grown out of a
terminal script. Track details come from Spotify; the audio is streamed from
YouTube with `mpv` + `yt-dlp`. No Spotify account or API key is needed.

## Install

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

Library: `~/.local/share/kplay-gui/library.json`

## Tests

    python -m pytest
