import os
import sys
import threading

import pytest

from kplay_gui import i18n, ipc, system


def test_addresses_are_sockets_on_linux_and_named_pipes_on_windows():
    env = {"XDG_RUNTIME_DIR": "/run/user/7"}
    assert system.mpv_address(env, windows=False) == os.path.join("/run/user/7", "kplay-gui-mpv.sock")
    assert system.mpv_address(env, windows=True, pid=1) == r"\\.\pipe\kplay-gui-mpv-1"
    assert system.discord_address(env, windows=False, uid=7) == "/run/user/7/discord-ipc-0"
    assert system.discord_address(env, windows=True) == r"\\.\pipe\discord-ipc-0"


def test_library_lives_in_the_platform_data_folder():
    assert system.data_dir({"XDG_DATA_HOME": "/d"}, windows=False).as_posix() == "/d/kplay-gui"
    assert system.data_dir({"APPDATA": "/a"}, windows=True).as_posix() == "/a/kplay-gui"


def test_bundled_tools_come_first_on_path(tmp_path):
    env = {"PATH": "/usr/bin"}
    (tmp_path / "bin").mkdir()
    system.add_bundled_tools([tmp_path / "yok", tmp_path], env, windows=False)
    assert env["PATH"].split(os.pathsep) == [str(tmp_path / "bin"), "/usr/bin"]


def test_system_language_is_used_when_no_variable_is_set():
    assert i18n.detect({}, fallback="tr") == "tr"
    assert i18n.detect({"LANG": "en_US.UTF-8"}, fallback="tr") == "en"


def echo_server(tmp_path):
    """(adres, iş parçacığı): gelen ilk mesajı geri yollayıp kapanır."""
    if sys.platform == "win32":
        from multiprocessing.connection import Listener
        address = rf"\\.\pipe\kplay-test-{os.getpid()}-{tmp_path.name}"
        server = Listener(address, family="AF_PIPE")

        def serve():
            with server, server.accept() as conn:
                conn.send_bytes(conn.recv_bytes())
    else:
        import socket
        address = str(tmp_path / "echo.sock")
        server = socket.socket(socket.AF_UNIX)
        server.bind(address)
        server.listen(1)

        def serve():
            with server:
                conn, _ = server.accept()
                with conn:
                    conn.sendall(conn.recv(1024))

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    return address, thread


def test_ipc_sends_receives_and_sees_the_other_side_close(tmp_path):
    address, thread = echo_server(tmp_path)
    conn = ipc.connect(address, timeout=3)
    conn.sendall(b"merhaba\n")
    assert conn.recv(1024) == b"merhaba\n"
    thread.join(3)
    assert conn.recv(1024) == b""
    conn.close()


def test_ipc_connect_fails_when_nobody_listens(tmp_path):
    address = r"\\.\pipe\kplay-yok" if sys.platform == "win32" else str(tmp_path / "yok")
    with pytest.raises(OSError):
        ipc.connect(address)


def test_packaged_app_finds_certificates(tmp_path):
    bundled = tmp_path / "certs" / "ca-bundle.crt"
    bundled.parent.mkdir()
    bundled.write_text("x")
    env = {}
    system.use_certificates(tmp_path, env, host=["/yok"])
    assert env["SSL_CERT_FILE"] == str(bundled)


def test_packaged_app_falls_back_to_host_certificates(tmp_path):
    host = tmp_path / "host.pem"
    host.write_text("x")
    env = {}
    system.use_certificates(tmp_path / "paket", env, host=["/yok", str(host)])
    assert env["SSL_CERT_FILE"] == str(host)
    env = {"SSL_CERT_FILE": "secili"}
    system.use_certificates(tmp_path / "paket", env, host=[str(host)])
    assert env == {"SSL_CERT_FILE": "secili"}


def test_host_programs_do_not_inherit_bundled_libraries():
    env = {"LD_LIBRARY_PATH": "/paket", "LD_LIBRARY_PATH_ORIG": "/sistem"}
    assert system.host_env(env)["LD_LIBRARY_PATH"] == "/sistem"
    assert system.host_env({"LD_LIBRARY_PATH": "/paket", "APPDIR": "/x"}, frozen=True) == {"APPDIR": "/x"}
    assert system.host_env({"LD_LIBRARY_PATH": "/benim"}, frozen=False) == {"LD_LIBRARY_PATH": "/benim"}


def test_windows_tools_can_load_the_libraries_next_to_the_package(tmp_path):
    (tmp_path / "bin").mkdir()
    env = {"PATH": "x"}
    system.add_bundled_tools([tmp_path], env, windows=True)
    assert env["PATH"].split(os.pathsep) == [str(tmp_path / "bin"), str(tmp_path), "x"]
