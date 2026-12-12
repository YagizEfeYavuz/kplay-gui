# Music

[English](README.md)

Terminaldeki `music` / `kplay` oynatıcısının pencereli hali (GTK4 + libadwaita).
Şarkı bilgisi Spotify'dan, ses `mpv` + `yt-dlp` ile YouTube'dan gelir.

## Kurulum

Hazır paketler [sürümler sayfasında](../../releases):

| Dosya | Nerede |
|---|---|
| `music-gui_*_all.deb` | Debian 13, Ubuntu 24.04, Mint 22 ve sonrası: `sudo apt install ./music-gui_*.deb` |
| `Music-*-x86_64.AppImage` | diğer Linux dağıtımları: `chmod +x` ver, çalıştır |
| `Music-Setup-*.exe` | Windows 10/11, yalnız o kullanıcıya kurulur |

Windows kurucusu imzalı olmadığı için SmartScreen uyarı gösterebilir.
Windows'ta görselleştirici ve medya tuşu desteği henüz yok.

AppImage ve Windows kurucusu üçüncü taraf programlar içerir; bkz.
[THIRD-PARTY-NOTICES](packaging/THIRD-PARTY-NOTICES.txt).

### Kaynaktan (Linux)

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

Kitaplık: `~/.local/share/kplay-gui/library.json` (Windows: `%APPDATA%\kplay-gui`)

Lisans: [MIT](LICENSE)

Arayüz dili sistem diline göre seçilir (Türkçe ya da İngilizce).
Elle seçmek için: `KPLAY_LANG=en music-gui` (uygulama kapalıyken).

## Test

    python -m pytest
