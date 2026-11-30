"""Wavelet analysis as a picture: a Morlet wavelet scans a signal and fills a scalogram.

Typical use in a widget or a generated ``scene.py``::

    scan = WaveletScan(canvas, t, x, freqs=(1, 8), rows=24, columns=96)
    canvas.play(Create(scan.signal))                        # the signal, at the bottom
    canvas.play(FadeIn(scan.frame), scan.show_wavelet(0))   # wavelet of row 0 at the start
    scan.scan_row(0)                                        # slides, row 0 fills in (plays)
    scan.scan_row(12)                                       # stretched to row 12, fills in
    canvas.play(scan.fill_rest())                           # every other row at once
"""

from __future__ import annotations

import numpy as np
from manim import (
    LEFT,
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


def morlet(t: np.ndarray, w0: float = 6.0) -> np.ndarray:
    """The complex Morlet wavelet exp(i w0 t) exp(-t^2 / 2) / pi^(1/4) (admissible for w0 >= 5)."""
    t = np.asarray(t, float)
    return np.pi ** -0.25 * np.exp(1j * w0 * t) * np.exp(-t ** 2 / 2)


def freq_to_scale(f: np.ndarray, w0: float = 6.0) -> np.ndarray:
    """The Morlet scale whose centre frequency is ``f`` (cycles per time unit)."""
    return w0 / (2 * np.pi * np.asarray(f, float))


def cwt(x: np.ndarray, fs: float, freqs: np.ndarray, w0: float = 6.0) -> np.ndarray:
    """Continuous wavelet transform, shape (len(freqs), len(x)), complex.

    W(s, b) = 1/s * sum x(t) conj(psi((t - b) / s)) dt, by FFT per scale. The 1/s
    normalisation gives a sinusoid of amplitude A the same peak magnitude at every scale,
    so rows of a scalogram compare directly. Edges are zero-padded.
    """
    x = np.asarray(x, float)
    n = len(x)
    out = np.empty((len(freqs), n), complex)
    for i, s in enumerate(freq_to_scale(freqs, w0)):
        half = int(min(np.ceil(4 * s * fs), 4 * n))
        tt = np.arange(-half, half + 1) / fs
        psi = np.conj(morlet(tt / s, w0))
        m = n + len(psi) - 1
        size = 1 << (m - 1).bit_length()
        # correlation with psi = convolution with psi reversed
        full = np.fft.ifft(np.fft.fft(x, size) * np.fft.fft(psi[::-1], size))[:m]
        out[i] = full[half:half + n] / (s * fs)
    return out


class WaveletScan:
    """A signal at the bottom, a scalogram above it, a wavelet that scans the signal.

    The scalogram has ``rows`` frequencies (log-spaced, highest at the top) and
    ``columns`` time cells, aligned with the signal underneath. Cell colour runs from the
    background to the accent with |W| (the colour scale is shared by all rows).
    ``show_wavelet(row)`` places the real part of the wavelet for that row at the start;
    ``scan_row(row)`` stretches it to that row, slides it across the signal and fills the
    row in step (plays); ``fill_rest()`` returns the animation that fills every other row.

    ``t`` and ``x`` are the signal's sample times and values. ``signal_box`` /
    ``scalogram_box`` are (centre x, centre y, width, height) as region fractions.
    """

    def __init__(self, canvas, t: np.ndarray, x: np.ndarray, freqs: tuple[float, float],
                 rows: int = 24, columns: int = 96, w0: float = 6.0,
                 scalogram_box: tuple[float, float, float, float] = (0.53, 0.64, 0.86, 0.6),
                 signal_box: tuple[float, float, float, float] = (0.53, 0.14, 0.86, 0.22)):
        self.canvas = canvas
        th = self.theme = canvas.theme
        self.t = np.asarray(t, float)
        self.x = np.asarray(x, float)
        self.w0 = w0
        fs = (len(self.t) - 1) / (self.t[-1] - self.t[0])
        self.freqs = np.geomspace(freqs[1], freqs[0], rows)  # row 0 = highest frequency
        self.power = np.abs(cwt(self.x, fs, self.freqs, w0))
        r = canvas.region

        # the signal
        cx, cy, w, h = signal_box
        self.width = r.width * w
        self.left = canvas.point(cx, cy)[0] - self.width / 2
        self.amp = r.height * h / 2
        self.peak = np.abs(self.x).max() or 1.0
        self.signal = waveform(self.x, self.width, r.height * h, th.text, th.stroke_width * 0.5)
        self.signal.move_to(canvas.point(cx, cy))
        self.baseline = canvas.point(cx, cy)[1]

        # the scalogram: columns x rows cells, colour by the mean |W| in each cell
        sx, sy, sw, sh = scalogram_box
        self.cell_w, self.cell_h = r.width * sw / columns, r.height * sh / rows
        top = canvas.point(sx, sy)[1] + r.height * sh / 2
        edges = np.linspace(0, len(self.t), columns + 1).astype(int)
        cells = np.array([[self.power[i, a:b].mean() for a, b in zip(edges[:-1], edges[1:])]
                          for i in range(rows)])
        level = (cells / (cells.max() or 1.0)) ** 0.7  # a touch of gamma: faint energy shows
        self.cell_t = (self.t[np.minimum(edges[:-1], len(self.t) - 1)]
                       + self.t[np.minimum(edges[1:] - 1, len(self.t) - 1)]) / 2
        self.rows = VGroup()
        bg, accent = ManimColor(th.background), ManimColor(th.accent)
        for i in range(rows):
            row = VGroup()
            for j in range(columns):  # cells overlap a little: no seams between them
                c = Rectangle(width=self.cell_w * 1.15, height=self.cell_h * 1.15, stroke_width=0)
                c.set_fill(interpolate_color(bg, accent, level[i, j]), opacity=1)
                c.move_to([self.x_of(self.cell_t[j]), top - (i + 0.5) * self.cell_h, 0])
                row.add(c)
            self.rows.add(row)
        self.frame = Rectangle(width=r.width * sw, height=r.height * sh, color=th.grid,
                               stroke_width=th.stroke_width * 0.4).move_to(canvas.point(sx, sy))
        self.frame.align_to(self.rows, LEFT)

        # the wavelet: real part at position b and the scale of row `row_value`
        self.b = ValueTracker(self.t[0])
        self.row_value = ValueTracker(0.0)
        self.wavelet = always_redraw(self._wavelet_now)
        self.marker = always_redraw(self._marker_now)
        self.guide = always_redraw(lambda: DashedLine(
            [self.x_of(self.b.get_value()), self.baseline + self.amp, 0],
            [self.x_of(self.b.get_value()), self.row_y(self.row_value.get_value()) - self.cell_h / 2, 0],
            color=th.muted, stroke_width=th.stroke_width * 0.3, dash_length=0.06))
        self.filled: set[int] = set()

    # ---- geometry -----------------------------------------------------------------------
    def x_of(self, t: float) -> float:
        """Horizontal position of time ``t`` (signal and scalogram share it)."""
        return self.left + (t - self.t[0]) / (self.t[-1] - self.t[0]) * self.width

    def row_y(self, row: float) -> float:
        """Vertical centre of (fractional) scalogram row ``row``."""
        top = self.rows[0].get_top()[1]
        return top - (row + 0.5) * self.cell_h

    def frequency(self, row: float) -> float:
        """Frequency of (fractional) row ``row``, interpolated on the log scale."""
        lf = np.log(self.freqs)
        return float(np.exp(np.interp(row, np.arange(len(lf)), lf)))

    def _wavelet_now(self) -> VMobject:
        s = float(freq_to_scale(self.frequency(self.row_value.get_value()), self.w0))
        b = self.b.get_value()
        tt = np.linspace(max(self.t[0], b - 4 * s), min(self.t[-1], b + 4 * s), 400)
        y = np.real(morlet((tt - b) / s, self.w0)) / np.pi ** -0.25
        curve = VMobject(stroke_color=self.theme.accent_alt, stroke_width=self.theme.stroke_width * 0.8)
        pts = np.column_stack([[self.x_of(v) for v in tt], self.baseline + y * self.amp * 0.9,
                               np.zeros_like(tt)])
        curve.set_points_as_corners(pts)
        return curve

    def _marker_now(self) -> Rectangle:
        return Rectangle(width=self.frame.width, height=self.cell_h, color=self.theme.accent_alt,
                         stroke_width=self.theme.stroke_width * 0.5
                         ).move_to([self.frame.get_center()[0], self.row_y(self.row_value.get_value()), 0])

    # ---- animations ---------------------------------------------------------------------
    def show_wavelet(self, row: int, run_time: float = 1.0):
        """Place the wavelet of ``row`` at the start of the signal and fade it in, with the row marker."""
        self.row_value.set_value(row)
        self.b.set_value(self.t[0])
        self.wavelet.update()
        self.marker.update()
        return AnimationGroup(FadeIn(self.wavelet), FadeIn(self.marker), run_time=run_time)

    def scan_row(self, row: int, run_time: float = 4.0) -> None:
        """Stretch the wavelet to ``row`` (back at the start), slide it across, fill the row."""
        canvas, th = self.canvas, self.theme
        if abs(self.row_value.get_value() - row) > 1e-9 or abs(self.b.get_value() - self.t[0]) > 1e-9:
            canvas.play(self.b.animate.set_value(self.t[0]), self.row_value.animate.set_value(row),
                        run_time=th.t_slow)
        cells = self.rows[row]
        for c in cells:
            c.set_fill(opacity=0)
        canvas.add(cells, self.guide)

        def reveal(group):
            b = self.b.get_value()
            for c, tc in zip(group, self.cell_t):
                if tc <= b:
                    c.set_fill(opacity=1)

        cells.add_updater(reveal)
        canvas.play(self.b.animate(rate_func=linear).set_value(self.t[-1]), run_time=run_time)
        cells.remove_updater(reveal)
        for c in cells:
            c.set_fill(opacity=1)
        canvas.remove(self.guide)
        self.filled.add(row)

    def fill_rest(self, run_time: float = 2.0):
        """Fill every row not scanned yet (top to bottom) and take the wavelet away."""
        rest = [self.rows[i] for i in range(len(self.rows)) if i not in self.filled]
        anims = [FadeOut(self.wavelet), FadeOut(self.marker)]
        if rest:
            anims.append(AnimationGroup(*[FadeIn(r) for r in rest], lag_ratio=0.08))
        self.filled.update(range(len(self.rows)))
        return AnimationGroup(*anims, run_time=run_time)

