"""Structure: blocks -> :class:`~presentation_vibe.model.Deck`, applying the heading rule.

The heading rule
----------------
* The **deepest heading level used in the file is the slide level**.
* Every shallower heading is a **divider**: it announces the next part of the talk and
  gets a divider slide. Its depth is ``level - top_level``.
* A divider may carry one paragraph (its subtitle), speaker notes and ``{bg= opacity=}``.
* Levels may not be skipped (``#`` then ``###``).
* If only a few headings sit at the deepest level while dividers carry content, the
  deepest headings are reported as *stray* (one clear error instead of a flood).

This module also checks attribute *keys* and value *types* (syntax). Whether a layout,
animation or widget *name* exists is checked in :mod:`presentation_vibe.validate`.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from . import model as m
from .diagnostics import Diagnostic, Diagnostics, did_you_mean
from .inline import parse_inline, plain
from .parser import AUDIO_EXTENSIONS, Attrs, Block, ParsedDeck, parse

#: Attribute keys allowed at each place. Documented in docs/SYNTAX.md and used by the LSP.
ALLOWED_ATTRS: dict[str, dict[str, str]] = {
    "slide heading": {
        "layout": "required: the layout of this slide (see VOCABULARY.md)",
        "anim": "default entrance of this slide's elements without their own anim=; "
                "'none' = present from the first frame (e.g. text next to an animation)",
        "bg": "background picture (path)",
        "opacity": "background opacity, 0..1 (default 1)",
    },
    "divider heading": {
        "bg": "background picture (path)",
        "opacity": "background opacity, 0..1 (default 1)",
    },
    "paragraph": {"anim": "entrance animation"},
    "list item": {"anim": "entrance animation of this item"},
    "quote": {"anim": "entrance animation"},
    "image": {"anim": "entrance animation", "width": "fraction of the region width, 0..1",
              "credit": "owner / licence of the picture, small and centred under it",
              "vignette": "fade the edges into the background, 0..1 = width of the fade "
                          "(e.g. 0.25); in 'image-right' the picture may then reach under "
                          "the text. Raster pictures only"},
    "audio": {},
    "formula": {"anim": "entrance animation"},
    "math block": {"mode": "transform (default: each step morphs into the next) | stack"},
    "animate block": {"id": "required: unique id, the key of the generated code's cache",
                      "proprietary": "true: shows something of the theme's identity (its logo, "
                      "...); its code goes to themes/<theme>/animations/, so it is shared with "
                      "the theme, not with the deck (default false)"},
    "widget block": {},
}

MODES = ("transform", "stack")


@dataclass
class _Ctx:
    path: Path
    diags: Diagnostics

    def err(self, code: str, msg: str, line: int, col: int = 1, hints: list[str] | None = None,
            severity: str = "error") -> None:
        self.diags.append(Diagnostic(code, msg, self.path, line, col, hints=hints or [],
                                     severity=severity))  # type: ignore[arg-type]


def _check_attrs(ctx: _Ctx, attrs: Attrs, place: str, line: int) -> dict[str, Any]:
    """Return the allowed attributes with typed values; report the rest."""
    allowed = ALLOWED_ATTRS[place]
    out: dict[str, Any] = {}
    for key, val in attrs.values.items():
        if key not in allowed:
            hint = [f"allowed on a {place}: " + (", ".join(allowed) or "nothing")]
            ctx.err("unknown-attribute", f"unknown attribute '{key}' on a {place}"
                    + did_you_mean(key, allowed), attrs.line or line, attrs.col or 1, hint)
            continue
        if key in ("opacity", "width", "vignette"):
            try:
                f = float(val)
            except (TypeError, ValueError):
                ctx.err("bad-attribute-value", f"{key}={val!r} must be a number", attrs.line, attrs.col)
                continue
            if not (0.0 <= f <= 1.0) or (key in ("width", "vignette") and f == 0):
                ctx.err("bad-attribute-value", f"{key}={val} must be between 0 and 1",
                        attrs.line, attrs.col)
                continue
            out[key] = f
        elif key == "mode" and val not in MODES:
            ctx.err("bad-attribute-value", f"mode={val!r} is not one of {', '.join(MODES)}"
                    + did_you_mean(str(val), MODES), attrs.line, attrs.col)
        elif key == "proprietary":
            if val not in ("true", "false"):
                ctx.err("bad-attribute-value", f"proprietary={val!r} must be true or false",
                        attrs.line, attrs.col)
            out[key] = val == "true"
        elif val is True:
            ctx.err("bad-attribute-value", f"attribute '{key}' needs a value ({key}=...)",
                    attrs.line, attrs.col)
        else:
            out[key] = val
    return out


def _background(a: dict[str, Any], ctx: _Ctx, line: int) -> m.Background | None:
    if "bg" in a:
        return m.Background(src=a["bg"], opacity=a.get("opacity", 1.0))
    if "opacity" in a:
        ctx.err("bad-attribute-value", "opacity= without bg= has no effect", line)
    return None


def _element(ctx: _Ctx, b: Block) -> m.Element | None:
    if b.kind == "paragraph":
        a = _check_attrs(ctx, b.attrs, "paragraph", b.line)
        return m.Text(line=b.line, end_line=b.end_line, runs=parse_inline(b.text), anim=a.get("anim"))
    if b.kind == "quote":
        a = _check_attrs(ctx, b.attrs, "quote", b.line)
        return m.Quote(line=b.line, end_line=b.end_line, runs=parse_inline(b.text), anim=a.get("anim"))
    if b.kind == "image":
        if b.src.lower().endswith(AUDIO_EXTENSIONS):
            _check_attrs(ctx, b.attrs, "audio", b.line)
            return m.Audio(line=b.line, end_line=b.end_line, src=b.src, label=b.alt)
        a = _check_attrs(ctx, b.attrs, "image", b.line)
        return m.Image(line=b.line, end_line=b.end_line, src=b.src, alt=b.alt,
                       anim=a.get("anim"), width=a.get("width"), credit=a.get("credit"),
                       vignette=a.get("vignette"))
    if b.kind == "math":
        a = _check_attrs(ctx, b.attrs, "formula", b.line)
        return m.Formula(line=b.line, end_line=b.end_line, tex=b.text, anim=a.get("anim"))
    if b.kind == "list":
        items = []
        for it in b.items:
            a = _check_attrs(ctx, it.attrs, "list item", it.line)
            items.append(m.BulletItem(runs=parse_inline(it.text), level=it.level,
                                      ordered=it.ordered, line=it.line, anim=a.get("anim")))
        return m.Bullets(line=b.line, end_line=b.end_line, items=items)
    if b.kind == "pause":
        return m.Pause(line=b.line, end_line=b.end_line)
    if b.kind == "column_break":
        return m.ColumnBreak(line=b.line, end_line=b.end_line)
    if b.kind == "fence":
        return _fence(ctx, b)
    if b.kind == "hr":
        ctx.err("horizontal-rule", "'---' does not separate slides here", b.line,
                hints=["slides are defined by headings: start a new slide with a heading at the "
                       "slide level instead", "use '. . .' for a click pause inside a slide"])
        return None
    if b.kind == "table":
        ctx.err("unsupported-block", "tables are not supported yet", b.line,
                hints=["use a 'two-column' layout or describe it in an 'animate' block"])
        return None
    raise AssertionError(b.kind)


def _fence(ctx: _Ctx, b: Block) -> m.Element | None:
    import yaml

    if b.name == "math":
        a = _check_attrs(ctx, b.attrs, "math block", b.line)
        steps, step_lines = [], []
        for k, raw in enumerate(b.body):
            if raw.strip():
                steps.append(raw.strip())
                step_lines.append(b.body_line + k)
        if not steps:
            ctx.err("unsupported-block", "empty ```math block", b.line)
            return None
        return m.Derivation(line=b.line, end_line=b.end_line, steps=steps, step_lines=step_lines,
                            mode=a.get("mode", "transform"))
    if b.name == "animate":
        a = _check_attrs(ctx, b.attrs, "animate block", b.line)
        desc = "\n".join(b.body).strip()
        if "id" not in a:
            ctx.err("animate-id", "an ```animate block needs an id: ```animate {id=my-animation}",
                    b.line, hints=["the id names the folder animations/<id>/ that caches the "
                                   "generated code and the decisions behind it"])
            return None
        if not desc:
            ctx.err("unsupported-block", "empty ```animate block: describe the animation", b.line)
            return None
        return m.Animate(line=b.line, end_line=b.end_line, id=a["id"], description=desc,
                         proprietary=a.get("proprietary", False), body_line=b.body_line)
    if not b.name:
        ctx.err("unknown-block", "fenced block without a name", b.line,
                hints=["write ```math, ```animate {id=...} or ```<widget name>"])
        return None
    # widget (name checked against the vocabulary in validate)
    _check_attrs(ctx, b.attrs, "widget block", b.line)
    try:
        params = yaml.safe_load("\n".join(b.body)) or {}
    except yaml.YAMLError as e:
        mark = getattr(e, "problem_mark", None)
        ctx.err("widget-params", f"invalid YAML in ```{b.name}: {getattr(e, 'problem', e)}",
                b.body_line + (mark.line if mark else 0))
        return None
    if not isinstance(params, dict):
        ctx.err("widget-params", f"```{b.name} parameters must be YAML 'key: value' lines",
                b.body_line)
        return None
    return m.Widget(line=b.line, end_line=b.end_line, name=b.name, params=params,
                    body_line=b.body_line)


def _subtitle_ok(blocks: list[Block]) -> bool:
    visual = [b for b in blocks if b.kind != "notes"]
    return len(visual) == 0 or (len(visual) == 1 and visual[0].kind == "paragraph")


def build(parsed: ParsedDeck) -> tuple[m.Deck | None, Diagnostics]:
    """Apply the heading rule. Returns ``(deck, diagnostics)``; deck is None if unusable."""
    ctx = _Ctx(parsed.path, Diagnostics(parsed.diagnostics))

    # front matter
    try:
        meta = m.DeckMeta.model_validate(parsed.meta)
    except ValidationError as e:
        for er in e.errors():
            loc = ".".join(str(x) for x in er["loc"])
            msg = er["msg"]
            if er["type"] == "extra_forbidden":
                msg = f"unknown front-matter key '{loc}'" + did_you_mean(loc, m.DeckMeta.model_fields)
            elif er["type"] == "missing":
                msg = f"front matter needs '{loc}:'"
            else:
                msg = f"front matter '{loc}': {msg}"
            ctx.err("front-matter", msg, max(parsed.meta_line, 1),
                    hints=["allowed keys: " + ", ".join(m.DeckMeta.model_fields)])
        meta = m.DeckMeta(title=str(parsed.meta.get("title", parsed.path.stem)))

    blocks = parsed.blocks
    headings = [b for b in blocks if b.kind == "heading"]
    if not headings:
        ctx.err("no-slides", "the deck has no headings, so there are no slides",
                max(parsed.meta_end_line, 1), hints=["start a slide with e.g. "
                                                     "'## My first slide {layout=bullets}'"])
        return None, ctx.diags

    first_heading = blocks.index(headings[0])
    for b in blocks[:first_heading]:
        ctx.err("content-before-heading", "content before the first heading belongs to no slide",
                b.line, hints=["move it under a heading, or into the front matter"])

    top = min(h.level for h in headings)
    slide_level = max(h.level for h in headings)

    # skipped levels
    prev = top - 1
    for h in headings:
        if h.level > prev + 1:
            ctx.err("skipped-level", f"heading jumps from level {prev} to level {h.level}",
                    h.line, hints=[f"add a {'#' * (prev + 1)} heading above it, or make this one "
                                   f"{'#' * (prev + 1)}"])
        prev = h.level

    # group blocks under headings
    sections: list[tuple[Block, list[Block]]] = []
    for b in blocks[first_heading:]:
        if b.kind == "heading":
            sections.append((b, []))
        else:
            sections[-1][1].append(b)

    # stray deep heading guard
    deepest = [h for h, _ in sections if h.level == slide_level]
    loaded_dividers = [(h, body) for h, body in sections
                       if h.level < slide_level and not _subtitle_ok(body)]
    stray = bool(loaded_dividers) and len(deepest) < len(loaded_dividers) and slide_level > top
    if stray:
        where = ", ".join(str(h.line) for h in deepest)
        ctx.err("stray-deep-heading",
                f"level-{slide_level} headings appear only at line(s) {where}, which makes them "
                f"the slide level and turns {len(loaded_dividers)} headings with content into "
                "dividers", deepest[0].line,
                hints=[f"if those are slides, use {'#' * (slide_level - 1)} for them", "the deepest "
                       "heading level in a file is always the slide level"])
        for h in deepest[1:]:
            ctx.err("stray-deep-heading", f"stray level-{slide_level} heading (see line "
                    f"{deepest[0].line})", h.line)

    items: list[m.Divider | m.Slide] = []
    trail: list[tuple[int, str]] = []  # (level, title) of enclosing dividers
    number = 1 if meta.title_slide else 0
    for h, body in sections:
        title = plain(h.text)
        while trail and trail[-1][0] >= h.level:
            trail.pop()
        number += 1
        notes = " ".join(b.text for b in body if b.kind == "notes")
        if h.level < slide_level:
            attrs = h.attrs
            if "layout" in attrs.values:
                attrs = Attrs({k: v for k, v in attrs.values.items() if k != "layout"},
                              attrs.line, attrs.col, attrs.end_col)
                if not stray:  # with a stray heading the real cause is already reported
                    ctx.err("unknown-attribute",
                            f"'{title}' is a divider (level {h.level}; slide level is "
                            f"{slide_level}), dividers have no layout", h.attrs.line, h.attrs.col,
                            hints=["the deepest heading level in the file is the slide level",
                                   "remove {layout=...} or make the heading deeper"])
            a = _check_attrs(ctx, attrs, "divider heading", h.line)
            if not _subtitle_ok(body) and not stray:
                extra = next(b for b in body if b.kind not in ("notes",) and
                             not (b.kind == "paragraph" and b is body[0]))
                ctx.err("content-under-divider",
                        f"'{title}' is a divider (level {h.level} < slide level {slide_level}); "
                        "it may only carry one subtitle paragraph", extra.line,
                        hints=[f"put this content under a {'#' * slide_level} slide heading"])
            subtitle = next((b.text for b in body if b.kind == "paragraph"), None)
            items.append(m.Divider(title=title, depth=h.level - top, subtitle=subtitle,
                                   background=_background(a, ctx, h.line), notes=notes,
                                   line=h.line, trail=[t for _, t in trail], number=number))
            trail.append((h.level, title))
        else:
            a = _check_attrs(ctx, h.attrs, "slide heading", h.line)
            if "layout" not in a:
                ctx.err("missing-layout", f"slide '{title}' does not declare a layout", h.line,
                        len(h.text) + h.level + 2,
                        hints=[f"write: {'#' * h.level} {h.text} {{layout=bullets}}",
                               "layouts are listed in docs/VOCABULARY.md"])
            elements = [e for b in body if b.kind != "notes" for e in [_element(ctx, b)] if e]
            end = body[-1].end_line if body else h.line
            items.append(m.Slide(title=title, layout=a.get("layout", ""), elements=elements,
                                 background=_background(a, ctx, h.line), notes=notes,
                                 line=h.line, end_line=end, trail=[t for _, t in trail],
                                 number=number, anim=a.get("anim")))

    deck = m.Deck(path=parsed.path, meta=meta, slide_level=slide_level, items=items)
    return deck, ctx.diags


def load(path: Path, text: str | None = None) -> tuple[m.Deck | None, Diagnostics, ParsedDeck]:
    """Parse + structure a deck file (``text`` overrides the file content, for the LSP)."""
    path = Path(path).resolve()
    if text is None:
        text = path.read_text(encoding="utf-8")
    parsed = parse(text, path)
    deck, diags = build(parsed)
    return deck, diags, parsed
