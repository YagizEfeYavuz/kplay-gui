"""Arayüz dili: sistem Türkçeyse Türkçe, değilse İngilizce.

KPLAY_LANG=en ya da KPLAY_LANG=tr ile elle seçilebilir.
"""

import os

from . import system


def detect(env, fallback="en"):
    for name in ("KPLAY_LANG", "LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        if env.get(name):
            return "tr" if env[name].lower().startswith("tr") else "en"
    return fallback


language = detect(os.environ, system.ui_language())


def set_language(code):
    global language
    language = code


def tr(text):
    """text İngilizce metindir."""
    return TURKISH.get(text, text) if language == "tr" else text


TURKISH = {
    'Delete “{name}”?':
        '“{name}” silinsin mi?',
    'The songs stay in your history and favorites.':
        'Şarkılar geçmiş ve favorilerinde kalır.',
    'Cancel':
        'Vazgeç',
    'Play next':
        'Sıradaki olarak çal',
    'Add to list':
        'Listeye ekle',
    'New list (Enter)':
        'Yeni liste (Enter)',
    'More':
        'Diğer',
    'Sleep timer':
        'Uyku zamanlayıcısı',
    'Off':
        'Kapalı',
    '{minutes} minutes':
        '{minutes} dakika',
    'After this song':
        'Bu şarkı bitince',
    'Radio: keep playing similar songs (Ctrl+M)':
        'Radyo: benzer şarkılarla devam et (Ctrl+M)',
    'Delete list':
        'Listeyi sil',
    'My lists':
        'Listelerim',
    'Spotify playlists':
        'Spotify listeleri',
    'This list is empty':
        'Bu liste boş',
    'Add songs from the ⋮ menu':
        '⋮ menüsünden şarkı ekle',
    'Remove from list':
        'Listeden çıkar',
    '{count} songs':
        '{count} şarkı',
    'Listen on Spotify':
        "Spotify'da Dinle",
    'Listen on YouTube Music':
        "YouTube Music'te Dinle",
    'Discord connection closed':
        'Discord bağlantısı kapandı',
    'Remove from favorites':
        'Favorilerden çıkar',
    'Add to favorites':
        'Favorilere ekle',
    'Add to queue':
        'Sıraya ekle',
    'Remove from queue':
        'Sıradan çıkar',
    'Repeat: off':
        'Tekrar: kapalı',
    'Repeat: whole queue':
        'Tekrar: tüm sıra',
    'Repeat: this song':
        'Tekrar: bu şarkı',
    'Pick a song':
        'Bir şarkı seç',
    'Shuffle (Ctrl+S)':
        'Karıştır (Ctrl+S)',
    'Play / pause (Space)':
        'Oynat / duraklat (Boşluk)',
    'Previous (Ctrl+←)':
        'Önceki (Ctrl+←)',
    'Next (Ctrl+→)':
        'Sonraki (Ctrl+→)',
    'Favorites':
        'Favoriler',
    'No favorites yet':
        'Henüz favori yok',
    'History':
        'Geçmiş',
    'Nothing played yet':
        'Henüz bir şey çalmadın',
    'Could not start mpv':
        'mpv başlatılamadı',
    'yt-dlp was not found':
        'yt-dlp bulunamadı',
    'The search timed out':
        'Arama zaman aşımına uğradı',
    'Search failed; check your internet connection':
        'Arama başarısız oldu; internet bağlantını kontrol et',
    'Spotify Playlist':
        'Spotify Çalma Listesi',
    'Search':
        'Ara',
    'Type a song name or paste a Spotify link':
        'Şarkı adı yaz ya da Spotify linki yapıştır',
    'Play all':
        'Tümünü çal',
    'Save to playlists':
        'Listelere kaydet',
    'What do you want to hear?':
        'Ne dinlemek istersin?',
    'A song name, or a Spotify track, album or playlist link':
        'Şarkı adı ya da Spotify parça, albüm, liste linki',
    'Could not read the Spotify link (the playlist may be private)':
        'Spotify linki okunamadı (gizli liste olabilir)',
    'No results':
        'Sonuç bulunamadı',
    'Added to playlists':
        'Listelere eklendi',
    'Queue':
        'Sıra',
    'The queue is empty':
        'Sıra boş',
    'Add songs with the + next to them':
        'Şarkıların yanındaki + ile ekleyebilirsin',
    'Clear':
        'Temizle',
    'Remove everything except the current song':
        'Çalan şarkı dışındakileri kaldır',
    'Playlists':
        'Listeler',
    'Back to playlists':
        'Listelere dön',
    'Add a Spotify playlist or album link (Enter)':
        'Spotify liste ya da albüm linki ekle (Enter)',
    'Could not open the playlist':
        'Liste açılamadı',
    'That is not a Spotify link':
        'Bu bir Spotify linki değil',
    'Could not read the playlist (it may be private)':
        'Liste okunamadı (gizli liste olabilir)',
    'Remove playlist':
        'Listeyi kaldır',
    'Could not play “{title}”':
        '“{title}” çalınamadı',
}
