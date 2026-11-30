from ..registry import LAYOUTS
from .base import Layout, Problem, no_column_breaks, visual


@LAYOUTS.register
class FormulaFocus(Layout):
    """One formula (or a ```math derivation) large in the centre, text as captions below.

    Formulas and derivations go to the centre region in document order; paragraphs and
    lists become small captions underneath. Dynamic: a long caption takes space from the
    formula region before the slide counts as overflowing.
    """

    name = "formula-focus"
    regions = {"formula": "formulas and derivations, centred", "caption": "text below, small"}
    align = {"formula": "center", "caption": "center"}
    small_regions = ("caption",)
    dynamic = True

    def assign(self, slide):
        vis = visual(slide)
        return {"formula": [e for e in vis if e.kind in ("formula", "derivation")],
                "caption": [e for e in vis if e.kind not in ("formula", "derivation")]}

    def geometry(self, content, theme, grow=0.0):
        formula, caption = content.split_v(0.68 - 0.18 * grow, 0.3)
        return {"formula": formula, "caption": caption}

    def check(self, slide):
        problems = no_column_breaks(slide, self.name)
        a = self.assign(slide)
        if not a["formula"]:
            problems.append(Problem("'formula-focus' needs a $$ formula $$ or a ```math block",
                                    slide.line))
        for e in a["caption"]:
            if e.kind in ("image", "widget", "animate"):
                problems.append(Problem(f"'formula-focus' has no room for a {e.kind}", e.line,
                                        ["use 'image-right' or 'full-figure'"]))
        return problems
