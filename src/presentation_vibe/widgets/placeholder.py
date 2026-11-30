"""placeholder: a marked gap in a draft - a figure or a part someone else will supply."""

from __future__ import annotations

from manim import DOWN, DashedVMobject, FadeIn, RoundedRectangle, VGroup
from pydantic import Field

from ..registry import WIDGETS
from .base import Widget, WidgetParams


class PlaceholderParams(WidgetParams):
    title: str = Field(description="what goes here, e.g. 'Ear anatomy' (inline Markdown)")
    text: str = Field("", description="a sentence on what it should show (inline Markdown)")
    owner: str = Field("", description="who supplies it, e.g. 'Elie' (shown as 'TO DO · ELIE')")
    items: list[str] = Field(default_factory=list, description="topics to cover, listed small")


@WIDGETS.register
class Placeholder(Widget):
    """A dashed frame that marks what is still missing in a draft deck.

    Use it where a figure, a photo or a whole part will be supplied later: the frame
    fills the figure region and says TO DO (with the owner), what goes there, why, and
    the topics to cover. It renders like any figure, so the draft keeps its timing.
    """

    name = "placeholder"
    Params = PlaceholderParams
    beats = ["the frame with TO DO, the title, the text and the topics appears"]

    def animate(self, canvas):
        p, th = self.params, canvas.theme
        r = canvas.region
        frame = DashedVMobject(RoundedRectangle(width=r.width * 0.96, height=r.height * 0.94,
                                                corner_radius=0.15, color=th.muted,
                                                stroke_width=th.stroke_width * 0.5), num_dashes=120)
        frame.move_to(canvas.center)
        tag = canvas.label("to do" + (f" · {p.owner}" if p.owner else ""), color=th.accent)
        parts = [tag, canvas.text(f"**{p.title}**", width=r.width * 0.8, align="center")]
        if p.text:
            parts.append(canvas.text(p.text, small=True, color=th.muted, width=r.width * 0.8,
                                     align="center"))
        if p.items:
            parts.append(VGroup(*[canvas.text(f"– {i}", small=True, width=r.width * 0.8)
                                  for i in p.items]).arrange(DOWN, aligned_edge=[-1, 0, 0], buff=0.12))
        body = VGroup(*parts).arrange(DOWN, buff=0.3)
        if body.height > r.height * 0.85 or body.width > r.width * 0.9:
            body.scale(min(r.height * 0.85 / body.height, r.width * 0.9 / body.width))
        body.move_to(canvas.center)
        canvas.play(FadeIn(frame), FadeIn(body), run_time=th.t_normal)
