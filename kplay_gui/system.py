"""İşletim sistemine göre değişen her şey."""

import os
import subprocess
import sys
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

# Windows'ta mpv ve yt-dlp çalışırken siyah konsol penceresi açılmasın
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def data_dir(env=os.environ, windows=IS_WINDOWS):
    name = "APPDATA" if windows else "XDG_DATA_HOME"
    fallback = Path.home() / ("AppData/Roaming" if windows else ".local/share")
    return Path(env.get(name) or fallback) / "kplay-gui"


def config_dir(env=os.environ, windows=IS_WINDOWS):
    name = "APPDATA" if windows else "XDG_CONFIG_HOME"
    fallback = Path.home() / ("AppData/Roaming" if windows else ".config")
    return Path(env.get(name) or fallback) / "kplay-gui"


def runtime_path(filename, env=os.environ):
    import tempfile
    return os.path.join(env.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), filename)


def mpv_address(env=os.environ, windows=IS_WINDOWS):
    if windows:
        return r"\\.\pipe\kplay-gui-mpv"
    return runtime_path("kplay-gui-mpv.sock", env)


def discord_address(env=os.environ, windows=IS_WINDOWS, uid=None):
    if windows:
        return r"\\.\pipe\discord-ipc-0"
    base = env.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid() if uid is None else uid}"
    return f"{base}/discord-ipc-0"


def add_bundled_tools(roots, env=os.environ, windows=IS_WINDOWS):
    """Paketle gelen mpv / yt-dlp (<kök>/bin) sistemdekilerden önce bulunsun."""
    for root in roots:
        tools = Path(root) / "bin"
        if tools.is_dir():
            # Windows'ta mpv.exe, DLL'lerini paket kökünden PATH yoluyla bulur
            added = [str(tools), str(root)] if windows else [str(tools)]
            env["PATH"] = os.pathsep.join([*added, env.get("PATH", "")])


HOST_CERTIFICATES = (
    "/etc/ssl/certs/ca-certificates.crt",  # Debian, Ubuntu, Arch
    "/etc/pki/tls/certs/ca-bundle.crt",  # Fedora
    "/etc/ssl/ca-bundle.pem",  # openSUSE
    "/etc/ssl/cert.pem",
)


def use_certificates(root, env=os.environ, host=HOST_CERTIFICATES):
    """Paketteki Python, derlendiği sistemin sertifika yolunu arar; doğrusunu göster."""
    if env.get("SSL_CERT_FILE"):
        return
    for path in (Path(root) / "certs" / "ca-bundle.crt", *map(Path, host)):
        if path.is_file():
            env["SSL_CERT_FILE"] = str(path)
            return


def host_env(env=os.environ, frozen=getattr(sys, "frozen", False)):
    """Sistemdeki programlar (cava) paketteki kütüphaneleri yüklemesin."""
    env = dict(env)
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is not None:
        env["LD_LIBRARY_PATH"] = original
    elif frozen:
        env.pop("LD_LIBRARY_PATH", None)
    return env


_claimed = []  # mutex tutamaçları süreç boyunca açık kalmalı


def claim_instance(name):
    """Windows'ta D-Bus olmadığı için: aynı adla ikinci kez açıldıysa False."""
    if not IS_WINDOWS:
        return True
    import ctypes
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = kernel32.CreateMutexW(None, False, name)
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        return False
    _claimed.append(handle)
    return True


def focus_window(title):
    import ctypes
    user32 = ctypes.windll.user32
    handle = user32.FindWindowW(None, title)
    if handle:
        user32.ShowWindow(handle, 9)  # SW_RESTORE
        user32.SetForegroundWindow(handle)


def ui_language():
    """Ortam değişkeni olmayan sistemlerde (Windows) arayüz dili."""
    if not IS_WINDOWS:
        return "en"
    import ctypes
    primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    return "tr" if primary == 0x1F else "en"
