"""Build progress: estimates from remembered timings and the pool simulation."""

import time

from presentation_vibe.progress import (
    DEFAULT_SECONDS,
    PlainProgress,
    Timings,
    fmt_duration,
    make_progress,
    simulate,
)


def test_simulate_the_pool():
    assert simulate([], [10, 10, 10, 10], jobs=2) == 20
    assert simulate([5], [10], jobs=2) == 10          # a free worker takes the queued slide
    assert simulate([5, 3], [10], jobs=2) == 13       # it waits for the first worker to free
    assert simulate([], [], jobs=4) == 0
    assert simulate([], [30, 5, 5, 5], jobs=2) == 30  # longest first: the others fit beside


def test_fmt_duration():
    assert [fmt_duration(s) for s in (0, 42, 185, 3720)] == ["0:00", "0:42", "3:05", "1:02:00"]


def test_timings_estimate_and_persist(tmp_path):
    t = Timings(tmp_path, "h")
    assert t.estimate('slide 3 "A"') == DEFAULT_SECONDS["h"]  # nothing known yet
    t.record('slide 3 "A"', 30.0)
    assert t.estimate('slide 3 "A"') == 30.0
    assert t.estimate('slide 4 "B"') == 30.0                  # unknown: this build's mean
    t.save()
    again = Timings(tmp_path, "h")
    assert again.known('slide 3 "A"') == 30.0
    assert again.estimate('slide 9 "C"') == 30.0              # unknown: the deck's history
    assert Timings(tmp_path, "l").known('slide 3 "A"') is None  # per quality


def test_plain_progress_reports_done_and_time_left(tmp_path):
    lines = []
    p = PlainProgress(lines.append)
    titles = {"a": 'slide 1 "A"', "b": 'slide 2 "B"'}
    timings = Timings(tmp_path, "l")
    timings.data = {"l|" + titles["a"]: 10.0, "l|" + titles["b"]: 4.0}
    p.start(["a", "b"], titles, timings, jobs=1, cached=3)
    assert lines[0] == "2 of 5 slides to render (3 cached), 1 jobs, about 0:14"
    p.started("a")
    time.sleep(0.01)
    p.finished("a", ok=True)
    assert lines[-1].startswith('  rendered slide 1 "A" in 0:00 [1/2, ~0:04 left]')
    p.started("b")
    p.finished("b", ok=True)
    assert lines[-1].endswith("[2/2]")
    p.close()
    assert (tmp_path / "timings.json").exists()


def test_make_progress_is_plain_off_a_terminal():
    assert type(make_progress(print, live=False)) is PlainProgress
