"""Explaining equations term by term: colour a term, mark it, say what it does.

Typical use in a widget or a generated ``scene.py``::

    eq = canvas.tex(r"x(t) * r(t) = s(t)", isolate=["x(t)", "r(t)", "s(t)"])
    canvas.fit(eq, width=0.6, height=0.18, at=(0.5, 0.8))
    canvas.play(Write(eq))
    canvas.beat()
    marks = explain_term(canvas, eq, "x(t)", "the dry signal")
    canvas.beat()
    dismiss(canvas, eq, marks)
"""

from __future__ import annotations

from manim import DOWN, Create, Ellipse, FadeIn, FadeOut, Line, MathTex, SurroundingRectangle, VGroup

MARKS = ("circle", "box", "underline", "color")


def term(eq: MathTex, tex: str):
    """The part of ``eq`` for ``tex``; the term must be in ``isolate=[...]`` of canvas.tex."""
    part = eq.get_part_by_tex(tex)
    if part is None:
        raise KeyError(f"term {tex!r} is not isolated in the equation; pass isolate=[{tex!r}, ...]")
    return part


def mark_term(canvas, eq: MathTex, tex: str, mark: str = "circle", color: str | None = None):
    """A mark around a term: an ellipse ("circle"), a box, an underline, or nothing ("color")."""
    if mark not in MARKS:
        raise ValueError(f"mark must be one of {MARKS}")
    color = color or canvas.theme.accent
    part = term(eq, tex)
    sw = canvas.theme.stroke_width
    if mark == "circle":
        return Ellipse(width=part.width + 0.45, height=part.height + 0.4, color=color,
                       stroke_width=sw).move_to(part)
    if mark == "box":
        return SurroundingRectangle(part, color=color, buff=0.12, stroke_width=sw, corner_radius=0.06)
    if mark == "underline":
        return Line(part.get_corner(DOWN + [-1, 0, 0]), part.get_corner(DOWN + [1, 0, 0]),
                    color=color, stroke_width=sw).shift(DOWN * 0.12)
    return VGroup()


def explain_term(canvas, eq: MathTex, tex: str, caption: str, mark: str = "circle",
                 color: str | None = None, side=DOWN, play: bool = True) -> VGroup:
    """Colour a term, mark it and write a caption next to it. Returns (mark, caption).

    ``side`` is DOWN or UP (where the caption goes). With ``play=False`` nothing is played
    and the caller animates the returned group.
    """
    color = color or canvas.theme.accent
    part = term(eq, tex)
    m = mark_term(canvas, eq, tex, mark, color)
    label = canvas.label(caption, color=color)
    anchor = m if len(m.get_family()) > 1 or m.has_points() else part
    label.next_to(anchor, side, buff=0.2)
    group = VGroup(m, label)
    if play:
        anims = [part.animate.set_color(color), FadeIn(label, shift=-side * 0.1)]
        if m.has_points():
            anims.append(Create(m))
        canvas.play(*anims, run_time=canvas.theme.t_normal)
    return group


def dismiss(canvas, eq: MathTex, *groups: VGroup, restore_color: bool = True) -> None:
    """Remove marks/captions made by :func:`explain_term` (and reset the equation colour)."""
    anims = [FadeOut(g) for g in groups]
    if restore_color:
        anims.append(eq.animate.set_color(canvas.theme.text))
    canvas.play(*anims, run_time=canvas.theme.t_fast)

