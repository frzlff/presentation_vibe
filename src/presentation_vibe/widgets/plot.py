"""plot: axes and curves, drawn one series per beat."""

from __future__ import annotations

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Axes, Create, FadeIn, VGroup
from pydantic import Field, model_validator

from ..library.expr import check_expr, evaluate
from ..registry import WIDGETS
from .base import AssetPath, Widget, WidgetParams


class PlotParams(WidgetParams):
    functions: list[str] = Field(default_factory=list, description="numpy expressions of x, "
                                 "e.g. 'sin(2*pi*x)'; one series each")
    data: list[AssetPath] = Field(default_factory=list, description=".npy files: shape (N, 2) "
                                  "= (x, y) columns, or (N,) samples (x = index / sample_rate)")
    sample_rate: float = Field(1.0, description="for 1-D data: samples per x unit", gt=0)
    x_range: tuple[float, float] | None = Field(None, description="[min, max]; default: data")
    y_range: tuple[float, float] | None = Field(None, description="[min, max]; default: data")
    x_label: str = Field("", description="axis label (label font, uppercase)")
    y_label: str = Field("", description="axis label")
    labels: list[str] = Field(default_factory=list, description="one label per series")
    samples: int = Field(400, description="points per function curve", ge=10, le=10000)

    @model_validator(mode="after")
    def _some_series(self):
        if not self.functions and not self.data:
            raise ValueError("give at least one of 'functions' or 'data'")
        return self


@WIDGETS.register
class Plot(Widget):
    """Axes with one or more curves; each curve is drawn on its own beat.

    Curves come from numpy expressions of ``x`` (``functions``) and/or ``.npy`` files
    (``data``, typically produced by a recipe into ``derived/``). Colours follow the
    theme: accent, second accent, text.
    """

    name = "plot"
    Params = PlotParams
    beats = ["axes and labels appear, then the first curve is drawn",
             "each further click draws the next curve"]

    def extra_checks(self):
        out = []
        for f in self.params.functions:
            err = check_expr(f)
            if err:
                out.append(("functions", err))
        return out

    def series(self, canvas) -> list[tuple[np.ndarray, np.ndarray]]:
        p = self.params
        out = []
        for ref in p.data:
            arr = np.load(canvas.asset(ref))
            if arr.ndim == 1:
                out.append((np.arange(len(arr)) / p.sample_rate, arr))
            else:
                out.append((arr[:, 0], arr[:, 1]))
        x0, x1 = p.x_range or ((min(s[0].min() for s in out), max(s[0].max() for s in out))
                               if out else (0.0, 1.0))
        for f in p.functions:
            x = np.linspace(x0, x1, p.samples)
            out.append((x, np.broadcast_to(evaluate(f, x=x), x.shape)))
        return out

    def legend(self, canvas, colors: list[str], width: float) -> VGroup:
        """Series labels in one row (more rows if wider than ``width``), above the axes.

        Kept outside the axes so no curve can run through a label.
        """
        labels = [canvas.label(t, color=colors[k % 4]) for k, t in enumerate(self.params.labels)]
        legend = VGroup(*labels)
        if not labels:
            return legend
        legend.arrange(RIGHT, buff=0.5)
        cols = len(labels)
        while legend.width > width and cols > 1:
            cols -= 1
            legend.arrange_in_grid(cols=cols, buff=(0.5, 0.12), cell_alignment=RIGHT)
        return legend

    def animate(self, canvas):
        p, th = self.params, canvas.theme
        data = self.series(canvas)
        xs = np.concatenate([s[0] for s in data])
        ys = np.concatenate([s[1] for s in data])
        x_range = p.x_range or (float(xs.min()), float(xs.max()))
        y_lo, y_hi = p.y_range or (float(ys.min()), float(ys.max()))
        if y_hi - y_lo < 1e-9:
            y_lo, y_hi = y_lo - 1, y_hi + 1
        r = canvas.region
        colors = [th.accent, th.accent_alt, th.text, th.muted]
        legend = self.legend(canvas, colors, r.width * 0.86)
        legend_h = legend.height + 0.15 if len(legend) else 0.0
        axes = Axes(x_range=[*x_range, (x_range[1] - x_range[0]) / 4],
                    y_range=[y_lo, y_hi, (y_hi - y_lo) / 4],
                    x_length=r.width * 0.86, y_length=r.height * 0.78 - legend_h,
                    axis_config={"color": th.grid, "stroke_width": 2, "include_ticks": False},
                    tips=False)
        axes.move_to(canvas.point(0.53, 0.13), aligned_edge=DOWN)
        if len(legend):
            legend.next_to(axes, UP, buff=0.15).align_to(axes, RIGHT)
        labels = VGroup()
        if p.x_label:
            labels.add(canvas.label(p.x_label).next_to(axes, DOWN, buff=0.2).align_to(axes, RIGHT))
        if p.y_label:
            labels.add(canvas.label(p.y_label).rotate(np.pi / 2).next_to(axes, LEFT, buff=0.2)
                       .align_to(axes, UP))
        canvas.play(Create(axes), FadeIn(labels), run_time=th.t_normal)
        for k, (x, y) in enumerate(data):
            if k:
                canvas.beat()
            mask = (x >= x_range[0]) & (x <= x_range[1])
            curve = axes.plot_line_graph(x[mask], np.clip(y[mask], y_lo, y_hi),
                                         line_color=colors[k % 4], add_vertex_dots=False,
                                         stroke_width=th.stroke_width)
            anims = [Create(curve, run_time=th.t_slow)]
            if k < len(legend):
                anims.append(FadeIn(legend[k]))
            canvas.play(*anims)
