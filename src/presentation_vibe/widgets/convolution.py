"""convolution: the kernel is flipped, then slides over the signal; the output grows per click."""

from __future__ import annotations

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Create, FadeIn, FadeOut, Transform, Write
from pydantic import Field

from ..library.convolution import DiscreteConvolution, SlidingConvolution
from ..library.equation import dismiss, explain_term, term
from ..library.expr import check_expr, evaluate
from ..registry import WIDGETS
from .base import Widget, WidgetParams

MAX_COLUMNS = 22  # discrete: cells per row (signal + padding on both sides) that stay legible


class ConvolutionParams(WidgetParams):
    signal: str | list[float] = Field(description="f, the fixed function: a numpy expression of "
                                      "x such as 'rect(x)' (continuous), or sample values such "
                                      "as [1, 3, 3, 1] (discrete)")
    kernel: str | list[float] = Field(description="g, the function that is flipped and slides; "
                                      "the same kind as signal, e.g. 'exp(-2*x) * step(x)' or "
                                      "[1, 0, -1]")
    x_range: tuple[float, float] = Field((-3.0, 3.0), description="continuous: the tau and t axis")
    start: float | None = Field(None, description="continuous: t where the flipped kernel enters "
                                "(default: a sixth of the range from the left end)")
    stops: list[float] = Field(default_factory=list, description="one click each. Continuous: "
                               "values of t to slide to (default: the middle and a sixth from the "
                               "right end). Discrete: output indices n (default: every n)")
    flip: bool | None = Field(None, description="show the kernel as given and mirror it on its "
                              "own click (default: only if the kernel is not symmetric)")
    names: tuple[str, str] | None = Field(None, description="letters for signal and kernel "
                                          "(default: f, g continuous; x, h discrete)")
    formula: bool = Field(True, description="write the convolution formula at the top")
    result: str = Field("", description=r"LaTeX written on a last click, e.g. "
                        r"'\mathrm{rect} * \mathrm{rect} = \Lambda'")


@WIDGETS.register
class Convolution(Widget):
    """A kernel slides over a signal; the output grows one click at a time.

    Two modes, chosen by the parameters. **Continuous** (``signal`` and ``kernel`` are
    expressions of ``x``; ``rect``, ``tri`` and ``step`` are available): f(τ) on an upper
    axis, g(t − τ) sliding over it, the integrand shaded and its area traced as (f * g)(t)
    below. **Discrete** (both are lists of numbers): rows of number cells; per click the
    flipped kernel moves one cell, the overlapping samples light up, the sum of products is
    written out and y[n] is added. A kernel that is not symmetric is first shown as given
    and then mirrored, so the flip is visible.
    """

    name = "convolution"
    Params = ConvolutionParams
    beats = ["the formula, the axes (or cells) and the signal appear",
             "the kernel appears: as given if it is mirrored next (flip), else already flipped "
             "and shifted to the start",
             "with flip: one click mirrors the kernel, one click shifts it to the start",
             "each stop is one click: continuous, the kernel slides to the next t while the "
             "output is traced; discrete, it moves to the next n and y[n] is added",
             "with result: a last click writes it"]

    # ---- checks ---------------------------------------------------------------------------
    def discrete(self) -> bool:
        return isinstance(self.params.signal, list)

    def extra_checks(self):
        p, out = self.params, []
        if isinstance(p.signal, list) != isinstance(p.kernel, list):
            return [("kernel", "signal and kernel must be of the same kind: two expressions "
                     "(continuous) or two lists of numbers (discrete)")]
        if self.discrete():
            if not p.signal or not p.kernel:
                out.append(("signal" if not p.signal else "kernel", "needs at least one value"))
                return out
            cols = len(p.signal) + 2 * (len(p.kernel) - 1)
            if cols > MAX_COLUMNS:
                out.append(("signal", f"{cols} cells per row (signal plus kernel padding) are "
                            f"too many to read; keep it at {MAX_COLUMNS} or fewer"))
            n_out = len(p.signal) + len(p.kernel) - 1
            bad = [s for s in p.stops if s != int(s) or not 0 <= s < n_out]
            if bad:
                out.append(("stops", f"discrete stops are output indices 0..{n_out - 1}, "
                            f"got {bad}"))
        else:
            for name in ("signal", "kernel"):
                err = check_expr(getattr(p, name))
                if err:
                    out.append((name, err))
            lo, hi = p.x_range
            if lo >= hi:
                out.append(("x_range", "needs [min, max] with min < max"))
            bad = [s for s in [*p.stops, *([p.start] if p.start is not None else [])]
                   if not lo <= s <= hi]
            if bad:
                out.append(("stops", f"t values must lie in x_range {list(p.x_range)}, got {bad}"))
        return out

    # ---- animation ------------------------------------------------------------------------
    def animate(self, canvas):
        if self.discrete():
            self._discrete(canvas)
        else:
            self._continuous(canvas)
        if self.params.result:
            canvas.beat()
            self._write_result(canvas)

    def _fn(self, src: str):
        def fn(x):
            with np.errstate(all="ignore"):
                y = np.broadcast_to(evaluate(src, x=np.asarray(x, float)), np.shape(x))
            return np.nan_to_num(np.asarray(y, float), nan=0.0, posinf=0.0, neginf=0.0)
        return fn

    def _continuous(self, canvas):
        p, th = self.params, canvas.theme
        f_name, g_name = p.names or ("f", "g")
        f, g = self._fn(p.signal), self._fn(p.kernel)
        lo, hi = p.x_range
        third = (hi - lo) / 6
        start = p.start if p.start is not None else lo + third
        stops = p.stops or [(lo + hi) / 2, hi - third]
        u = np.linspace(-(hi - lo), hi - lo, 2001)
        flip = p.flip if p.flip is not None else not np.allclose(g(u), g(-u), atol=1e-6)

        small = th.size_small
        g_tex = rf"{g_name}(t-\tau)"
        eq = None
        if p.formula:
            eq = canvas.tex(rf"({f_name} * {g_name})(t) = \int {f_name}(\tau)\, {g_tex}\, d\tau",
                            isolate=[rf"{f_name}(\tau)", g_tex])
            term(eq, rf"{f_name}(\tau)").set_color(th.accent)
            term(eq, g_tex).set_color(th.accent_alt)
            canvas.fit(eq, width=0.6, height=0.15, at=(0.5, 0.9))
        top = 0.57 if p.formula else 0.66
        conv = SlidingConvolution(canvas, f, g, tau_range=(lo, hi), t_start=start,
                                  upper_box=(0.5, top, 0.86, 0.24),
                                  lower_box=(0.5, top - 0.39, 0.86, 0.24))
        self._conv = conv
        up, low = conv.upper, conv.lower
        r = canvas.region

        def beside(m, curve, side):
            """Diagonally above the curve's peak (its outermost top point on ``side``),
            mirrored to the other side if it would leave the region."""
            pts = curve.points
            if not len(pts):
                return m.next_to(up.c2p(0, 0), UP + side, buff=0.1)
            top = pts[np.isclose(pts[:, 1], pts[:, 1].max(), atol=1e-3)]
            peak = top[np.argmax(top[:, 0] * side[0])]
            m.next_to(peak, UP + side, buff=0.1)
            if m.get_right()[0] > r.right or m.get_left()[0] < r.left:
                m.next_to(peak, UP - side, buff=0.1)
            return m

        f_label = beside(canvas.tex(rf"{f_name}(\tau)", color=th.accent, size=small),
                         conv.f_curve, LEFT)
        axis_labels = [canvas.tex(r"\tau", color=th.muted, size=small).next_to(up.x_axis, RIGHT, 0.15),
                       canvas.tex(r"t", color=th.muted, size=small).next_to(low.x_axis, RIGHT, 0.15),
                       canvas.tex(rf"({f_name} * {g_name})(t)", size=small).next_to(
                           low.c2p(lo, conv.out.max()), RIGHT, 0.1)]

        if eq is not None:
            canvas.play(Write(eq), run_time=th.t_normal)
        canvas.play(Create(up), Create(low), FadeIn(*axis_labels), run_time=th.t_normal)
        canvas.play(Create(conv.f_curve), FadeIn(f_label), run_time=th.t_slow)

        def g_label(tex):
            m = canvas.tex(tex, color=th.accent_alt, size=small)
            return beside(m, conv.g_curve, RIGHT)

        def caption(text):
            if eq is None:
                return None
            return explain_term(canvas, eq, g_tex, text, mark="underline", color=th.accent_alt)

        canvas.beat()
        if flip:  # g as given, mirrored on its own click, then shifted
            conv.unflip()
            conv.g_curve.update()  # redraw now, so the label is placed at g(tau)
            label = g_label(rf"{g_name}(\tau)")
            canvas.play(FadeIn(conv.g_curve), FadeIn(label), run_time=th.t_normal)
            canvas.beat()
            cap = caption("flipped")
            canvas.play(conv.flip(run_time=th.t_slow), run_time=th.t_slow)
            canvas.play(Transform(label, g_label(rf"{g_name}(-\tau)")), run_time=th.t_fast)
            canvas.beat()
            if cap is not None:
                dismiss(canvas, eq, cap, restore_color=False)
            cap = caption("shifted by t")
            canvas.play(Transform(label, g_label(g_tex)), run_time=th.t_fast)
            label.add_updater(lambda m: beside(m, conv.g_curve, RIGHT))
            canvas.play(conv.slide_to(start, run_time=th.t_slow))
        else:
            cap = caption("flipped and shifted")
            label = g_label(g_tex)
            label.add_updater(lambda m: beside(m, conv.g_curve, RIGHT))
            canvas.play(FadeIn(conv.g_curve), FadeIn(label), run_time=th.t_normal)

        t, unit = start, (hi - lo) / 3
        for k, s in enumerate(stops):
            canvas.beat()
            if k == 0:
                if cap is not None:
                    dismiss(canvas, eq, cap, restore_color=False)
                canvas.add(conv.overlap, conv.trace, conv.guide, conv.dot)
            canvas.play(conv.slide_to(s, run_time=max(th.t_normal, 2 * th.t_slow * abs(s - t) / unit)))
            t = s

    def _discrete(self, canvas):
        p, th = self.params, canvas.theme
        x_name, h_name = p.names or ("x", "h")
        conv = DiscreteConvolution(canvas, p.signal, p.kernel, names=(x_name, h_name, "y"),
                                   box=(0.5, 0.42 if p.formula else 0.5, 0.94, 0.8))
        self._conv = conv
        h = np.asarray(p.kernel, float)
        flip = p.flip if p.flip is not None else not np.allclose(h, h[::-1])
        stops = [int(s) for s in p.stops] or list(range(conv.n_out))

        if p.formula:
            eq = canvas.tex(rf"y[n] = \sum_k {x_name}[k]\, {h_name}[n-k]",
                            isolate=[rf"{x_name}[k]", rf"{h_name}[n-k]"])
            term(eq, rf"{h_name}[n-k]").set_color(th.accent_alt)
            canvas.fit(eq, width=0.5, height=0.15, at=(0.5, 0.9))
            canvas.play(Write(eq), run_time=th.t_normal)
        canvas.play(FadeIn(conv.x_cells, conv.row_labels[0], conv.row_labels[2]), run_time=th.t_normal)

        canvas.beat()
        if flip:
            canvas.play(FadeIn(conv.h_cells, conv.row_labels[1]), run_time=th.t_normal)
            canvas.beat()
            canvas.play(conv.flip(run_time=th.t_slow))
        else:
            for j, cell in enumerate(conv.h_cells):  # already mirrored, waiting left of x
                cell.move_to(conv.col(-j, "h"))
            canvas.play(FadeIn(conv.h_cells, conv.row_labels[1]), run_time=th.t_normal)
        for n in stops:
            canvas.beat()
            conv.step(n)

    def _write_result(self, canvas):
        th, conv = canvas.theme, self._conv
        result = canvas.tex(self.params.result, size=th.size_small * 1.4)
        anims = []
        if isinstance(conv, SlidingConvolution):
            lo, hi = self.params.x_range
            result.move_to(conv.lower.c2p(hi - 0.16 * (hi - lo), conv.out.max()))
            anims.append(FadeOut(conv.guide, conv.dot))
        else:
            result.move_to(canvas.point(0.5, 0.06))
            if conv.sum.width:
                result.next_to(conv.sum, DOWN, buff=0.3)
        canvas.play(*anims, Write(result), run_time=th.t_normal)
        canvas.wait()
