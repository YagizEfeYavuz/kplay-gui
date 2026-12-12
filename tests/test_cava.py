import sys
import threading

from kplay_gui.cava import CavaReader, parse_frame


def test_frame_is_scaled_to_unit_range():
    assert parse_frame("0;500;1000;\n") == [0.0, 0.5, 1.0]


def test_garbage_frame_is_ignored():
    assert parse_frame("cava: hata\n") is None


def test_reader_restarts_when_cava_is_killed():
    frames = []
    enough = threading.Event()

    def on_frame(frame):
        frames.append(frame)
        if len(frames) >= 2:
            enough.set()

    reader = CavaReader(on_frame, command=[sys.executable, "-c", "print('1000;')"],
                        restart_delay=0.05)
    reader.start()
    try:
        assert enough.wait(5)
    finally:
        reader.stop()
    assert frames[:2] == [[1.0], [1.0]]


def test_missing_cava_just_stays_quiet():
    reader = CavaReader(lambda f: None, command=["/yok/cava"])
    reader.start()
    reader.stop()
