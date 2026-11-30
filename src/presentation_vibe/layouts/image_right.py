from ..registry import LAYOUTS
from .base import Layout, Problem, Rect, figures, no_column_breaks, visual

BLEED = 0.07  # share of the content width a vignetted picture reaches under the text


@LAYOUTS.register
class ImageRight(Layout):
    """Text on the left, one figure on the right (picture, widget or described animation).

    The figure takes 55 % of the width. All non-figure elements stack on the left. Dynamic:
    if the text does not fit, the text column widens (45 % up to 60 %) and the figure shrinks.
    A picture with ``vignette=`` (faded edges) is larger: it reaches 7 % of the width under
    the text column, behind the text, so the text may overlap its faded edge.
    """

    name = "image-right"
    regions = {"text": "all text, formulas and lists", "figure": "the one figure"}
    align = {"figure": "center"}
    dynamic = True

    bleed = False  # set by assign: the figure is a vignetted picture that may reach under the text

    def assign(self, slide):
        figs = figures(slide)
        self.bleed = any(getattr(f, "vignette", None) for f in figs)
        return {"text": [e for e in visual(slide) if e not in figs], "figure": figs}

    def geometry(self, content, theme, grow=0.0):
        text, figure = content.split_h(0.45 + 0.15 * grow, 0.5)
        if self.bleed:
            figure = Rect(text.right - BLEED * content.width, figure.bottom, figure.right,
                          figure.top)
        return {"text": text, "figure": figure}

    def check(self, slide):
        problems = no_column_breaks(slide, self.name)
        figs = figures(slide)
        if len(figs) != 1:
            problems.append(Problem(f"'image-right' needs exactly one figure, found {len(figs)}",
                                    figs[1].line if len(figs) > 1 else slide.line,
                                    ["a figure is ![alt](picture), a widget block or an "
                                     "```animate block"]))
        return problems
