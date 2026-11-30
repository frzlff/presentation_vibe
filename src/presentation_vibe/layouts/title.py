from ..registry import LAYOUTS
from .base import Layout, Problem, Rect, no_column_breaks, visual


@LAYOUTS.register
class Title(Layout):
    """A statement slide: the heading large in the centre, optionally one line below it.

    Use it for a single message ("Sound is a pressure wave."). Allows at most two
    paragraphs or quotes and nothing else.
    """

    name = "title"
    regions = {"statement": "the heading, large and centred", "body": "up to two short paragraphs"}
    align = {"body": "center"}
    show_title = False
    title_region = "statement"

    def assign(self, slide):
        return {"statement": [], "body": visual(slide)}

    def geometry(self, content, theme, grow=0.0):
        mid = (content.top + content.bottom) / 2
        return {
            "statement": Rect(content.left, mid + 0.1, content.right, content.top),
            "body": Rect(content.left, content.bottom, content.right, mid - 0.2),
        }

    def check(self, slide):
        problems = no_column_breaks(slide, self.name)
        for e in visual(slide):
            if e.kind not in ("text", "quote"):
                problems.append(Problem(f"'title' slides hold only short text, not a {e.kind}",
                                        e.line, ["use 'bullets' or 'formula-focus' instead"]))
        if len([e for e in visual(slide) if e.kind in ("text", "quote")]) > 2:
            problems.append(Problem("'title' slides hold at most two paragraphs", slide.line))
        return problems
