# AppImage ve Windows paketleri için ortak PyInstaller tarifi
import os
import shutil
import sys
from pathlib import Path

root = Path(SPECPATH).parent
windows = sys.platform == "win32"
# Windows'ta "mpv" önce mpv.com'u bulur; o yalnızca bir konsol sarmalayıcısı
mpv = shutil.which("mpv.exe" if windows else "mpv")
assert mpv, "mpv bulunamadı"

a = Analysis(
    [str(root / "packaging" / "entry.py")],
    pathex=[str(root)],
    binaries=[(mpv, "bin")],
    datas=[(str(root / "kplay_gui" / "ui" / "style.css"), "kplay_gui/ui")],
    hiddenimports=["cairo", "gi._gi_cairo"],
    hooksconfig={"gi": {
        "module-versions": {"Gtk": "4.0", "Gdk": "4.0"},
        "icons": ["Adwaita"], "themes": ["Adwaita"], "languages": ["en", "tr"],
    }},
)

# Ekran kartı, ses ve pencere sistemi kütüphaneleri her zaman hedef sistemden gelmeli
HOST = ("libGL", "libEGL", "libGLX", "libGLdispatch", "libOpenGL", "libdrm", "libgbm",
        "libasound", "libwayland-", "libX11", "libxcb", "libstdc++",
        "libgcc_s", "libfontconfig", "libfreetype", "libharfbuzz")
if not windows:
    a.binaries = [b for b in a.binaries if not os.path.basename(b[0]).startswith(HOST)]

pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="Music", console=False,
          icon=str(root / "build" / "music.ico") if windows else None)
COLLECT(exe, a.binaries, a.datas, name="Music")
