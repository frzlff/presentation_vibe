"""Convolution as a picture: one function (or sequence) slides over the other.

Continuous, in a widget or a generated ``scene.py``::

    rect = lambda x: (np.abs(x) <= 0.5).astype(float)
    conv = SlidingConvolution(canvas, rect, rect, tau_range=(-2.5, 2.5), t_start=-2)
    canvas.play(Create(conv.upper), Create(conv.f_curve))   # f(tau) on the upper axis
    canvas.play(FadeIn(conv.g_curve))                       # g(t - tau), flipped, at t_start
    canvas.add(conv.overlap, conv.trace, conv.dot, conv.guide)
    canvas.play(conv.slide_to(0.0, run_time=4))             # overlap shaded, output traced

Discrete, number cells (one click per output sample)::

    conv = DiscreteConvolution(canvas, [1, 3, 3, 1], [1, 0, -1])
    canvas.play(FadeIn(conv.x_cells, conv.row_labels))
    canvas.play(FadeIn(conv.h_cells))                       # h[k] as given
    canvas.play(conv.flip())                                # mirrored: h[-k]
    for n in range(conv.n_out):
        conv.step(n)                                        # shift, multiply, add
"""

from __future__ import annotations

from typing import Callable

import numpy as np
from manim import (
    DOWN,
    LEFT,
    UP,
    AnimationGroup,
    Axes,
    DashedLine,
    Dot,
    FadeIn,
    FadeOut,
    Square,
    Transform,
    ValueTracker,
    VGroup,
    VMobject,
    always_redraw,
    linear,
)

Fn = Callable[[np.ndarray], np.ndarray]


def convolution_integral(f: Fn, g: Fn, t: np.ndarray, tau: np.ndarray) -> np.ndarray:
    """(f * g)(t) = integral of f(tau) g(t - tau) d tau, by the trapezoid rule on ``tau``."""
    t = np.atleast_1d(np.asarray(t, float))
    fx = np.asarray(f(tau), float)
    return np.array([np.trapezoid(fx * np.asarray(g(ti - tau), float), tau) for ti in t])


def _points(axes: Axes, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return np.array([axes.c2p(xi, yi) for xi, yi in zip(x, y)])


class SlidingConvolution:
    """f(tau) on an upper axis, g(t - tau) sliding over it, (f * g)(t) traced below.

    Everything follows the ``ValueTracker`` ``t``: the flipped and shifted ``g_curve``, the
    shaded integrand f(tau) g(t - tau) (``overlap``, its area is the output), the output
    ``trace`` up to ``t`` on the ``lower`` axis, its ``dot`` and a dashed ``guide`` from
    tau = t down to the dot. Both axes share the horizontal scale, so the guide is
    vertical. ``slide_to(t)`` returns the animation that moves ``t`` at constant speed.
    To show the flip itself, call ``unflip()`` first (g_curve then shows g(tau)) and play
    ``flip()`` (it mirrors g about tau = 0 into g(-tau)); f and g may be signed.

    ``f`` and ``g`` are vectorised numpy functions. ``upper_box`` / ``lower_box`` are
    (centre x, centre y, width, height) as fractions of the canvas region. Colours come
    from the theme: f accent, g second accent, overlap and output in the text colour (area = value).
    """

    def __init__(self, canvas, f: Fn, g: Fn, tau_range: tuple[float, float] = (-3.0, 3.0),
                 t_start: float | None = None,
                 upper_box: tuple[float, float, float, float] = (0.5, 0.62, 0.86, 0.26),
                 lower_box: tuple[float, float, float, float] = (0.5, 0.2, 0.86, 0.26),
                 samples: int = 1201, fill_opacity: float = 0.35):
        th = canvas.theme
        r = canvas.region
        self.f, self.g = f, g
        lo, hi = tau_range
        self.tau = np.linspace(lo, hi, samples)
        self.t = ValueTracker(lo if t_start is None else t_start)
        #: 1 = g(t - tau); -1 = g(tau - t), the unflipped kernel; in between: mid-flip
        self.mirror = ValueTracker(1.0)
        # g is drawn from its own argument u: tau = t - mirror * u covers the axis for all t
        self.u = np.linspace(lo - hi, hi - lo, 2 * samples - 1)

        # the output on a dense grid; the trace is cut from it at the current t
        self.ts = np.linspace(lo, hi, samples)
        self.out = convolution_integral(f, g, self.ts, self.tau)
        fy, gy = np.asarray(f(self.tau), float), np.asarray(g(self.u), float)
        up_rng = (min(0.0, fy.min(), gy.min()) * 1.25, max(fy.max(), gy.max(), 1e-9) * 1.25)
        lo_rng = (min(0.0, self.out.min()) * 1.25, max(self.out.max(), 1e-9) * 1.25)
        if lo_rng[1] < 1e-6:  # an all-negative output still needs a top
            lo_rng = (lo_rng[0], -lo_rng[0] * 0.1)

        axis = {"color": th.grid, "stroke_width": 2, "include_ticks": False}

        def make_axes(box, y_rng):
            cx, cy, w, h = box
            span = y_rng[1] - y_rng[0]
            return Axes(x_range=[lo, hi, 1], y_range=[*y_rng, span], x_length=r.width * w,
                        y_length=r.height * h, axis_config=axis, tips=False
                        ).move_to(canvas.point(cx, cy))

        self.upper = make_axes(upper_box, up_rng)
        self.lower = make_axes(lower_box, lo_rng)
        sw = th.stroke_width

        self.f_curve = self._curve(self.upper, self.tau, f(self.tau), th.accent, sw)

        def g_now():
            tau = self.t.get_value() - self.mirror.get_value() * self.u
            keep = (tau >= lo) & (tau <= hi)
            return self._curve(self.upper, tau[keep], gy[keep], th.accent_alt, sw)

        def overlap_now():
            y = np.asarray(f(self.tau), float) * np.asarray(g(self.t.get_value() - self.tau), float)
            poly = VMobject(stroke_width=0).set_fill(th.text, opacity=fill_opacity)
            nz = np.flatnonzero(np.abs(y) > 1e-9)
            if len(nz) == 0:  # no overlap yet: an empty shape
                return poly
            a, b = max(nz[0] - 1, 0), min(nz[-1] + 2, len(y))
            pts = _points(self.upper, self.tau[a:b], y[a:b])
            base = _points(self.upper, self.tau[a:b][::-1], np.zeros(b - a))
            poly.set_points_as_corners(np.vstack([pts, base, pts[:1]]))
            return poly

        def trace_now():
            t = self.t.get_value()
            keep = self.ts < t
            x = np.append(self.ts[keep], t)
            y = np.append(self.out[keep], self.value(t))
            if len(x) < 2:
                x, y = np.array([lo, t]), np.array([0.0, self.value(t)])
            return self._curve(self.lower, x, y, th.text, sw, support_only=False)

        self.g_curve = always_redraw(g_now)
        self.overlap = always_redraw(overlap_now)
        self.trace = always_redraw(trace_now)
        self.dot = always_redraw(lambda: Dot(self.lower.c2p(self.t.get_value(),
                                                            self.value(self.t.get_value())),
                                             radius=0.06, color=th.text))
        self.guide = always_redraw(lambda: DashedLine(
            self.upper.c2p(self.t.get_value(), 0), self.lower.c2p(self.t.get_value(),
                                                                  self.value(self.t.get_value())),
            color=th.muted, stroke_width=sw * 0.4, dash_length=0.08))

    @staticmethod
    def _curve(axes: Axes, x: np.ndarray, y: np.ndarray, color: str, stroke_width: float,
               support_only: bool = True) -> VMobject:
        """A polyline through (x, y); with ``support_only`` only where y != 0 (plus one
        sample either side), so curves do not paint over each other along the baseline."""
        y = np.asarray(y, float)
        curve = VMobject(stroke_color=color, stroke_width=stroke_width)
        if not support_only:
            curve.set_points_as_corners(_points(axes, x, y))
            return curve
        nz = np.abs(y) > 1e-9
        on = nz.copy()  # the support, widened by one sample on each side
        on[1:] |= nz[:-1]
        on[:-1] |= nz[1:]
        edges = np.flatnonzero(np.diff(np.concatenate([[0], on.astype(int), [0]])))
        for a, b in zip(edges[::2], edges[1::2]):
            if b - a < 2:
                continue
            pts = _points(axes, x[a:b], y[a:b])
            curve.start_new_path(pts[0])
            curve.add_points_as_corners(pts[1:])
        return curve

    def value(self, t: float) -> float:
        """(f * g)(t), interpolated from the precomputed output."""
        return float(np.interp(t, self.ts, self.out))

    def slide_to(self, t: float, run_time: float = 4.0):
        """The animation that moves g to ``t`` at constant speed."""
        return self.t.animate(run_time=run_time, rate_func=linear).set_value(t)

    def unflip(self) -> None:
        """Show g as given, g(tau), at t = 0 (call before adding g_curve, then play flip())."""
        self.t.set_value(0.0)
        self.mirror.set_value(-1.0)

    def flip(self, run_time: float = 1.0):
        """The animation that mirrors g(tau) about tau = 0 into g(-tau)."""
        return self.mirror.animate(run_time=run_time).set_value(1.0)


def _fmt(v: float) -> str:
    """A sample value for a cell or a sum: integers without decimals, else 2 places."""
    v = float(v)
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return f"{v:.2f}".rstrip("0")


class DiscreteConvolution:
    """y[n] = sum_k x[k] h[n - k] with number cells: the kernel row slides one cell per step.

    Three rows of cells share one column grid: ``x_cells`` (x[k], k = 0..N-1), the
    kernel ``h_cells`` and the output (y[n] sits under column k = n, so it fills in under
    the kernel's right end). ``flip()`` mirrors the kernel from h[k] to h[-k];
    ``step(n)`` moves it to n, marks the overlapping x cells, writes the sum of products
    and adds y[n]. Missing x cells count as 0 (zero padding). ``row_labels`` holds
    x[k], h[k] (morphs to h[-k], h[n-k]) and y[n]; ``names`` changes the letters.

    ``box`` is (centre x, centre y, width, height) as fractions of the canvas region.
    Colours from the theme: kernel second accent, the cells in focus accent, everything else text.
    """

    def __init__(self, canvas, x, h, box: tuple[float, float, float, float] = (0.5, 0.42, 0.94, 0.8),
                 names: tuple[str, str, str] = ("x", "h", "y")):
        self.canvas = canvas
        th = self.theme = canvas.theme
        self.x = np.asarray(x, float)
        self.h = np.asarray(h, float)
        self.y = np.convolve(self.x, self.h)
        self.names = names
        N, M = len(self.x), len(self.h)
        self.n_out = N + M - 1
        self.k_min, self.k_max = -(M - 1), N + M - 2
        cols = self.k_max - self.k_min + 1 + 2  # + two columns for the row labels
        cx, cy, w, hgt = box
        r = canvas.region
        # rows x, h, y at a pitch of 1.3 cells, the sum of products underneath
        self.cell = min(r.width * w / cols, r.height * hgt / 4.8, 1.1)
        c = self.cell
        top = canvas.point(cx, cy)[1] + 2.4 * c
        self.row_y = {"x": top - 0.5 * c, "h": top - 1.8 * c, "y": top - 3.1 * c, "sum": top - 4.3 * c}
        self.x0 = canvas.point(cx, cy)[0] - (cols * c) / 2 + 2.5 * c  # centre of the first column
        self.size = min(th.size_body, c * 34)

        self.x_cells = VGroup(*[self._cell(v, k, "x", th.text) for k, v in enumerate(self.x)])
        # kernel as given: h[j] at column j
        self.h_cells = VGroup(*[self._cell(v, j, "h", th.accent_alt) for j, v in enumerate(self.h)])
        self.y_cells = VGroup()
        self.sum = VGroup()
        lab = self._row_label
        self.row_labels = VGroup(lab(f"{names[0]}[k]", "x"), lab(f"{names[1]}[k]", "h", th.accent_alt),
                                 lab(f"{names[2]}[n]", "y"))

    # ---- geometry ---------------------------------------------------------------------
    def col(self, k: float, row: str) -> np.ndarray:
        """Centre of the cell in column ``k`` of ``row`` ("x", "h", "y" or "sum")."""
        return np.array([self.x0 + (k - self.k_min) * self.cell, self.row_y[row], 0.0])

    def _cell(self, v: float, k: int, row: str, color: str) -> VGroup:
        sq = Square(self.cell * 0.9, color=color if row == "h" else self.theme.grid,
                    stroke_width=self.theme.stroke_width * 0.6)
        num = self.canvas.tex(_fmt(v), color=color, size=self.size)
        return VGroup(sq, num).move_to(self.col(k, row))

    def _row_label(self, tex: str, row: str, color: str | None = None):
        m = self.canvas.tex(tex, color=color or self.theme.muted,
                            size=max(self.size * 0.8, self.theme.size_small))
        return m.next_to(self.col(self.k_min, row) - [self.cell * 0.5, 0, 0], LEFT, buff=self.cell * 0.2)

    def _relabel(self, tex: str):
        new = self._row_label(tex, "h", self.theme.accent_alt)
        return Transform(self.row_labels[1], new)

    # ---- animations -------------------------------------------------------------------
    def flip(self, run_time: float = 1.0):
        """Mirror the kernel about k = 0: h[j] moves from column j to column -j."""
        moves = [cell.animate.move_to(self.col(-j, "h")) for j, cell in enumerate(self.h_cells)]
        return AnimationGroup(*moves, self._relabel(f"{self.names[1]}[-k]"), run_time=run_time)

    def shift_to(self, n: int, run_time: float = 1.0):
        """Move the (flipped) kernel so that h[j] sits at column n - j."""
        moves = [cell.animate.move_to(self.col(n - j, "h")) for j, cell in enumerate(self.h_cells)]
        return AnimationGroup(*moves, self._relabel(f"{self.names[1]}[n-k]"), run_time=run_time)

    def products(self, n: int) -> list[tuple[int, float, float]]:
        """(k, x[k], h[n-k]) for every column where both rows have a cell."""
        return [(k, self.x[k], self.h[n - k]) for k in range(len(self.x)) if 0 <= n - k < len(self.h)]

    def step(self, n: int) -> None:
        """Shift to n, mark the overlap, write the sum of products and add y[n] (plays)."""
        th, canvas = self.theme, self.canvas
        canvas.play(self.shift_to(n, run_time=th.t_normal),
                    *[FadeOut(m) for m in self.sum],
                    *[cell[0].animate.set_color(th.grid) for cell in self.x_cells],
                    *[cell[1].animate.set_color(th.text) for cell in self.y_cells])
        prods = self.products(n)
        terms = [rf"{_p(a)} \cdot {_p(b)}" for _, a, b in prods] or ["0"]
        tex = f"{self.names[2]}[{n}] = " + " + ".join(terms) + f" = {_fmt(self.y[n])}"
        self.sum = VGroup(canvas.tex(tex, size=max(self.size * 0.9, th.size_small)).move_to(
            [canvas.center[0], self.row_y["sum"], 0]))
        if self.sum.width > canvas.region.width:
            self.sum.scale_to_fit_width(canvas.region.width)
        out = self._cell(self.y[n], n, "y", th.accent)
        self.y_cells.add(out)
        canvas.play(*[self.x_cells[k][0].animate.set_color(th.accent) for k, _, _ in prods],
                    FadeIn(self.sum[0], shift=UP * 0.1), FadeIn(out, shift=DOWN * 0.1),
                    run_time=th.t_normal)


def _p(v: float) -> str:
    """A factor in a product: negative values in parentheses."""
    s = _fmt(v)
    return f"({s})" if v < 0 else s
