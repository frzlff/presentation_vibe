"""Canvas: the API that widgets and described animations draw through.

A canvas is a manim-slides scene restricted to one *region* of one slide, plus the theme
and the deck's paths. Widgets and generated ``scene.py`` files only talk to the canvas::

    def animate(canvas):
        eq = canvas.tex(r"x(t) * r(t) = s(t)", isolate=["x(t)", "r(t)", "s(t)"])
        canvas.fit(eq, height=0.25)
        canvas.play(Write(eq))
        canvas.beat()                      # click
        ...

Rules: build inside ``canvas.region``; take colours / fonts / sizes / timings from
``canvas.theme``; load files with ``canvas.asset(...)`` (never open paths directly).
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
from manim import MathTex, Mobject, VGroup

from . import manim_setup  # noqa: F401  (before any manim object is created)
from .inline import parse_inline
from .layouts.base import Rect
from .paths import resolve_asset
from .theme import Theme
from .typeset import body_style, label_style, make_tex_template, typeset


class Canvas:
    """One slide region of a running scene, with the theme and the deck's paths."""

    def __init__(self, scene, theme: Theme, region: Rect, deck_dir: Path,
                 tex_template=None):
        self.scene = scene
        self.theme = theme
        self.region = region
        self.deck_dir = deck_dir
        self.tex_template = tex_template or make_tex_template()

    # ---- time -----------------------------------------------------------------------
    def play(self, *animations, **kwargs) -> None:
        """Play animations (same as ``Scene.play``)."""
        self.scene.play(*animations, **kwargs)

    def wait(self, seconds: float | None = None) -> None:
        """Hold still (default: the theme's short pause)."""
        self.scene.wait(seconds if seconds is not None else self.theme.t_fast)

    def beat(self, notes: str = "") -> None:
        """End the current beat: the presenter clicks to continue."""
        self.scene.next_slide(notes=notes)

    def add(self, *mobjects: Mobject) -> None:
        """Show mobjects immediately, without animation."""
        self.scene.add(*mobjects)

    def remove(self, *mobjects: Mobject) -> None:
        """Remove mobjects immediately, without animation."""
        self.scene.remove(*mobjects)

    def sound(self, ref: str, gain: float | None = None) -> None:
        """Start playing an audio asset now (it keeps playing across animations)."""
        self.scene.add_sound(str(self.asset(ref)), gain=gain)

    # ---- space ----------------------------------------------------------------------
    @property
    def center(self) -> np.ndarray:
        """Centre of the region as a manim point."""
        x, y = self.region.center
        return np.array([x, y, 0.0])

    def point(self, fx: float, fy: float) -> np.ndarray:
        """A point by fractions of the region: (0, 0) bottom-left, (1, 1) top-right."""
        r = self.region
        return np.array([r.left + fx * r.width, r.bottom + fy * r.height, 0.0])

    def fit(self, mob: Mobject, width: float = 1.0, height: float = 1.0,
            at: tuple[float, float] = (0.5, 0.5), grow: bool = True) -> Mobject:
        """Scale ``mob`` to fit a box of the given region fractions, centred at ``at``."""
        w, h = self.region.width * width, self.region.height * height
        s = min(w / max(mob.width, 1e-6), h / max(mob.height, 1e-6))
        if grow or s < 1:
            mob.scale(s)
        mob.move_to(self.point(*at))
        return mob

    # ---- content --------------------------------------------------------------------
    def asset(self, ref: str) -> Path:
        """Resolve a deck path (relative to the deck, or themes/... / data/...)."""
        p = resolve_asset(ref, self.deck_dir)
        if not p.exists():
            raise FileNotFoundError(f"asset not found: {ref} (resolved to {p})")
        return p

    def text(self, markdown: str, small: bool = False, color: str | None = None,
             width: float | None = None, align: str = "left") -> VGroup:
        """Body text (inline Markdown allowed), wrapped to ``width`` (default: region)."""
        style = body_style(self.theme, small)
        if color:
            style = type(style)(**{**style.__dict__, "color": color})
        return typeset(parse_inline(markdown), style, width or self.region.width,
                       self.tex_template, align)

    def label(self, text: str, color: str | None = None, size: float | None = None) -> VGroup:
        """An uppercase label in the label font (annotations, axis names, captions)."""
        return typeset(parse_inline(text), label_style(self.theme, color, size), 1e3,
                       self.tex_template)

    def tex(self, tex: str | Iterable[str], color: str | None = None, size: float | None = None,
            isolate: list[str] | None = None) -> MathTex:
        """A formula in the deck's LaTeX template; ``isolate`` makes terms addressable."""
        parts = [tex] if isinstance(tex, str) else list(tex)
        return MathTex(*parts, color=color or self.theme.text,
                       font_size=size or self.theme.size_formula,
                       tex_template=self.tex_template, substrings_to_isolate=isolate or [])
