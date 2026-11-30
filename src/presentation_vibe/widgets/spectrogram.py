"""spectrogram: a window slides along a signal; each position becomes one spectrum column."""

from __future__ import annotations

import numpy as np
from manim import DOWN, LEFT, UP, Create, FadeIn, FadeOut, ReplacementTransform, VGroup
from pydantic import Field, model_validator

from ..library.expr import check_expr, evaluate
from ..library.spectral import SpectrogramScan
from ..registry import WIDGETS
from .base import AssetPath, Widget, WidgetParams


class SpectrogramParams(WidgetParams):
    signal: str | None = Field(None, description="a numpy expression of x (time), e.g. "
                               "'sin(2*pi*(2 + 3*x)*x)'; or give data")
    data: AssetPath | None = Field(None, description=".npy file: shape (N, 2) = (t, y) columns, "
                                   "or (N,) samples (t = index / sample_rate)")
    sample_rate: float = Field(1.0, description="for 1-D data: samples per time unit", gt=0)
    x_range: tuple[float, float] = Field((0.0, 2.0), description="for signal: the time span")
    samples: int = Field(2000, description="for signal: points on x_range", ge=64, le=200000)
    windows: list[float] = Field([0.25], description="window lengths in time units: the first "
                                 "one slides across (one click); each further one re-fills the "
                                 "spectrogram on its own click (time vs frequency resolution)")
    freqs: tuple[float, float] | None = Field(None, description="[lowest, highest] frequency "
                                              "shown (default: 0 to a quarter of the sample rate)")
    rows: int = Field(32, description="frequency cells", ge=8, le=96)
    db_range: float = Field(40.0, description="dB below the peak that is drawn as background", gt=0)
    columns: int = Field(80, description="time cells", ge=16, le=240)
    x_label: str = Field("time", description="label under the signal (label font, uppercase)")
    f_label: str = Field("frequency", description="label beside the spectrogram")

    @model_validator(mode="after")
    def _one_source(self):
        if (self.signal is None) == (self.data is None):
            raise ValueError("give exactly one of 'signal' (an expression) or 'data' (a .npy file)")
        return self


@WIDGETS.register
class Spectrogram(Widget):
    """A spectrogram built before your eyes: a window slides along the signal, column by column.

    The signal sits at the bottom, the spectrogram (frequency up, time across, aligned
    with the signal) above it. The window (a Hann bump, second accent) appears over the start,
    then slides across: the spectrum of the part under it fills the column above.
    Brightness (background to accent) is the magnitude in dB, from ``db_range`` below the peak
    to the peak. Further ``windows`` re-fill the picture with another window length:
    short windows are sharp in time and blurred in frequency, long windows the other
    way round.
    """

    name = "spectrogram"
    Params = SpectrogramParams
    beats = ["the signal is drawn, the empty spectrogram frame appears above it",
             "the window appears over the start of the signal",
             "the window slides across; the columns fill as it passes",
             "each further window length is one click: the spectrogram re-fills with it"]

    def extra_checks(self):
        p, out = self.params, []
        if p.signal is not None:
            err = check_expr(p.signal)
            if err:
                out.append(("signal", err))
        if not p.windows or any(w <= 0 for w in p.windows):
            out.append(("windows", "one or more positive window lengths"))
        if p.freqs is not None and not 0 <= p.freqs[0] < p.freqs[1]:
            out.append(("freqs", "needs [lowest, highest] with 0 <= lowest < highest"))
        return out

    def series(self, canvas) -> tuple[np.ndarray, np.ndarray]:
        p = self.params
        if p.data is not None:
            arr = np.load(canvas.asset(p.data))
            if arr.ndim == 1:
                return np.arange(len(arr)) / p.sample_rate, arr.astype(float)
            return arr[:, 0].astype(float), arr[:, 1].astype(float)
        t = np.linspace(*p.x_range, p.samples)
        return t, np.broadcast_to(evaluate(p.signal, x=t), t.shape).astype(float)

    def animate(self, canvas):
        p, th = self.params, canvas.theme
        t, x = self.series(canvas)
        fs = (len(t) - 1) / (t[-1] - t[0])
        freqs = p.freqs or (0.0, fs / 4)
        scan = SpectrogramScan(canvas, t, x, p.windows[0], freqs, rows=p.rows, columns=p.columns,
                               db_range=p.db_range)
        small = th.size_label * 1.3
        x_label = canvas.label(p.x_label).next_to(scan.signal, DOWN, buff=0.15).align_to(scan.frame, LEFT)
        ticks = VGroup(canvas.tex(f"{freqs[1]:g}", color=th.muted, size=small)
                       .next_to(scan.frame.get_corner(UP + LEFT), LEFT, buff=0.1),
                       canvas.tex(f"{freqs[0]:g}", color=th.muted, size=small)
                       .next_to(scan.frame.get_corner(DOWN + LEFT), LEFT, buff=0.1))
        f_label = canvas.label(p.f_label).rotate(np.pi / 2).next_to(ticks, LEFT, buff=0.15)
        canvas.play(Create(scan.signal), FadeIn(x_label), run_time=th.t_slow)
        canvas.play(FadeIn(scan.frame, f_label, ticks), run_time=th.t_normal)

        canvas.beat()
        w_label = canvas.label(f"window {p.windows[0]:g}", color=th.accent_alt)
        w_label.next_to(scan.frame, UP, buff=0.12).align_to(scan.frame, LEFT)
        canvas.play(scan.show_window(), FadeIn(w_label), run_time=th.t_normal)
        canvas.beat()
        scan.scan(run_time=2 * th.t_slow)
        for w in p.windows[1:]:
            canvas.beat()
            new_label = canvas.label(f"window {w:g}", color=th.accent_alt).move_to(w_label, aligned_edge=LEFT)
            anim = scan.refill(w, run_time=th.t_slow)
            canvas.play(anim, ReplacementTransform(w_label, new_label))
            w_label = new_label
        if len(p.windows) == 1:
            canvas.play(FadeOut(scan.window_curve), run_time=th.t_fast)
