# Music

[English](README.md)

Terminaldeki `music` / `kplay` oynatıcısının pencereli hali (GTK4 + libadwaita).
Şarkı bilgisi Spotify'dan, ses `mpv` + `yt-dlp` ile YouTube'dan gelir.

## Kurulum

    ./install.sh            # menüye "Music", terminale music-gui ekler
    ./install.sh --uninstall

Gerekenler: python-gobject, gtk4, libadwaita, python-cairo, mpv, yt-dlp.
İsteğe bağlı: cava (görselleştirici).

## Kullanım

    music-gui                      # pencereyi aç
    music-gui tarkan kuzu kuzu     # aç ve ilk sonucu çal
    music-gui <spotify linki>      # parça, albüm ya da liste

- Arama sonucuna tıklayınca yalnız o şarkı çalar; `+` sıraya ekler.
- Liste, favori ve geçmişte tıklayınca oradan devam eder.
- Medya tuşları ve `playerctl -p kplaymusic` çalışır.
- Görselleştirici sistemdeki tüm sesi gösterir.

| Tuş | İş |
|---|---|
| Boşluk | Duraklat / devam |
| ← → | 5 sn geri / ileri |
| Ctrl + ← → | Önceki / sonraki |
| Ctrl + ↑ ↓ | Ses |
| Ctrl + F ya da / | Arama |
| Ctrl + S / Ctrl + R | Karıştır / tekrar |
| Ctrl + D | Çalan şarkıyı favorile |
| Ctrl + Q | Çık |

Kitaplık: `~/.local/share/kplay-gui/library.json`

Arayüz dili sistem diline göre seçilir (Türkçe ya da İngilizce).
Elle seçmek için: `KPLAY_LANG=en music-gui` (uygulama kapalıyken).

## Test

    python -m pytest
