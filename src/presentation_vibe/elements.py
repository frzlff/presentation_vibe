"""Elements -> mobjects, and stacking them into layout regions (with overflow detection).

``place_slide`` is used both by the builder (to render) and by ``check`` (to find content
that does not fit), so what ``check`` reports is exactly what the render would do.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from manim import DOWN, LEFT, RIGHT, UP, Dot, ImageMobject, Line, MathTex, Mobject, SVGMobject, VGroup

from . import manim_setup  # noqa: F401  (before any manim object is created)
from .inline import Run, parse_inline
from .layouts.base import Layout, Rect, content_rect
from .model import Deck, Slide
from .paths import resolve_asset
from .theme import Theme
from .typeset import TextStyle, body_style, label_style, make_tex_template, title_style, typeset

MIN_FIGURE_SHARE = 0.3  # a figure needs at least this share of its region's height


@dataclass
class Placed:
    """One element, built and positioned. Figures (widget / animate) only reserve ``rect``."""

    element: object
    mob: Mobject | None = None
    rect: Rect | None = None
    parts: list[tuple[object, Mobject]] = field(default_factory=list)  # bullets: (item, mob)
    steps: list[MathTex] = field(default_factory=list)  # derivations
    credit: Mobject | None = None  # picture credit, placed centred under ``mob``


@dataclass
class SlidePlacement:
    title: Mobject | None
    regions: dict[str, list[Placed]]
    by_element: dict[int, Placed]
    problems: list[tuple[str, int, list[str]]]  # (message, line, hints) -> 'overflow'


class BuildCtx:
    def __init__(self, deck: Deck, theme: Theme):
        self.deck = deck
        self.theme = theme
        self.deck_dir = deck.deck_dir
        self.tex_template = make_tex_template(tuple(deck.meta.latex_packages))


def _with(style: TextStyle, **kw) -> TextStyle:
    return TextStyle(**{**style.__dict__, **kw})


def _private_copy(path: Path) -> Path:
    """A copy of ``path`` inside this process's media dir.

    manim writes ``<name>_.svg`` next to the SVG it parses and deletes it afterwards;
    parallel renders of slides that share a picture would delete each other's file.
    """
    import hashlib
    import shutil

    from manim import config

    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    dest = Path(config.media_dir) / "svg_sources" / f"{path.stem}-{digest}{path.suffix}"
    if not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    return dest


class Picture(SVGMobject):
    """An SVG whose stroke widths scale with it (manim keeps them absolute by default).

    The SVG is loaded at its natural size, where one SVG unit is one manim unit; manim draws
    ``stroke_width`` 1 as 0.01 units, so SVG stroke widths are multiplied by 100 once and
    then scaled with every ``scale()``.
    """

    def __init__(self, path: str, **kwargs):
        super().__init__(str(_private_copy(Path(path))), height=None, width=None, **kwargs)
        for m in self.family_members_with_points():
            m.set_stroke(width=m.get_stroke_width() * 100)
        self.scale_to_fit_height(2.0)

    def scale(self, scale_factor: float, **kwargs):
        # manim's scale_stroke=True applies the *group's* width (0) to all members: scale each
        widths = [(m, m.get_stroke_width()) for m in self.family_members_with_points()]
        super().scale(scale_factor, **kwargs)
        for m, w in widths:
            m.set_stroke(width=w * abs(scale_factor), family=False)
        return self


def vignette_mask(height: int, width: int, fade: float) -> np.ndarray:
    """Alpha factors (0..1, shape ``height`` x ``width``): 1 inside, easing to 0 at the edges
    over ``fade`` (fraction of each side, at most 0.5), smoothstep, so the picture dissolves
    into the background."""
    fade = min(max(fade, 1e-3), 0.5)

    def edge(n: int) -> np.ndarray:
        d = np.minimum(np.arange(n) + 0.5, n - np.arange(n) - 0.5) / n / fade
        d = np.clip(d, 0.0, 1.0)
        return d * d * (3 - 2 * d)

    return np.outer(edge(height), edge(width))


def picture(path: Path, opacity: float = 1.0, vignette: float = 0.0):
    """An SVG (vector, can be drawn) or raster picture with an opacity.

    ``vignette`` > 0 fades a raster picture's edges to transparent (see ``vignette_mask``).

    Raster opacity is applied to the alpha channel with PIL: ``ImageMobject.set_opacity``
    breaks the pixel array in manim 0.20.
    """
    if path.suffix.lower() == ".svg":
        mob = Picture(str(path))
        if opacity < 1:
            for m in mob.family_members_with_points():  # set_opacity would fill outlines
                m.set_fill(opacity=m.get_fill_opacity() * opacity, family=False)
                m.set_stroke(opacity=m.get_stroke_opacity() * opacity, family=False)
        return mob
    from PIL import Image

    arr = np.array(Image.open(path).convert("RGBA"))
    alpha = arr[..., 3].astype(np.float32) * opacity
    if vignette > 0:
        alpha = alpha * vignette_mask(arr.shape[0], arr.shape[1], vignette)
    arr[..., 3] = alpha.astype(np.uint8)
    return ImageMobject(arr)


def build_mobject(e, width: float, ctx: BuildCtx, small: bool, center: bool) -> Placed:
    th = ctx.theme
    style = body_style(th, small)
    align = "center" if center else "left"
    if e.kind == "text":
        return Placed(e, typeset(e.runs, style, width, ctx.tex_template, align))
    if e.kind == "quote":
        runs = [Run(r.text, r.bold, True, r.code, r.math) for r in e.runs]
        text = typeset(runs, style, width - 0.35, ctx.tex_template, align)
        bar = Line(UP * text.height / 2, DOWN * text.height / 2, color=th.accent,
                   stroke_width=th.stroke_width)
        bar.next_to(text, LEFT, buff=0.25)
        return Placed(e, VGroup(bar, text))
    if e.kind == "bullets":
        parts = []
        group = VGroup()
        counters: dict[int, int] = {}
        for it in e.items:
            indent = 0.5 * it.level
            item_style = style if it.level == 0 else _with(style, size=style.size * 0.85)
            if it.ordered:
                counters[it.level] = counters.get(it.level, 0) + 1
                marker = typeset(parse_inline(f"{counters[it.level]:02d}"),
                                 label_style(th, th.accent, item_style.size * 0.7), 10)
                gap = 0.55
            else:
                marker = Dot(radius=0.045 if it.level == 0 else 0.035, color=th.accent)
                gap = 0.35
            text = typeset(it.runs, item_style, width - indent - gap, ctx.tex_template)
            first_line = text[0] if len(text) else text
            marker.move_to([0, first_line.get_center()[1], 0]).set_x(indent + marker.width / 2)
            text.shift(RIGHT * (indent + gap - text.get_left()[0]))
            item = VGroup(marker, text)  # x is absolute (indent); only y is stacked
            if group.submobjects:
                item.shift(UP * (group.get_bottom()[1] - th.bullet_gap - item.get_top()[1]))
            group.add(item)
            parts.append((it, item))
        return Placed(e, group, parts=parts)
    if e.kind == "image":
        mob: Mobject = picture(resolve_asset(e.src, ctx.deck_dir), vignette=e.vignette or 0.0)
        if e.vignette:
            mob.set_z_index(-1)  # may reach under the text of the slide
        w = width * (e.width or 1.0)
        mob.scale(w / max(mob.width, 1e-6))
        credit = None
        if e.credit:
            credit = typeset(parse_inline(e.credit), label_style(th, size=th.size_label * 0.8),
                             width)
        return Placed(e, mob, credit=credit)
    if e.kind == "formula":
        size = th.size_formula * (0.7 if small else 1.0)
        mob = MathTex(e.tex, font_size=size, color=th.text, tex_template=ctx.tex_template)
        if mob.width > width:
            mob.scale_to_fit_width(width)
        return Placed(e, mob)
    if e.kind == "derivation":
        steps = [MathTex(s, font_size=th.size_formula, color=th.text, tex_template=ctx.tex_template)
                 for s in e.steps]
        for m in steps:
            if m.width > width:
                m.scale_to_fit_width(width)
        if e.mode == "stack":
            group = VGroup(*steps).arrange(DOWN, buff=th.para_gap, aligned_edge=LEFT)
        else:
            group = VGroup(*steps)
            for m in steps:
                m.move_to(steps[0])
        return Placed(e, group, steps=steps)
    if e.kind in ("widget", "animate"):
        return Placed(e)  # figure: gets a rect when stacked
    raise AssertionError(e.kind)


CREDIT_GAP = 0.1  # between a picture and its credit


def _credit_h(p: Placed) -> float:
    return p.credit.height + CREDIT_GAP if p.credit is not None else 0.0


def _is_figure(p: Placed) -> bool:
    return p.element.kind in ("widget", "animate") or p.element.kind == "image"


def stack(placed: list[Placed], rect: Rect, align: str, gap: float, center_x: bool
          ) -> list[tuple[str, int, list[str]]]:
    """Position ``placed`` top-to-bottom inside ``rect``. Returns overflow problems."""
    problems = []
    fixed = [p for p in placed if not _is_figure(p)]
    figs = [p for p in placed if _is_figure(p)]
    fixed_h = sum(p.mob.height for p in fixed)
    gaps = gap * max(len(placed) - 1, 0)
    free = rect.height - fixed_h - gaps
    if free < -1e-6:
        over = (fixed_h + gaps) / rect.height - 1
        first = placed[0].element
        problems.append((f"content is {over:.0%} taller than its region; split the slide or "
                         "shorten the text", first.line, ["slides should hold little text: "
                                                         "move details into speaker notes"]))
    if figs:
        share = free / len(figs)
        if share < rect.height * MIN_FIGURE_SHARE:
            problems.append(("not enough room left for the figure below the text", figs[0].element.line,
                             ["use 'image-right' or 'full-figure', or shorten the text"]))
        share = max(share, rect.height * MIN_FIGURE_SHARE)
        for p in figs:
            if p.mob is not None:  # picture: scale into its share
                s = min(1.0, (share - _credit_h(p)) / max(p.mob.height, 1e-6))
                p.mob.scale(s)
                if p.mob.width > rect.width:
                    p.mob.scale(rect.width / p.mob.width)
    total = sum((p.mob.height + _credit_h(p) if p.mob is not None else 0) for p in placed) + gaps
    total += sum(share for p in figs if p.mob is None) if figs else 0
    y = rect.top if align == "top" else (rect.top + rect.bottom) / 2 + total / 2
    cx = (rect.left + rect.right) / 2
    for p in placed:
        if p.mob is None:
            p.rect = Rect(rect.left, y - share, rect.right, y)
            y -= share + gap
            continue
        p.mob.move_to([cx if center_x else rect.left + p.mob.width / 2, y - p.mob.height / 2, 0])
        y -= p.mob.height
        if p.credit is not None:
            p.credit.move_to([p.mob.get_center()[0], y - CREDIT_GAP - p.credit.height / 2, 0])
            y -= _credit_h(p)
        y -= gap
    return problems


GROW_STEPS = (0.0, 0.25, 0.5, 0.75, 1.0)  # how far a dynamic layout may enlarge its text region


def place_slide(slide: Slide, layout: Layout, ctx: BuildCtx) -> SlidePlacement:
    """Lay out ``slide``. A layout with ``dynamic = True`` starts with its default geometry
    and enlarges the text region (``geometry(..., grow)``, the figure shrinks) in steps until
    the text fits. If it never fits, the default geometry's problems are reported."""
    first = _place(slide, layout, ctx, 0.0)
    if not (layout.dynamic and first.problems):
        return first
    for grow in GROW_STEPS[1:]:
        placement = _place(slide, layout, ctx, grow)
        if not placement.problems:
            return placement
    return first


def _place(slide: Slide, layout: Layout, ctx: BuildCtx, grow: float) -> SlidePlacement:
    th = ctx.theme
    content = content_rect(th, with_title=layout.show_title)
    assigned = layout.assign(slide)  # before geometry: a layout may adapt its regions to it
    regions = layout.geometry(content, th, grow)
    by_element: dict[int, Placed] = {}
    out: dict[str, list[Placed]] = {}
    problems = []
    title = None
    if layout.show_title:
        title = typeset(parse_inline(slide.title), title_style(th), content.width)
        title.move_to([content.left + title.width / 2, 0, 0])
        title.align_to([0, 4 - th.margin_top, 0], UP)
        if title.width > content.width + 1e-6 or len(title) > 1:
            problems.append(("the slide title needs more than one line; shorten it", slide.line, []))
    for region, elements in assigned.items():
        rect = regions[region]
        align = layout.align.get(region, "top")
        center_x = align == "center"
        small = region in layout.small_regions
        placed = []
        if layout.title_region == region:
            statement = typeset(parse_inline(slide.title), title_style(th, th.size_display),
                                rect.width, align="center")
            placed.append(Placed(slide, statement))
        placed += [build_mobject(e, rect.width, ctx, small, center_x) for e in elements]
        problems += stack(placed, rect, "center" if layout.title_region == region else align,
                          th.para_gap, center_x or layout.title_region == region)
        if layout.title_region == region:
            title = placed[0].mob
            placed = placed[1:]
        out[region] = placed
        for p in placed:
            by_element[id(p.element)] = p
    return SlidePlacement(title, out, by_element, problems)


def label(text: str, theme: Theme, color: str | None = None, size: float | None = None) -> VGroup:
    return typeset(parse_inline(text), label_style(theme, color, size), 20)

