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


def add_bundled_tools(roots, env=os.environ):
    """Paketle gelen mpv / yt-dlp (<kök>/bin) sistemdekilerden önce bulunsun."""
    for root in roots:
        tools = Path(root) / "bin"
        if tools.is_dir():
            env["PATH"] = str(tools) + os.pathsep + env.get("PATH", "")


def ui_language():
    """Ortam değişkeni olmayan sistemlerde (Windows) arayüz dili."""
    if not IS_WINDOWS:
        return "en"
    import ctypes
    primary = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
    return "tr" if primary == 0x1F else "en"
