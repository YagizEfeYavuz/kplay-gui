"""İkinci kod incelemesinde bulunan hatalar."""

from test_controller import loaded, track
from test_features import env, titles  # noqa: F401 (env bir fixture)


def toggles(env):
    return env.player.calls.count(("toggle_pause",))


def test_expired_sleep_timer_does_not_pause_a_later_session(env):
    env.c.play([track("1")])
    env.c.set_sleep(30)
    env.c.on_end("eof")  # sıra süre dolmadan bitti
    env.now += 10 * 3600
    env.c.tick()
    assert env.c.sleep is None
    env.c.toggle_pause()
    env.c.on_property("time-pos", 1.0)
    assert toggles(env) == 0


def test_sleep_timer_expiring_while_paused_does_not_hit_the_resume(env):
    env.c.play([track("1")])
    env.c.set_sleep(15)
    env.c.on_property("pause", True)
    env.now += 16 * 60
    env.c.toggle_pause()  # zamanlayıcı henüz tick almadan devam
    env.c.on_property("pause", False)
    env.c.tick()
    assert toggles(env) == 1 and env.c.sleep is None


def waiting_for_radio(env):
    env.related["1"] = [track("r")]
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.c.on_end("eof")
    assert env.c.loading


def test_stop_while_waiting_for_radio_really_stops(env):
    waiting_for_radio(env)
    env.c.stop()
    env.run_jobs()
    assert loaded(env.player) == ["1"] and not env.c.loading


def test_play_button_cancels_the_wait_instead_of_replaying(env):
    waiting_for_radio(env)
    env.c.toggle_pause()
    env.run_jobs()
    assert loaded(env.player) == ["1"] and not env.c.loading


def test_turning_radio_off_drops_the_pending_songs(env):
    env.related["1"] = [track("r")]
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.c.toggle_radio()
    env.run_jobs()
    assert titles(env.c) == ["1"]


def test_clearing_the_queue_drops_the_pending_songs(env):
    env.related["1"] = [track("r")]
    env.c.toggle_radio()
    env.c.play([track("1")])
    env.c.clear_queue()
    env.run_jobs()
    assert titles(env.c) == ["1"]


def test_original_order_survives_a_restart_with_shuffle_on(env):
    songs = [track(str(n)) for n in range(8)]
    env.c.toggle_shuffle()
    env.c.play(songs, 0)
    assert titles(env.c) != [s.title for s in songs]
    env.c.shutdown()
    env.start()
    env.c.toggle_shuffle()
    assert titles(env.c) == [str(n) for n in range(8)]


def restored_at(env, seconds):
    env.c.play([track("1")])
    env.c.on_property("time-pos", seconds)
    env.c.shutdown()
    env.start()


def test_quitting_before_resumed_audio_keeps_the_position(env):
    restored_at(env, 200.0)
    env.c.toggle_pause()
    assert env.c.position == 200.0
    env.c.shutdown()
    env.start()
    assert env.c.position == 200.0


def test_failed_resume_keeps_the_position_for_another_try(env):
    restored_at(env, 200.0)
    env.c.toggle_pause()
    env.c.on_end("error")
    assert env.c.position == 200.0
    env.c.toggle_pause()
    env.c.on_property("time-pos", 0.0)
    assert ("seek", 200.0) in env.player.calls
