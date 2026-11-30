"""The slide master: what is drawn around the content, and the slides made from front matter.

:class:`SlideMaster` is the neutral master. It only reads the theme, so colours, fonts, logo
and wordmark change without code. For another *composition*, a theme folder has a
``master.py`` with ``class Master(SlideMaster)`` overriding the methods that differ
(docs/THEMES.md). Methods that play get the running scene; the others return mobjects.
"""

from __future__ import annotations

from functools import lru_cache

from manim import DOWN, LEFT, RIGHT, UP, Create, FadeIn, Line, Mobject, VGroup, Write

from . import manim_setup  # noqa: F401  (before any manim object is created)
from .elements import Picture, label
from .inline import parse_inline
from .layouts.base import FRAME_H, FRAME_W
from .model import Deck, Divider
from .theme import Theme, get_theme, load_module
from .typeset import body_style, label_style, title_style, typeset


class SlideMaster:
    """Title slide, closing slide, dividers and footer of one deck in one theme."""

    def __init__(self, deck: Deck, theme: Theme):
        self.deck = deck
        self.theme = theme

    @property
    def left(self) -> float:
        """x of the left margin."""
        return -FRAME_W / 2 + self.theme.margin_x

    # ---- parts ---------------------------------------------------------------------------
    def logo(self, height: float) -> Mobject | None:
        """The theme's logo, or None if it has none."""
        path = self.theme.logo_path
        return Picture(str(path)).scale_to_fit_height(height) if path else None

    def wordmark(self) -> VGroup:
        """The organisation, bottom left on the title and closing slides (may be empty)."""
        if not self.theme.wordmark:
            return VGroup()
        mark = label(self.theme.wordmark, self.theme, self.theme.accent)
        return mark.move_to([self.left + mark.width / 2,
                             -FRAME_H / 2 + self.theme.margin_bottom + 0.1, 0])

    def motif(self, title: Mobject) -> VGroup:
        """Decoration left of a top-level divider's / the closing title; placed by the caller."""
        return VGroup(Line(DOWN, UP, color=self.theme.accent, stroke_width=self.theme.stroke_width * 2)
                      .scale_to_fit_height(title.height + 0.4))

    def footer(self, number: int | None, total: int | None) -> VGroup:
        """Deck title · subtitle bottom-left, slide number ``N / TOTAL`` and logo bottom-right."""
        th, meta = self.theme, self.deck.meta
        g = VGroup()
        y = -FRAME_H / 2 + th.margin_bottom
        right = FRAME_W / 2 - th.margin_x
        mark = self.logo(0.32)
        if mark is not None:
            mark.move_to([right - mark.width / 2, y + 0.02, 0])
            g.add(mark)
            right -= mark.width + 0.35
        if number is not None and total:
            num = typeset(parse_inline(f"{number} / {total}"), label_style(th, th.accent), 3)
            num.move_to([right - num.width / 2, y, 0])
            g.add(num)
            right -= num.width + 0.5
        text = " · ".join(x for x in (meta.title, meta.subtitle) if x)
        if text:
            crumb = typeset(parse_inline(text), label_style(th), 20)
            if crumb.width > right - self.left:
                crumb.scale_to_fit_width(right - self.left)
            crumb.move_to([self.left + crumb.width / 2, y, 0])
            g.add(crumb)
        return g

    def byline(self) -> str:
        return " · ".join(x for x in (self.deck.meta.author, self.deck.meta.date) if x)

    # ---- slides --------------------------------------------------------------------------
    def title_layout(self) -> tuple[Mobject | None, VGroup, VGroup]:
        """Logo, text block (title, subtitle, byline) and wordmark of the title slide.

        A long title wraps to several lines and would push the byline into the wordmark at
        the bottom; then logo and text are lifted together (at most up to the top margin).
        """
        th, meta = self.theme, self.deck.meta
        mark = self.logo(1.6)
        title = typeset(parse_inline(meta.title), title_style(th, th.size_display), 9.5)
        if mark is not None:
            mark.move_to([self.left + max(mark.width / 2, 0.8), 0.9, 0])  # a slot 1.6 wide
            title.next_to(mark, RIGHT, buff=0.8).align_to(mark, UP)
        else:
            title.move_to([self.left + title.width / 2, 0, 0]).align_to([0, 1.7, 0], UP)
        group = VGroup(title)
        if meta.subtitle:
            sub = typeset(parse_inline(meta.subtitle), body_style(th), 9.5)
            group.add(sub.next_to(title, DOWN, buff=0.35).align_to(title, LEFT))
        if self.byline():
            by = label(self.byline(), th, th.accent)
            group.add(by.next_to(group, DOWN, buff=0.6).align_to(title, LEFT))
        wordmark = self.wordmark()
        floor = wordmark.get_top()[1] if len(wordmark) else -FRAME_H / 2 + th.margin_bottom
        lift = floor + 0.4 - group.get_bottom()[1]
        if lift > 0:
            top = max(m.get_top()[1] for m in (mark, group) if m is not None)
            lift = min(lift, max(FRAME_H / 2 - th.margin_top - top, 0))
            for m in (mark, group):
                if m is not None:
                    m.shift(UP * lift)
        return mark, group, wordmark

    def title(self, scene) -> None:
        """Title slide from the front matter: the logo is drawn, the title written."""
        th = self.theme
        mark, group, wordmark = self.title_layout()
        if mark is not None:
            scene.play(Create(mark, run_time=th.t_slow, lag_ratio=0.1),
                       FadeIn(wordmark, run_time=th.t_normal))
        else:
            scene.add(wordmark)
        scene.play(Write(group[0], run_time=th.t_normal), FadeIn(group[1:], run_time=th.t_normal))

    def end(self, scene) -> None:
        """Closing slide from the front matter: ``end_title`` (default "Thank you"),
        ``end_subtitle`` (default: the deck title), author · date and ``contact``."""
        th, meta = self.theme, self.deck.meta
        title = typeset(parse_inline(meta.end_title), title_style(th, th.size_display * 1.15), 9.5)
        motif = self.motif(title)
        motif.move_to([self.left + motif.width / 2, 0.9, 0])
        title.next_to(motif, RIGHT, buff=0.5)
        group = VGroup()
        sub_text = meta.end_subtitle if meta.end_subtitle is not None else meta.title
        if sub_text:
            group.add(typeset(parse_inline(sub_text), body_style(th), 9)
                      .next_to(title, DOWN, buff=0.4).align_to(title, LEFT))
        for line in (self.byline(), meta.contact):
            if line:
                lab = label(line, th, th.accent if line == meta.contact else th.muted)
                lab.next_to(group if len(group) else title, DOWN, buff=0.45 if len(group) < 2 else 0.2)
                group.add(lab.align_to(title, LEFT))
        scene.play(Create(motif, lag_ratio=0.3), FadeIn(self.wordmark()), run_time=th.t_normal)
        scene.play(Write(title), run_time=th.t_normal)
        if len(group):
            scene.play(FadeIn(group, shift=UP * 0.1, lag_ratio=0.2), run_time=th.t_normal)

    def divider(self, scene, d: Divider) -> None:
        """Divider slide. Depth 0: motif and a large title; deeper: rule, trail and title."""
        th = self.theme
        if d.depth == 0:
            title = typeset(parse_inline(d.title), title_style(th, th.size_display), 9.5)
            motif = self.motif(title)
            motif.move_to([self.left + motif.width / 2, 0.6, 0])
            title.next_to(motif, RIGHT, buff=0.5)
            scene.play(Create(motif, lag_ratio=0.3), run_time=th.t_normal)
        else:
            title = typeset(parse_inline(d.title), title_style(th, th.size_title * 1.35), 11)
            title.move_to([self.left + title.width / 2, 0.2, 0])
            rule = Line([self.left, 0, 0], [self.left + 1.2, 0, 0], color=th.accent,
                        stroke_width=th.stroke_width)
            rule.next_to(title, UP, buff=0.35).align_to(title, LEFT)
            trail = typeset(parse_inline(" · ".join(d.trail)), label_style(th, th.accent), 12) \
                if d.trail else VGroup()
            trail.next_to(rule, UP, buff=0.25).align_to(title, LEFT)
            scene.play(Create(rule), FadeIn(trail), run_time=th.t_fast)
        scene.play(Write(title), run_time=th.t_normal)
        if d.subtitle:
            top = d.depth == 0
            sub = typeset(parse_inline(d.subtitle), body_style(th), 8.5 if top else 10)
            sub.next_to(title, DOWN, buff=0.4 if top else 0.35).align_to(title, LEFT)
            scene.play(FadeIn(sub, shift=UP * 0.15) if top else FadeIn(sub), run_time=th.t_fast)


@lru_cache(maxsize=None)
def master_class(theme_name: str) -> type[SlideMaster]:
    """``Master`` from the theme's ``master.py``, or the neutral master if it has none."""
    path = get_theme(theme_name).directory / "master.py"
    return load_module(path, "master").Master if path.is_file() else SlideMaster


def get_master(deck: Deck) -> SlideMaster:
    theme = get_theme(deck.meta.theme)
    return master_class(theme.name)(deck, theme)
