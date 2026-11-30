"""Layout interface and geometry helpers.

To add a layout, create ``layouts/<name>.py`` with::

    @LAYOUTS.register
    class MyLayout(Layout):
        '''One-line summary (shown in VOCABULARY.md, CLI hints, LSP hover).

        Longer description: what goes where, which elements are allowed.
        '''
        name = "my-layout"
        regions = {"body": "what goes here"}

        def assign(self, slide): ...        # element -> region (document order kept)
        def geometry(self, content, theme, grow=0.0): ...  # region -> Rect
        def check(self, slide): ...         # list[Problem]

and a test in ``test/test_layouts.py``. Nothing else needs to change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar, Literal

from ..model import FIGURE_KINDS, VISUAL_KINDS, Slide
from ..theme import Theme

FRAME_W = 128 / 9  # manim default frame: 14.222 x 8 units (16:9)
FRAME_H = 8.0
TITLE_H = 0.75  # height reserved for a slide title
FOOTER_H = 0.35  # height reserved for the breadcrumb / logo footer

Align = Literal["top", "center"]


@dataclass(frozen=True)
class Rect:
    """Axis-aligned rectangle in manim coordinates (origin at the frame centre)."""

    left: float
    bottom: float
    right: float
    top: float

    @property
    def width(self) -> float:
        return self.right - self.left

    @property
    def height(self) -> float:
        return self.top - self.bottom

    @property
    def center(self) -> tuple[float, float]:
        return ((self.left + self.right) / 2, (self.bottom + self.top) / 2)

    def split_h(self, fraction: float, gap: float) -> tuple["Rect", "Rect"]:
        """Split into left/right; ``fraction`` is the width share of the left part."""
        x = self.left + (self.width - gap) * fraction
        return Rect(self.left, self.bottom, x, self.top), Rect(x + gap, self.bottom, self.right, self.top)

    def split_v(self, fraction: float, gap: float) -> tuple["Rect", "Rect"]:
        """Split into top/bottom; ``fraction`` is the height share of the top part."""
        y = self.top - (self.height - gap) * fraction
        return Rect(self.left, y, self.right, self.top), Rect(self.left, self.bottom, self.right, y - gap)

    def inset(self, dx: float, dy: float | None = None) -> "Rect":
        dy = dx if dy is None else dy
        return Rect(self.left + dx, self.bottom + dy, self.right - dx, self.top - dy)


def frame_rect() -> Rect:
    return Rect(-FRAME_W / 2, -FRAME_H / 2, FRAME_W / 2, FRAME_H / 2)


def content_rect(theme: Theme, with_title: bool = True) -> Rect:
    """The area below the title and above the footer, inside the margins."""
    f = frame_rect()
    top = f.top - theme.margin_top - ((TITLE_H + theme.title_gap) if with_title else 0)
    return Rect(f.left + theme.margin_x, f.bottom + theme.margin_bottom + FOOTER_H,
                f.right - theme.margin_x, top)


@dataclass
class Problem:
    """A layout rule violation (validate turns it into a 'layout-rule' diagnostic)."""

    message: str
    line: int
    hints: list[str] = field(default_factory=list)


class Layout:
    name: ClassVar[str]
    #: region name -> description (documentation)
    regions: ClassVar[dict[str, str]]
    #: vertical alignment of the stack inside each region (default "top")
    align: ClassVar[dict[str, Align]] = {}
    #: whether the slide title is drawn at the top
    show_title: ClassVar[bool] = True
    #: regions whose text is rendered smaller (captions)
    small_regions: ClassVar[tuple[str, ...]] = ()
    #: if set, the slide heading is typeset large into this region instead of the title bar
    title_region: ClassVar[str | None] = None
    #: dynamic layouts enlarge their text region (and shrink the figure) until the text fits
    dynamic: ClassVar[bool] = False

    def assign(self, slide: Slide) -> dict[str, list]:
        """Visual elements per region, in document order. Default: everything in the first."""
        first = next(iter(self.regions))
        return {first: [e for e in slide.elements if e.kind in VISUAL_KINDS]}

    def geometry(self, content: Rect, theme: Theme, grow: float = 0.0) -> dict[str, Rect]:
        """Region rectangles. ``grow`` (0..1) is only passed to ``dynamic`` layouts: how far
        the text region may take space from the figure (0 = default proportions)."""
        first = next(iter(self.regions))
        return {first: content}

    def check(self, slide: Slide) -> list[Problem]:
        return []


def visual(slide: Slide) -> list:
    return [e for e in slide.elements if e.kind in VISUAL_KINDS]


def figures(slide: Slide) -> list:
    return [e for e in slide.elements if e.kind in FIGURE_KINDS]


def no_column_breaks(slide: Slide, layout: str) -> list[Problem]:
    return [Problem(f"'|||' (column break) only works in the 'two-column' layout, not '{layout}'",
                    e.line) for e in slide.elements if e.kind == "column_break"]
