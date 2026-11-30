from ..registry import LAYOUTS
from .base import Layout, Problem, no_column_breaks, visual


@LAYOUTS.register
class Bullets(Layout):
    """Title and one column of content, stacked from the top.

    The workhorse: paragraphs, bullet lists, formulas, quotes, and at most one figure
    (picture, widget or described animation), which gets the space left below the text.
    """

    name = "bullets"
    regions = {"body": "all content, stacked top to bottom"}

    def check(self, slide):
        problems = no_column_breaks(slide, self.name)
        figs = [e for e in visual(slide) if e.kind in ("image", "widget", "animate")]
        if len(figs) > 1:
            problems.append(Problem(f"'bullets' holds at most one figure, this slide has "
                                    f"{len(figs)}", figs[1].line,
                                    ["use 'two-column' for two figures, or split the slide"]))
        return problems
