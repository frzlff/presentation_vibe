"""Typesetting: styled runs -> manim mobjects with line wrapping. manim has no text flow,
so this module does it: words are measured, broken greedily into lines of a given width
and each line is rendered as one Pango ``MarkupText`` (inline math as ``MathTex``), lines
aligned on a common baseline.
"""

from __future__ import annotations

import html
from dataclasses import dataclass
from functools import lru_cache

from manim import LEFT, RIGHT, UP, MarkupText, MathTex, TexTemplate, VGroup, VMobject

from . import manim_setup  # noqa: F401  (before any manim object is created)
from .inline import Run
from .theme import Theme, register_fonts

_NO_DESCENDER = set("abcdefhiklmnorstuvwxzABCDEFGHIJKLMNOPRSTUVWXYZ0123456789")
LINE_PITCH = 3.0  # baseline-to-baseline distance in x-heights (~1.35 em)


@dataclass(frozen=True)
class TextStyle:
    font: str
    size: float
    color: str
    weight: str = "NORMAL"  # NORMAL | LIGHT | BOLD
    letter_spacing: int = 0  # Pango units
    uppercase: bool = False
    code_font: str = "DejaVu Sans Mono"


def body_style(theme: Theme, small: bool = False) -> TextStyle:
    return TextStyle(theme.font_body, theme.size_small if small else theme.size_body, theme.text,
                     "LIGHT", code_font=theme.font_code)


def title_style(theme: Theme, size: float | None = None) -> TextStyle:
    return TextStyle(theme.font_title, size or theme.size_title, theme.text, "BOLD",
                     code_font=theme.font_code)


def label_style(theme: Theme, color: str | None = None, size: float | None = None) -> TextStyle:
    return TextStyle(theme.font_label, size or theme.size_label, color or theme.muted, "NORMAL",
                     theme.label_letter_spacing, uppercase=theme.label_uppercase,
                     code_font=theme.font_code)


def make_tex_template(packages: tuple[str, ...] = ()) -> TexTemplate:
    t = TexTemplate()
    for p in ("amsmath", "amssymb", "bm", *packages):
        t.add_to_preamble(rf"\usepackage{{{p}}}")
    return t


def _markup(run: Run, style: TextStyle) -> str:
    text = run.text.upper() if style.uppercase else run.text
    s = html.escape(text, quote=False)
    if run.code:
        s = f'<span font_family="{style.code_font}">{s}</span>'
    if run.bold:
        s = f'<span weight="bold">{s}</span>'
    if run.italic:
        s = f"<i>{s}</i>"
    return s


def _text_mob(markup: str, style: TextStyle) -> MarkupText:
    register_fonts()
    if style.letter_spacing:
        markup = f'<span letter_spacing="{style.letter_spacing}">{markup}</span>'
    return MarkupText(markup, font=style.font, font_size=style.size, color=style.color,
                      weight=style.weight)


@lru_cache(maxsize=4096)
def _measure(markup: str, style: TextStyle) -> float:
    return _text_mob(markup, style).width


@lru_cache(maxsize=64)
def _metrics(style: TextStyle) -> tuple[float, float]:
    """(width of a space, x-height-ish line unit) for a style."""
    space = _measure("x x", style) - 2 * _measure("x", style)
    unit = _text_mob("x", style).height
    return max(space, 0.05), unit


def _baseline(mob: MarkupText, plain: str) -> float:
    """y of the baseline: bottom of the glyphs without descenders."""
    chars = [c for c in plain if not c.isspace()]
    glyphs = mob.submobjects
    if len(chars) == len(glyphs):
        ys = [g.get_bottom()[1] for c, g in zip(chars, glyphs) if c in _NO_DESCENDER]
        if ys:
            return min(ys)
    return mob.get_bottom()[1]


def inline_math(tex: str, style: TextStyle, tex_template: TexTemplate) -> VMobject:
    """Inline formula matched to the text: same x-height, and a known baseline.

    TeX sets a reference ``x`` in the same run; its height is scaled to the text's x-height
    and its bottom is the formula's baseline (stored as ``_baseline_offset`` from the centre).
    """
    m = MathTex("x", tex, font_size=style.size, color=style.color, tex_template=tex_template)
    _, unit = _metrics(style)
    m.scale(unit / max(m[0].height, 1e-6))
    body = m[1]
    body._baseline_offset = m[0].get_bottom()[1] - body.get_center()[1]  # type: ignore[attr-defined]
    return body


# a token is one word (list of styled pieces) or one math chunk
@dataclass
class _Tok:
    pieces: list[Run]
    math: bool = False
    space_before: bool = True


def _tokenize(runs: list[Run]) -> list[_Tok]:
    toks: list[_Tok] = []
    pending_space = False
    for r in runs:
        if r.math:
            toks.append(_Tok([r], math=True, space_before=pending_space or not toks))
            pending_space = False
            continue
        parts = r.text.split(" ")
        for k, part in enumerate(parts):
            if k > 0:
                pending_space = True
            if not part:
                continue
            if toks and not pending_space and not toks[-1].math:
                toks[-1].pieces.append(Run(part, r.bold, r.italic, r.code))
            else:
                toks.append(_Tok([Run(part, r.bold, r.italic, r.code)],
                                 space_before=pending_space or not toks))
            pending_space = False
    if toks:
        toks[0].space_before = False
    return toks


def typeset(runs: list[Run], style: TextStyle, width: float, tex_template: TexTemplate | None = None,
            align: str = "left") -> VGroup:
    """Flow ``runs`` into lines no wider than ``width``. Returns a VGroup of lines.

    The group's top-left is at the origin's top-left convention of manim: place it with
    ``.move_to`` / ``.align_to`` afterwards.
    """
    toks = _tokenize(runs)
    if not toks:
        return VGroup()
    space, unit = _metrics(style)
    tex_template = tex_template or make_tex_template()

    def math_mob(t: _Tok) -> VMobject:
        return inline_math(t.pieces[0].text, style, tex_template)

    widths: list[float] = []
    math_cache: dict[int, VMobject] = {}
    for i, t in enumerate(toks):
        if t.math:
            math_cache[i] = math_mob(t)
            widths.append(math_cache[i].width)
        else:
            widths.append(_measure("".join(_markup(p, style) for p in t.pieces), style))

    # greedy line breaking
    lines: list[list[int]] = [[]]
    cur = 0.0
    for i, w in enumerate(widths):
        add = w + (space if lines[-1] and toks[i].space_before else 0)
        if lines[-1] and cur + add > width:
            lines.append([i])
            cur = w
        else:
            lines[-1].append(i)
            cur += add

    rendered = VGroup()
    for li, idxs in enumerate(lines):
        line = _render_line([toks[i] for i in idxs], idxs, math_cache, style, space)
        if line.width > width * 1.001:  # measurement drift: never exceed the box
            line.scale_to_fit_width(width)
        baseline = getattr(line, "_baseline", line.get_bottom()[1])
        line.shift(UP * (-li * unit * LINE_PITCH - baseline))
        rendered.add(line)
    if align == "center":
        for line in rendered:
            line.set_x(0)
    else:
        for line in rendered:
            line.align_to(rendered, LEFT)
    return rendered


def _render_line(toks: list[_Tok], idxs: list[int], math_cache: dict[int, MathTex],
                 style: TextStyle, space: float) -> VGroup:
    """One line: consecutive text tokens are joined into one MarkupText segment."""
    segments: list[tuple[str, object]] = []  # ("text", (markup, plain)) | ("math", MathTex)
    buf_markup, buf_plain = [], []
    for t, i in zip(toks, idxs):
        if t.math:
            if buf_markup:
                segments.append(("text", ("".join(buf_markup), "".join(buf_plain))))
                buf_markup, buf_plain = [], []
            segments.append(("math", (math_cache[i], t.space_before)))
        else:
            sep = " " if (t.space_before and buf_markup) else ""
            buf_markup.append(sep + "".join(_markup(p, style) for p in t.pieces))
            buf_plain.append(sep + "".join(p.text for p in t.pieces))
    if buf_markup:
        segments.append(("text", ("".join(buf_markup), "".join(buf_plain))))

    line = VGroup()
    baseline = None
    x = 0.0
    math_items = []
    for kind, payload in segments:
        if kind == "text":
            markup, plain = payload
            mob = _text_mob(markup, style)
            b = _baseline(mob, plain.upper() if style.uppercase else plain)
            mob.shift(RIGHT * (x - mob.get_left()[0]))
            if baseline is None:
                baseline = b
            else:
                mob.shift(UP * (baseline - b))
            x = mob.get_right()[0] + space
            line.add(mob)
        else:
            mob, _ = payload
            mob = mob.copy()
            mob.shift(RIGHT * (x - mob.get_left()[0]))
            x = mob.get_right()[0] + space
            math_items.append(mob)
            line.add(mob)
    if baseline is None:  # math only
        baseline = 0.0
    for mob in math_items:  # sit every formula on the text baseline
        mob.set_y(baseline - mob._baseline_offset)
    line._baseline = baseline  # type: ignore[attr-defined]
    return line
