"""sampling: a sine sampled at a fixed rate; above half the rate, the samples tell a lie (aliasing)."""

from __future__ import annotations

import numpy as np
from manim import (
    DOWN,
    RIGHT,
    Create,
    DashedVMobject,
    Dot,
    FadeIn,
    Line,
    ValueTracker,
    VGroup,
    VMobject,
    always_redraw,
)
from pydantic import Field

from ..library.spectral import alias_frequency
from ..registry import WIDGETS
from .base import Widget, WidgetParams


class SamplingParams(WidgetParams):
    rate: float = Field(8.0, description="samples per time unit (fs)", gt=0)
    frequencies: list[float] = Field([1.0, 3.0, 7.0], description="the sine's frequency, one "
                                     "click each (the first is shown at the start); it glides "
                                     "from one to the next", min_length=1)
    x_range: tuple[float, float] = Field((0.0, 2.0), description="the time span shown")
    reconstruct: bool = Field(True, description="draw the slowest sine through the samples "
                              "(what the samples can tell), dashed, second accent")
    x_label: str = Field("time", description="label under the axis")


@WIDGETS.register
class Sampling(Widget):
    """Sampling and the Nyquist bound: a sine, its samples, and what they can tell back.

    A sine is sampled at ``rate`` (accent dots on stems); the slowest sine through
    the samples is drawn dashed in the second accent. Each click lets the frequency glide to the next
    value: below half the rate the reconstruction follows the sine; above it, it locks
    onto a slower alias. A readout shows f, fs / 2 and the frequency the samples show.
    """

    name = "sampling"
    Params = SamplingParams
    beats = ["axes and the sine at the first frequency appear",
             "the samples appear (and the reconstruction through them)",
             "each further frequency is one click: the sine glides there, samples and "
             "reconstruction follow"]

    def extra_checks(self):
        p = self.params
        if p.x_range[0] >= p.x_range[1]:
            return [("x_range", "needs [min, max] with min < max")]
        if any(f < 0 for f in p.frequencies):
            return [("frequencies", "frequencies must be >= 0")]
        return []

    def animate(self, canvas):
        p, th = self.params, canvas.theme
        r = canvas.region
        t0, t1 = p.x_range
        width, height = r.width * 0.9, r.height * 0.6
        left, base = canvas.point(0.05, 0)[0], canvas.point(0, 0.5)[1]
        f = ValueTracker(p.frequencies[0])
        tt = np.linspace(t0, t1, 1200)
        ts = np.arange(np.ceil(t0 * p.rate), np.floor(t1 * p.rate) + 1) / p.rate

        def X(t):
            return left + (np.asarray(t) - t0) / (t1 - t0) * width

        def Y(v):
            return base + np.asarray(v) * height / 2

        def line(t, y, color, w, dashed=False):
            c = VMobject(stroke_color=color, stroke_width=w)
            c.set_points_as_corners(np.column_stack([X(t), Y(y), np.zeros_like(t)]))
            if dashed:
                return DashedVMobject(c, num_dashes=90)
            return c

        sine = always_redraw(lambda: line(tt, np.sin(2 * np.pi * f.get_value() * tt), th.text,
                                          th.stroke_width * 0.6))

        def samples_now():
            v = np.sin(2 * np.pi * f.get_value() * ts)
            g = VGroup()
            for ti, vi in zip(ts, v):
                g.add(Line([X(ti), base, 0], [X(ti), Y(vi), 0], color=th.accent, stroke_width=2),
                      Dot([X(ti), Y(vi), 0], radius=0.06, color=th.accent))
            return g

        def recon_now():
            fa = alias_frequency(f.get_value(), p.rate)
            return line(tt, np.sin(2 * np.pi * fa * tt), th.accent_alt, th.stroke_width * 0.7, dashed=True)

        def readout_now():
            fv = f.get_value()
            fa = abs(alias_frequency(fv, p.rate))
            col = th.accent if fv > p.rate / 2 + 1e-9 else th.muted
            g = VGroup(canvas.label(f"f = {fv:.2f}", color=th.text),
                       canvas.label(f"fs / 2 = {p.rate / 2:g}", color=th.muted),
                       canvas.label(f"samples show {fa:.2f}", color=col if p.reconstruct else th.muted))
            g.arrange(RIGHT, buff=0.6)
            return g.move_to(canvas.point(0.5, 0.95))

        axis = Line([left, base, 0], [left + width, base, 0], color=th.grid, stroke_width=1.5)
        x_label = canvas.label(p.x_label, color=th.muted).next_to(axis, DOWN, buff=height / 2 + 0.15)
        x_label.align_to(axis, RIGHT)
        readout = always_redraw(readout_now)
        canvas.play(Create(axis), FadeIn(x_label), Create(sine), FadeIn(readout), run_time=th.t_normal)

        canvas.beat()
        samples = always_redraw(samples_now)
        canvas.play(FadeIn(samples), run_time=th.t_normal)
        if p.reconstruct:
            recon = always_redraw(recon_now)
            canvas.play(Create(recon), run_time=th.t_normal)
        for fv in p.frequencies[1:]:
            canvas.beat()
            canvas.play(f.animate.set_value(fv), run_time=th.t_slow * 1.5)

