"""Spectra as pictures: Fourier series, short-time Fourier transforms, sampling and aliasing.

Typical use in a widget or a generated ``scene.py``::

    terms = series_terms(lambda x: tri(2 * x - 1), basis="fourier", count=7)
    partial = partial_sum(terms, x)                      # sum of the first k terms
    scan = SpectrogramScan(canvas, t, x, window=0.2, freqs=(0, 12))
    canvas.play(Create(scan.signal), FadeIn(scan.frame))
    canvas.play(scan.show_window())
    scan.scan()                                          # the window slides, columns fill
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
from manim import (
    AnimationGroup,
    DashedLine,
    FadeIn,
    FadeOut,
    ManimColor,
    Rectangle,
    ValueTracker,
    VGroup,
    VMobject,
    always_redraw,
    interpolate_color,
    linear,
)

from .signals import waveform


# ---- Fourier series ----------------------------------------------------------------------
@dataclass(frozen=True)
class Term:
    """One term amplitude * cos(2 pi k x - phase) (fourier) or amplitude * sin(k pi x) (sine)."""

    k: float
    amplitude: float
    phase: float = 0.0
    basis: str = "fourier"

    def __call__(self, x: np.ndarray) -> np.ndarray:
        x = np.asarray(x, float)
        if self.basis == "sine":
            return self.amplitude * np.sin(self.k * np.pi * x)
        return self.amplitude * np.cos(2 * np.pi * self.k * x - self.phase)


def series_terms(f: Callable[[np.ndarray], np.ndarray], basis: str = "fourier", count: int = 8,
                 samples: int = 4096, tol: float = 1e-3) -> tuple[float, list[Term]]:
    """(mean, the first ``count`` non-zero terms) of ``f`` on [0, 1].

    ``basis="fourier"``: f is one period, terms A_k cos(2 pi k x - phi_k), k = 1, 2, ...
    ``basis="sine"``: f is a string fixed at both ends, terms b_k sin(k pi x) (standing
    waves; the mean is 0). Terms below ``tol`` x the largest are skipped.
    """
    if basis not in ("fourier", "sine"):
        raise ValueError("basis: fourier or sine")
    x = (np.arange(samples) + 0.5) / samples
    y = np.broadcast_to(np.asarray(f(x), float), x.shape)
    out: list[Term] = []
    if basis == "sine":
        ks = np.arange(1, 4 * count + 64)
        b = np.array([2 * np.mean(y * np.sin(k * np.pi * x)) for k in ks])
        big = np.abs(b).max() or 1.0
        for k, bk in zip(ks, b):
            if abs(bk) > tol * big:
                out.append(Term(float(k), float(bk), 0.0, "sine"))
            if len(out) == count:
                break
        return 0.0, out
    c = np.fft.rfft(y) / samples
    mean = float(c[0].real)
    amp = 2 * np.abs(c[1:])
    big = amp.max() or 1.0
    for k in range(1, len(c)):
        if amp[k - 1] > tol * big:
            # c_k = A/2 e^{-i phi}: A cos(2 pi k x - phi); the half-sample shift of x is undone
            phase = float(-np.angle(c[k]) + np.pi * k / samples)
            out.append(Term(float(k), float(amp[k - 1]), phase, "fourier"))
        if len(out) == count:
            break
    return mean, out


def partial_sum(mean: float, terms: list[Term], x: np.ndarray) -> np.ndarray:
    """mean + the sum of ``terms`` at ``x``."""
    x = np.asarray(x, float)
    return mean + sum((t(x) for t in terms), np.zeros_like(x))


# ---- sampling ----------------------------------------------------------------------------
def alias_frequency(f: float, fs: float) -> float:
    """The frequency in [-fs/2, fs/2] whose samples at rate ``fs`` equal those of ``f``."""
    return float(f - np.round(f / fs) * fs)


# ---- short-time Fourier transform --------------------------------------------------------
def hann(n: int) -> np.ndarray:
    """A Hann window of ``n`` samples (zero at both ends)."""
    return 0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / max(n - 1, 1))


def stft_columns(x: np.ndarray, fs: float, centres: np.ndarray, window: float,
                 freqs: np.ndarray, taper: str = "hann") -> np.ndarray:
    """|STFT| at sample times ``centres`` (s) and frequencies ``freqs`` (Hz): shape (freqs, centres).

    Each column is the magnitude spectrum of the ``window``-long segment around its centre
    (``taper``: "hann" or "rect"), zero-padded beyond the signal's ends.
    """
    x = np.asarray(x, float)
    n = max(4, int(round(window * fs)))
    w = hann(n) if taper == "hann" else np.ones(n)
    nfft = 1 << int(np.ceil(np.log2(max(n * 4, 256))))
    bins = np.fft.rfftfreq(nfft, 1 / fs)
    pad = np.concatenate([np.zeros(n), x, np.zeros(n)])
    out = np.empty((len(freqs), len(centres)))
    for j, c in enumerate(centres):
        i0 = int(round(c * fs)) - n // 2 + n
        seg = pad[i0:i0 + n] * w
        spec = np.abs(np.fft.rfft(seg, nfft)) / (w.sum() / 2)
        out[:, j] = np.interp(freqs, bins, spec)
    return out


def spectrum(x: np.ndarray, fs: float, taper: str = "rect", nfft: int | None = None
             ) -> tuple[np.ndarray, np.ndarray]:
    """(frequencies, magnitude) of a whole segment, amplitude-normalised (a sine of amplitude A -> A)."""
    x = np.asarray(x, float)
    w = hann(len(x)) if taper == "hann" else np.ones(len(x))
    nfft = nfft or 1 << int(np.ceil(np.log2(len(x) * 8)))
    return np.fft.rfftfreq(nfft, 1 / fs), np.abs(np.fft.rfft(x * w, nfft)) / (w.sum() / 2)


class SpectrogramScan:
    """A signal at the bottom, its spectrogram above, a window that slides along the signal.

    Frequency runs up (linear, ``freqs`` = [low, high]), time across, aligned with the
    signal; brightness is the magnitude in dB, from ``db_range`` below the peak (background) to the
    peak (accent). ``show_window()`` places the window (its Hann shape, second accent) over the start;
    ``scan()`` slides it and fills the columns it has passed (plays);
    ``refill(window)`` returns the animation to the spectrogram for another window length.
    ``spectrogram_box`` / ``signal_box`` are (centre x, centre y, width, height) as region fractions.
    """

    def __init__(self, canvas, t: np.ndarray, x: np.ndarray, window: float,
                 freqs: tuple[float, float], rows: int = 32, columns: int = 80, db_range: float = 40.0,
                 spectrogram_box: tuple[float, float, float, float] = (0.53, 0.64, 0.86, 0.6),
                 signal_box: tuple[float, float, float, float] = (0.53, 0.14, 0.86, 0.22)):
        self.canvas = canvas
        th = self.theme = canvas.theme
        self.t, self.x = np.asarray(t, float), np.asarray(x, float)
        self.fs = (len(self.t) - 1) / (self.t[-1] - self.t[0])
        self.freqs = np.linspace(freqs[1], freqs[0], rows)  # row 0 = highest
        self.rows_n, self.columns, self.db_range = rows, columns, db_range
        r = canvas.region
        cx, cy, w, h = signal_box
        self.width = r.width * w
        self.left = canvas.point(cx, cy)[0] - self.width / 2
        self.amp = r.height * h / 2
        self.signal = waveform(self.x, self.width, r.height * h, th.text, th.stroke_width * 0.5)
        self.signal.move_to(canvas.point(cx, cy))
        self.baseline = canvas.point(cx, cy)[1]
        sx, sy, sw, sh = spectrogram_box
        self.cell_w, self.cell_h = r.width * sw / columns, r.height * sh / rows
        self.top = canvas.point(sx, sy)[1] + r.height * sh / 2
        span = self.t[-1] - self.t[0]
        self.col_t = self.t[0] + (np.arange(columns) + 0.5) / columns * span
        self.frame = Rectangle(width=r.width * sw, height=r.height * sh, color=th.grid,
                               stroke_width=th.stroke_width * 0.4).move_to(canvas.point(sx, sy))
        self.frame.set_x(self.left + self.width / 2)
        self.window = window
        self.cells = self._cells(window)
        self.b = ValueTracker(self.t[0])
        self.window_curve = always_redraw(self._window_now)
        self.guide = always_redraw(lambda: DashedLine(
            [self.x_of(self.b.get_value()), self.baseline + self.amp, 0],
            [self.x_of(self.b.get_value()), self.frame.get_bottom()[1], 0],
            color=th.muted, stroke_width=th.stroke_width * 0.3, dash_length=0.06))

    def x_of(self, t: float) -> float:
        """Horizontal position of time ``t`` (signal and spectrogram share it)."""
        return self.left + (t - self.t[0]) / (self.t[-1] - self.t[0]) * self.width

    def y_of(self, f: float) -> float:
        """Vertical position of frequency ``f`` in the spectrogram."""
        lo, hi = self.freqs[-1], self.freqs[0]
        return self.frame.get_bottom()[1] + (f - lo) / (hi - lo) * self.frame.height

    def levels(self, window: float) -> np.ndarray:
        mag = stft_columns(self.x, self.fs, self.col_t - self.t[0], window, self.freqs)
        db = 20 * np.log10(np.maximum(mag / (mag.max() or 1.0), 1e-12))
        return np.clip(1 + db / self.db_range, 0, 1)

    def _cells(self, window: float) -> VGroup:
        level = self.levels(window)
        bg, accent = ManimColor(self.theme.background), ManimColor(self.theme.accent)
        cols = VGroup()
        for j in range(self.columns):
            col = VGroup()
            for i in range(self.rows_n):
                c = Rectangle(width=self.cell_w * 1.12, height=self.cell_h * 1.12, stroke_width=0)
                c.set_fill(interpolate_color(bg, accent, float(level[i, j])), opacity=1)
                c.move_to([self.x_of(self.col_t[j]), self.top - (i + 0.5) * self.cell_h, 0])
                col.add(c)
            cols.add(col)
        return cols

    def _window_now(self) -> VMobject:
        b, half = self.b.get_value(), self.window / 2
        tt = np.linspace(max(self.t[0], b - half), min(self.t[-1], b + half), 200)
        y = 0.5 + 0.5 * np.cos(2 * np.pi * (tt - b) / self.window)
        curve = VMobject(stroke_color=self.theme.accent_alt, stroke_width=self.theme.stroke_width * 0.8)
        curve.set_points_as_corners(np.column_stack(
            [[self.x_of(v) for v in tt], self.baseline - self.amp + y * 2 * self.amp, np.zeros_like(tt)]))
        return curve

    def show_window(self, run_time: float = 1.0):
        """Fade the window in over the start of the signal."""
        self.b.set_value(self.t[0])
        self.window_curve.update()
        return FadeIn(self.window_curve, run_time=run_time)

    def scan(self, run_time: float = 4.0) -> None:
        """Slide the window across the signal; each column fills as the window passes it."""
        canvas = self.canvas
        for col in self.cells:
            col.set_fill(opacity=0)
        canvas.add(self.cells, self.guide)

        def reveal(group):
            b = self.b.get_value()
            for col, tc in zip(group, self.col_t):
                if tc <= b:
                    col.set_fill(opacity=1)

        self.cells.add_updater(reveal)
        canvas.play(self.b.animate(rate_func=linear).set_value(self.t[-1]), run_time=run_time)
        self.cells.remove_updater(reveal)
        for col in self.cells:
            col.set_fill(opacity=1)
        canvas.remove(self.guide)

    def refill(self, window: float, run_time: float = 1.5):
        """The animation to the spectrogram of another window length (the window curve goes)."""
        new = self._cells(window)
        self.window = window
        old = self.cells
        self.cells = new
        return AnimationGroup(FadeOut(old), FadeIn(new), FadeOut(self.window_curve), run_time=run_time)
