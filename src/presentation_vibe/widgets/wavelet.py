"""wavelet: a Morlet wavelet scans a signal; the scalogram fills in row by row."""

from __future__ import annotations

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Create, FadeIn, FadeOut, VGroup
from pydantic import Field, model_validator

from ..library.expr import check_expr, evaluate
from ..library.wavelet import WaveletScan
from ..registry import WIDGETS
from .base import AssetPath, Widget, WidgetParams


class WaveletParams(WidgetParams):
    signal: str | None = Field(None, description="a numpy expression of x, e.g. "
                               "'sin(2*pi*(1 + 2*x)*x)'; or give data")
    data: AssetPath | None = Field(None, description=".npy file: shape (N, 2) = (t, y) columns, "
                                   "or (N,) samples (t = index / sample_rate)")
    sample_rate: float = Field(1.0, description="for 1-D data: samples per time unit", gt=0)
    x_range: tuple[float, float] = Field((0.0, 2.0), description="for signal: the time span")
    samples: int = Field(2000, description="for signal: points on x_range", ge=64, le=100000)
    freqs: tuple[float, float] | None = Field(None, description="[lowest, highest] frequency of "
                                              "the scalogram, in cycles per time unit (default: "
                                              "3 to 24 cycles per signal length)")
    rows: int = Field(24, description="frequencies (log-spaced, highest at the top)", ge=4, le=64)
    columns: int = Field(96, description="time cells per row", ge=16, le=240)
    scan: int | list[float] = Field(2, description="rows the wavelet scans one click each: a "
                                    "count (spread from high to low frequency) or the "
                                    "frequencies; every other row fills in on the last click")
    w0: float = Field(6.0, description="Morlet centre frequency in radians: more = sharper in "
                      "frequency, blurrier in time", ge=5, le=20)
    x_label: str = Field("time", description="label under the signal (label font, uppercase)")
    f_label: str = Field("frequency", description="label beside the scalogram")

    @model_validator(mode="after")
    def _one_source(self):
        if (self.signal is None) == (self.data is None):
            raise ValueError("give exactly one of 'signal' (an expression) or 'data' (a .npy file)")
        return self


@WIDGETS.register
class Wavelet(Widget):
    """Wavelet analysis: a Morlet wavelet slides over a signal and fills a scalogram.

    The signal sits at the bottom, the scalogram (frequency up, time across, aligned with
    the signal) above it. The wavelet appears over the start of the signal, slides across
    and fills one row; for the next row it is stretched or squeezed to that frequency and
    slides again. On the last click every other row fills in. Brightness (background to accent) is
    the magnitude of the continuous wavelet transform; good with a chirp.
    """

    name = "wavelet"
    Params = WaveletParams
    beats = ["the signal is drawn, the empty scalogram frame appears above it",
             "the wavelet of the first scanned row appears over the start of the signal",
             "each scanned row is one click: the wavelet takes that row's scale, slides "
             "across the signal and the row fills in",
             "the last click fills every other row; the wavelet goes, the signal stays"]

    def extra_checks(self):
        p, out = self.params, []
        if p.signal is not None:
            err = check_expr(p.signal)
            if err:
                out.append(("signal", err))
            if p.x_range[0] >= p.x_range[1]:
                out.append(("x_range", "needs [min, max] with min < max"))
        if p.freqs is not None:
            lo, hi = p.freqs
            if not 0 < lo < hi:
                out.append(("freqs", "needs [lowest, highest] with 0 < lowest < highest"))
            elif isinstance(p.scan, list):
                bad = [f for f in p.scan if not lo <= f <= hi]
                if bad:
                    out.append(("scan", f"frequencies must lie in freqs {list(p.freqs)}, got {bad}"))
        if isinstance(p.scan, int) and not 0 <= p.scan <= p.rows:
            out.append(("scan", f"between 0 and rows ({p.rows})"))
        return out

    # ---- data ---------------------------------------------------------------------------
    def series(self, canvas) -> tuple[np.ndarray, np.ndarray]:
        p = self.params
        if p.data is not None:
            arr = np.load(canvas.asset(p.data))
            if arr.ndim == 1:
                return np.arange(len(arr)) / p.sample_rate, arr.astype(float)
            return arr[:, 0].astype(float), arr[:, 1].astype(float)
        t = np.linspace(*p.x_range, p.samples)
        return t, np.broadcast_to(evaluate(p.signal, x=t), t.shape).astype(float)

    def scan_rows(self, scan: WaveletScan) -> list[int]:
        p, n = self.params, len(scan.freqs)
        if isinstance(p.scan, list):
            return [int(np.argmin(np.abs(np.log(scan.freqs / f)))) for f in p.scan]
        return [int(round((k + 0.5) / p.scan * n - 0.5)) for k in range(p.scan)]

    # ---- animation ----------------------------------------------------------------------
    def animate(self, canvas):
        p, th = self.params, canvas.theme
        t, x = self.series(canvas)
        span = t[-1] - t[0]
        fs = (len(t) - 1) / span
        freqs = p.freqs or (3 / span, min(24 / span, fs / 4))
        scan = WaveletScan(canvas, t, x, freqs=freqs, rows=p.rows, columns=p.columns, w0=p.w0)
        rows = self.scan_rows(scan)

        small = th.size_label
        x_label = canvas.label(p.x_label).next_to(scan.signal, DOWN, buff=0.15).align_to(scan.frame, RIGHT)
        f_label = canvas.label(p.f_label).rotate(np.pi / 2).next_to(scan.frame, LEFT, buff=0.45)
        ticks = [canvas.tex(_fmt(scan.freqs[0]), color=th.muted, size=small * 1.3)
                 .next_to(scan.frame.get_corner(UP + LEFT), LEFT, buff=0.1).shift(DOWN * scan.cell_h / 2),
                 canvas.tex(_fmt(scan.freqs[-1]), color=th.muted, size=small * 1.3)
                 .next_to(scan.frame.get_corner(DOWN + LEFT), LEFT, buff=0.1).shift(UP * scan.cell_h / 2)]
        f_label.next_to(VGroup(*ticks), LEFT, buff=0.15)

        canvas.play(Create(scan.signal), FadeIn(x_label), run_time=th.t_slow)
        canvas.play(FadeIn(scan.frame, f_label, *ticks), run_time=th.t_normal)

        if rows:
            canvas.beat()
            name = canvas.label("wavelet", color=th.accent_alt)
            appear = scan.show_wavelet(rows[0], run_time=th.t_normal)
            name.next_to(scan.signal, DOWN, buff=0.15).align_to(scan.wavelet, LEFT)
            canvas.play(appear, FadeIn(name), run_time=th.t_normal)
            for k, row in enumerate(rows):
                canvas.beat()
                if k == 0:
                    canvas.play(FadeOut(name), run_time=th.t_fast)
                scan.scan_row(row, run_time=2 * th.t_slow)
        canvas.beat()
        canvas.play(scan.fill_rest(run_time=th.t_slow))


def _fmt(f: float) -> str:
    return f"{f:.3g}"

