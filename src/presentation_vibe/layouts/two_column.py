from ..registry import LAYOUTS
from .base import Layout, Problem


@LAYOUTS.register
class TwoColumn(Layout):
    """Title and two equal columns, split by a line containing only ``|||``.

    Everything before ``|||`` goes left, everything after goes right. Each column may
    hold one figure (picture, widget or described animation) below its text.
    """

    name = "two-column"
    regions = {"left": "content before |||", "right": "content after |||"}

    def assign(self, slide):
        out = {"left": [], "right": []}
        side = "left"
        for e in slide.elements:
            if e.kind == "column_break":
                side = "right"
            elif e.kind in ("text", "bullets", "image", "formula", "derivation", "widget",
                            "animate", "quote"):
                out[side].append(e)
        return out

    def geometry(self, content, theme, grow=0.0):
        left, right = content.split_h(0.5, 0.6)
        return {"left": left, "right": right}

    def check(self, slide):
        breaks = [e for e in slide.elements if e.kind == "column_break"]
        if len(breaks) != 1:
            line = breaks[1].line if len(breaks) > 1 else slide.line
            return [Problem(f"'two-column' needs exactly one '|||' line, found {len(breaks)}", line,
                            ["put '|||' alone on the line between the left and the right column"])]
        problems = []
        for side, els in self.assign(slide).items():
            figs = [e for e in els if e.kind in ("image", "widget", "animate")]
            if len(figs) > 1:
                problems.append(Problem(f"the {side} column holds {len(figs)} figures, at most 1",
                                        figs[1].line))
        return problems
