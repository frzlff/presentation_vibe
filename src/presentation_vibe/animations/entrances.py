"""The built-in entrance animations."""

from __future__ import annotations

from manim import UP, Create, FadeIn, GrowFromCenter, Write

from ..registry import ANIMATIONS
from .base import ALL_KINDS as _ALL
from .base import VECTOR_KINDS as _VECTOR
from .base import Entrance


@ANIMATIONS.register
class NoAnim(Entrance):
    """Appear instantly, without animation."""

    name = "none"
    applies_to = _ALL

    def make(self, mob, theme):
        return None


@ANIMATIONS.register
class Fade(Entrance):
    """Fade in. The default for elements without ``anim=`` (they fade in together)."""

    name = "fade"
    applies_to = _ALL

    def make(self, mob, theme):
        return FadeIn(mob, run_time=theme.t_fast)


@ANIMATIONS.register
class Rise(Entrance):
    """Fade in while rising slightly from below."""

    name = "rise"
    applies_to = _ALL

    def make(self, mob, theme):
        return FadeIn(mob, shift=UP * 0.25, run_time=theme.t_normal * 0.7)


@ANIMATIONS.register
class WriteIn(Entrance):
    """Write strokes, then fill: text and formulas appear as if handwritten."""

    name = "write"
    applies_to = _VECTOR

    def make(self, mob, theme):
        return Write(mob, run_time=theme.t_normal * 1.5)


@ANIMATIONS.register
class Draw(Entrance):
    """Trace the outline of vector graphics (SVG pictures, formulas) stroke by stroke."""

    name = "draw"
    applies_to = _VECTOR

    def make(self, mob, theme):
        return Create(mob, run_time=theme.t_slow, lag_ratio=0.05)


@ANIMATIONS.register
class Grow(Entrance):
    """Grow from the centre of the element."""

    name = "grow"
    applies_to = _ALL

    def make(self, mob, theme):
        return GrowFromCenter(mob, run_time=theme.t_normal * 0.7)
