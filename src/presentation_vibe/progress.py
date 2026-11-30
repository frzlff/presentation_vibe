"""Build progress: how many slides are done and how long the rest will take.

Render times are remembered per deck in ``target/<deck>/timings.json``, keyed by quality
and slide (title slide, or number + title): scene names are content hashes and change
with every edit, the slide's place and title usually do not. A slide without history is
estimated from the slides finished so far in this build (else from the deck's history
at that quality, else a default per quality).

The remaining time is a simulation of the worker pool on those estimates (the running
slides first, with what is left of theirs), so parallel renders are accounted for. The
builder submits the longest slides first, which also shortens the whole build.

On a terminal :class:`LiveProgress` draws a bar plus one line per running slide; anywhere
else :class:`PlainProgress` prints one line per finished slide with ``[done/total, ~left]``.
"""

from __future__ import annotations

import heapq
import json
import sys
import threading
import time
from pathlib import Path

#: seconds per slide before anything is known (roughly a short animated slide)
DEFAULT_SECONDS = {"l": 8.0, "m": 15.0, "h": 40.0, "k": 120.0}


def fmt_duration(seconds: float) -> str:
    """0:42, 3:05, 1:02:00."""
    s = int(round(max(seconds, 0)))
    h, rest = divmod(s, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def simulate(running: list[float], queued: list[float], jobs: int) -> float:
    """Seconds until a pool of ``jobs`` workers finishes: ``running`` are the remaining
    times of slides being rendered, ``queued`` the estimates in submission order."""
    jobs = max(1, jobs)
    free = sorted(running)[:jobs] + [0.0] * max(0, jobs - len(running))
    heapq.heapify(free)
    for q in queued:
        heapq.heappush(free, heapq.heappop(free) + q)
    return max(free) if free else 0.0


class Timings:
    """Remembered render times of one deck (``timings.json``), and estimates from them."""

    def __init__(self, target: Path, quality: str):
        self.path = target / "timings.json"
        self.quality = quality
        try:
            self.data: dict[str, float] = json.loads(self.path.read_text())
        except (OSError, ValueError):
            self.data = {}
        self.this_build: list[float] = []

    def key(self, slide: str) -> str:
        return f"{self.quality}|{slide}"

    def known(self, slide: str) -> float | None:
        return self.data.get(self.key(slide))

    def estimate(self, slide: str) -> float:
        v = self.known(slide)
        if v is not None:
            return v
        if self.this_build:
            return sum(self.this_build) / len(self.this_build)
        same = [s for k, s in self.data.items() if k.startswith(f"{self.quality}|")]
        return sum(same) / len(same) if same else DEFAULT_SECONDS.get(self.quality, 20.0)

    def record(self, slide: str, seconds: float) -> None:
        self.data[self.key(slide)] = round(seconds, 2)
        self.this_build.append(seconds)

    def save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.data, indent=1, sort_keys=True))
        except OSError:
            pass


class PlainProgress:
    """One line per event, for logs, CI and tests. ``log`` prints a line."""

    def __init__(self, log=print):
        self._log = log
        self.timings: Timings | None = None
        self.titles: dict[str, str] = {}
        self.queued: list[str] = []
        self.running: dict[str, float] = {}
        self.done = 0
        self.total = 0
        self.jobs = 1
        self.t0 = time.monotonic()
        self._lock = threading.Lock()

    # ---- called by the builder ----------------------------------------------------------
    def start(self, order: list[str], titles: dict[str, str], timings: Timings, jobs: int,
              cached: int) -> None:
        self.timings, self.titles, self.jobs = timings, titles, jobs
        self.queued, self.total, self.t0 = list(order), len(order), time.monotonic()
        est = self.remaining()
        known = sum(timings.known(titles[n]) is not None for n in order)
        guess = "" if known == len(order) else (" (a guess)" if not known else
                                                 f" ({known} of {len(order)} slides timed before)")
        self.log(f"{len(order)} of {len(order) + cached} slides to render ({cached} cached), "
                 f"{jobs} jobs, about {fmt_duration(est)}{guess}")

    def started(self, name: str) -> None:
        with self._lock:
            if name in self.queued:
                self.queued.remove(name)
            self.running[name] = time.monotonic()

    def finished(self, name: str, ok: bool) -> float:
        with self._lock:
            t = time.monotonic() - self.running.pop(name, time.monotonic())
            self.done += 1
            if ok and self.timings is not None:
                self.timings.record(self.titles[name], t)
        if ok:
            self.log(f"  rendered {self.titles[name]} in {fmt_duration(t)} "
                     f"[{self.done}/{self.total}{self._left()}]")
        return t

    def log(self, msg: str) -> None:
        self._log(msg)

    def close(self) -> None:
        if self.timings is not None:
            self.timings.save()

    # ---- estimates ----------------------------------------------------------------------
    def remaining(self) -> float:
        """Estimated seconds until the build is done."""
        if self.timings is None:
            return 0.0
        now = time.monotonic()
        with self._lock:
            running = [max(self.timings.estimate(self.titles[n]) - (now - t0), 1.0)
                       for n, t0 in self.running.items()]
            queued = [self.timings.estimate(self.titles[n]) for n in self.queued]
        return simulate(running, queued, self.jobs)

    def fraction(self) -> float:
        el = time.monotonic() - self.t0
        left = self.remaining()
        return 1.0 if el + left <= 0 else el / (el + left)

    def _left(self) -> str:
        return "" if self.done >= self.total else f", ~{fmt_duration(self.remaining())} left"


class LiveProgress(PlainProgress):
    """A live bar on the terminal (rich): overall progress, time left, the running slides."""

    def __init__(self):
        from rich.console import Console
        from rich.progress import BarColumn, Progress, TextColumn, TimeElapsedColumn

        super().__init__()
        self.console = Console(stderr=False)
        self.bar = Progress(TextColumn("{task.description}"), BarColumn(), TextColumn("{task.fields[info]}"),
                            TimeElapsedColumn(), console=self.console, transient=False,
                            refresh_per_second=4)
        self.overall = None
        self.rows: dict[str, int] = {}
        self._stop = threading.Event()
        self._ticker: threading.Thread | None = None

    def log(self, msg: str) -> None:
        self.console.print(msg, highlight=False, markup=False)

    def start(self, order, titles, timings, jobs, cached) -> None:
        super().start(order, titles, timings, jobs, cached)
        self.bar.start()
        self.overall = self.bar.add_task("render", total=1000, info="")
        self._ticker = threading.Thread(target=self._tick, daemon=True)
        self._ticker.start()

    def started(self, name: str) -> None:
        super().started(name)
        est = self.timings.estimate(self.titles[name]) if self.timings else 1.0
        self.rows[name] = self.bar.add_task(f"  {self.titles[name]}", total=est,
                                            info=f"~{fmt_duration(est)}")

    def finished(self, name: str, ok: bool) -> float:
        task = self.rows.pop(name, None)
        if task is not None:
            self.bar.remove_task(task)
        t = PlainProgress.finished(self, name, ok)
        self._tick_once()
        return t

    def _tick_once(self) -> None:
        if self.overall is None:
            return
        left = self.remaining()
        info = f"{self.done}/{self.total} slides" + (f", ~{fmt_duration(left)} left"
                                                     if self.done < self.total else "")
        self.bar.update(self.overall, completed=int(1000 * self.fraction()), info=info)
        now = time.monotonic()
        for name, task in list(self.rows.items()):
            t0 = self.running.get(name)
            if t0 is not None:  # fills up to the estimate; an overdue slide waits at 99 %
                total = self.bar.tasks[[t.id for t in self.bar.tasks].index(task)].total or 1.0
                self.bar.update(task, completed=min(now - t0, 0.99 * total))

    def _tick(self) -> None:
        while not self._stop.wait(0.5):
            self._tick_once()

    def close(self) -> None:
        self._stop.set()
        if self.overall is not None:
            self.bar.update(self.overall, completed=1000)
            self.bar.stop()
        super().close()


def make_progress(log=print, live: bool | None = None) -> PlainProgress:
    """A live bar when stdout is a terminal (or ``live=True``), else plain lines via ``log``."""
    if live is None:
        live = sys.stdout.isatty()
    return LiveProgress() if live else PlainProgress(log)
