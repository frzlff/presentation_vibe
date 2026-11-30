from ..registry import LAYOUTS
from .base import Layout, Problem, figures, no_column_breaks, visual

FIGURE_GAP = 0.5  # air between the figure and its caption


@LAYOUTS.register
class FullFigure(Layout):
    """One figure filling the slide; text elements become a small caption underneath.

    The figure is a picture, a widget or a described animation (```animate). This is the
    layout for most explanatory animations. Dynamic: a long caption takes space from the
    figure (the caption region grows from 14 % up to 30 % of the height) before the slide
    counts as overflowing.
    """

    name = "full-figure"
    regions = {"figure": "the one figure, as large as possible", "caption": "text, small"}
    align = {"figure": "center", "caption": "center"}
    small_regions = ("caption",)
    dynamic = True

    def assign(self, slide):
        figs = figures(slide)
        return {"figure": figs, "caption": [e for e in visual(slide) if e not in figs]}

    def geometry(self, content, theme, grow=0.0):
        figure, caption = content.split_v(0.86 - 0.16 * grow, FIGURE_GAP)
        return {"figure": figure, "caption": caption}

    def check(self, slide):
        problems = no_column_breaks(slide, self.name)
        figs = figures(slide)
        if len(figs) != 1:
            problems.append(Problem(f"'full-figure' needs exactly one figure, found {len(figs)}",
                                    figs[1].line if len(figs) > 1 else slide.line,
                                    ["a figure is ![alt](picture), a widget block or an "
                                     "```animate block"]))
        return problems
