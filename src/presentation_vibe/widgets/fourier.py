"""fourier: a signal rebuilt term by term from sinusoids, with its spectrum growing beside it."""

from __future__ import annotations

from typing import Literal

import numpy as np
from manim import DOWN, LEFT, RIGHT, Create, FadeIn, FadeOut, Line, ReplacementTransform, VGroup, VMobject
from pydantic import Field

from ..library.expr import check_expr, evaluate
from ..library.spectral import partial_sum, series_terms
from ..registry import WIDGETS
from .base import Widget, WidgetParams


class FourierParams(WidgetParams):
    signal: str = Field(description="the signal on x in [0, 1], a numpy expression, e.g. "
                        "'rect(2*x - 0.5)' (fourier: one period) or '1 - abs(2*x - 1)' (sine: a "
                        "plucked string)")
    basis: Literal["fourier", "sine"] = Field("fourier", description="fourier: cosines of every "
                                              "frequency k (a periodic signal); sine: standing "
                                              "waves sin(k pi x) of a string fixed at both ends")
    terms: int = Field(5, description="terms added one click each (zero terms are skipped)", ge=1, le=12)
    final: int | None = Field(None, description="a last click jumps to this many terms (e.g. 40)",
                              ge=2, le=400)
    periods: int = Field(2, description="fourier: periods shown", ge=1, le=4)
    spectrum: bool = Field(True, description="draw the amplitude of each term as a stem on the right")
    x_label: str = Field("", description="label under the signal (label font, uppercase)")


@WIDGETS.register
class Fourier(Widget):
    """A signal rebuilt from sinusoids: each click adds one term to the sum and to the spectrum.

    The target signal is drawn faintly; the partial sum (accent) starts at its mean. Per
    click the next term appears below as a second-accent sinusoid, its amplitude rises as a stem in
    the spectrum on the right, and the sum morphs to include it. ``basis: sine`` uses the
    standing waves of a fixed string, so a plucked shape becomes a sum of modes.
    """

    name = "fourier"
    Params = FourierParams
    beats = ["the target signal is drawn faintly; the partial sum starts at its mean; the "
             "empty spectrum appears",
             "each click adds one term: it is shown below in the second accent, its stem rises in the "
             "spectrum, the sum morphs to include it",
             "with final: a last click jumps to that many terms"]

    def extra_checks(self):
        err = check_expr(self.params.signal)
        return [("signal", err)] if err else []

    def animate(self, canvas):
        p, th = self.params, canvas.theme
        f = lambda x: evaluate(p.signal, x=x)  # noqa: E731
        mean, terms = series_terms(f, p.basis, p.terms)
        r = canvas.region
        span = p.periods if p.basis == "fourier" else 1
        x = np.linspace(0, span, 900)
        xf = x % 1.0 if p.basis == "fourier" else x
        target = np.broadcast_to(f(xf), x.shape).astype(float)
        scale = max(np.abs(target).max(), np.abs(partial_sum(mean, terms, xf)).max(), 1e-6)

        sig_w = r.width * (0.6 if p.spectrum else 0.9)
        main_h, sub_h = r.height * 0.46, r.height * 0.18
        left = canvas.point(0.04, 0)[0]
        main_y, sub_y = canvas.point(0, 0.64)[1], canvas.point(0, 0.16)[1]

        def curve(y, base, height, color, width=th.stroke_width * 0.7):
            c = VMobject(stroke_color=color, stroke_width=width)
            c.set_points_as_corners(np.column_stack(
                [left + x / span * sig_w, base + y / scale * height / 2, np.zeros_like(x)]))
            return c

        axis = Line([left, main_y, 0], [left + sig_w, main_y, 0], color=th.grid, stroke_width=1.5)
        sub_axis = Line([left, sub_y, 0], [left + sig_w, sub_y, 0], color=th.grid, stroke_width=1.5)
        goal = curve(target, main_y, main_h, th.muted, th.stroke_width * 0.5)
        total = curve(np.full_like(x, mean), main_y, main_h, th.accent)
        parts = [axis, sub_axis, goal]
        if p.x_label:
            parts.append(canvas.label(p.x_label).next_to(axis, DOWN, buff=0.1).align_to(axis, RIGHT)
                         .shift(DOWN * main_h * 0.5))
        sum_label = canvas.label("sum of 0 terms", color=th.accent).move_to(
            [left, main_y + main_h / 2 + 0.25, 0], aligned_edge=LEFT)
        term_label = canvas.label("", color=th.accent_alt)

        # the spectrum: stems over k
        spec = VGroup()
        many = series_terms(f, p.basis, p.final)[1] if p.final else terms
        k_max = max((t.k for t in many), default=1.0)
        a_max = max(abs(t.amplitude) for t in many) if many else 1.0
        sp_left, sp_w = canvas.point(0.7, 0)[0], r.width * 0.27
        sp_base, sp_h = canvas.point(0, 0.22)[1], r.height * 0.62

        def k_x(k):
            return sp_left + (k / (k_max + 1)) * sp_w

        if p.spectrum:
            spec.add(Line([sp_left, sp_base, 0], [sp_left + sp_w, sp_base, 0], color=th.grid,
                          stroke_width=1.5))
            spec.add(canvas.label("amplitude", color=th.muted).move_to([sp_left, sp_base + sp_h + 0.25, 0],
                                                                       aligned_edge=LEFT))
            spec.add(canvas.label("k" if p.basis == "sine" else "frequency", color=th.muted)
                     .next_to(spec[0], DOWN, buff=0.12).align_to(spec[0], RIGHT))

        canvas.play(FadeIn(*parts), Create(goal), run_time=th.t_slow)
        canvas.play(FadeIn(total), FadeIn(sum_label), FadeIn(spec), run_time=th.t_normal)

        shown: list = []
        for n, term in enumerate(terms, start=1):
            canvas.beat()
            y_term = term(xf)
            comp = curve(y_term, sub_y, sub_h * 2, th.accent_alt)
            new_total = curve(partial_sum(mean, terms[:n], xf), main_y, main_h, th.accent)
            name = f"k = {term.k:g}"
            new_term_label = canvas.label(f"term {n}  ·  {name}", color=th.accent_alt).move_to(
                [left, sub_y + sub_h + 0.2, 0], aligned_edge=LEFT)
            new_sum_label = canvas.label(f"sum of {n} term{'s' if n > 1 else ''}", color=th.accent
                                         ).move_to(sum_label, aligned_edge=LEFT)
            anims = [ReplacementTransform(term_label, new_term_label),
                     ReplacementTransform(sum_label, new_sum_label)]
            stem = None
            if p.spectrum:
                stem = Line([k_x(term.k), sp_base, 0],
                            [k_x(term.k), sp_base + abs(term.amplitude) / a_max * sp_h, 0],
                            color=th.accent, stroke_width=th.stroke_width)
            if shown:
                anims.append(FadeOut(shown.pop()))
            canvas.play(Create(comp), *anims, run_time=th.t_normal)
            term_label, sum_label = new_term_label, new_sum_label
            moves = [ReplacementTransform(total, new_total)]
            if stem is not None:
                moves.append(Create(stem))
            canvas.play(comp.copy().animate.set_opacity(0), *moves, run_time=th.t_normal)
            total = new_total
            shown.append(comp)

        if p.final:
            canvas.beat()
            new_total = curve(partial_sum(mean, many, xf), main_y, main_h, th.accent)
            stems = VGroup(*[Line([k_x(t.k), sp_base, 0],
                                  [k_x(t.k), sp_base + abs(t.amplitude) / a_max * sp_h, 0],
                                  color=th.accent, stroke_width=th.stroke_width * 0.6)
                             for t in many[len(terms):]]) if p.spectrum else VGroup()
            new_sum_label = canvas.label(f"sum of {len(many)} terms", color=th.accent).move_to(
                sum_label, aligned_edge=LEFT)
            anims = [ReplacementTransform(total, new_total), ReplacementTransform(sum_label, new_sum_label),
                     FadeOut(term_label)]
            if shown:
                anims.append(FadeOut(shown.pop()))
            if len(stems):
                anims.append(FadeIn(stems, lag_ratio=0.05))
            canvas.play(*anims, run_time=th.t_slow)

