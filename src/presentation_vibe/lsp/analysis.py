"""Editor intelligence as pure functions (no protocol): diagnostics, completion, hover,
semantic tokens. :mod:`presentation_vibe.lsp.server` wires them into the LSP.

Positions here are 0-based (LSP convention); the deck parser is 1-based.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..diagnostics import Diagnostic
from ..registry import ANIMATIONS, LAYOUTS, WIDGETS, doc, summary
from ..structure import ALLOWED_ATTRS, MODES
from ..validate import check_file

FENCE_NAMES = {"math": "A derivation: one formula per line, one click per step.",
               "animate": "A described animation: prose implemented by generated code "
                          "(needs {id=...}; run /animate)."}

_HEADING = re.compile(r"^(#{1,6})\s")
_FENCE = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([A-Za-z][\w-]*)?")
_ATTR_BLOCK = re.compile(r"\{([^{}]*)\}\s*$")
_KEYVAL = re.compile(r'([A-Za-z][\w-]*)=("[^"]*"|[^\s"{}]*)')


# ---- diagnostics ------------------------------------------------------------------------

def diagnostics(path: Path, text: str, full: bool = False) -> list[Diagnostic]:
    _, diags = check_file(path, text=text, full=full, draft=True)
    return [d for d in diags if d.file == path.resolve()]


# ---- context ------------------------------------------------------------------------------

@dataclass
class Context:
    kind: str  # "attr-key" | "attr-value" | "fence-name" | "widget-param" | "path" | "none"
    key: str = ""  # attribute key (for attr-value)
    widget: str = ""  # widget name (for widget-param)
    prefix: str = ""  # what has been typed of the current word
    heading: bool = False  # the attribute block is on a heading


def _open_fence(lines: list[str], line: int) -> tuple[str, int] | None:
    """(fence name, fence line) if ``line`` is inside a fenced block."""
    name, start, opener = None, -1, ""
    for i in range(line):
        m = _FENCE.match(lines[i])
        if m:
            if name is None:
                name, start, opener = m.group(3) or "", i, m.group(2)
            elif lines[i].strip().startswith(opener):
                name, start = None, -1
    return (name, start) if name is not None else None


def context_at(text: str, line: int, col: int) -> Context:
    lines = text.splitlines() or [""]
    if line >= len(lines):
        return Context("none")
    cur = lines[line][:col]
    fence = _open_fence(lines, line)
    if fence is not None:
        name, _ = fence
        if name in WIDGETS and ":" not in cur:
            return Context("widget-param", widget=name, prefix=cur.strip())
        return Context("none")
    m = re.match(r"^\s*(`{3,}|~{3,})([A-Za-z-]*)$", cur)
    if m:
        return Context("fence-name", prefix=m.group(2))
    m = re.search(r"\]\(([^)\s]*)$", cur)
    if m:
        return Context("path", prefix=m.group(1))
    brace = cur.rfind("{")
    if brace != -1 and "}" not in cur[brace:]:
        inside = cur[brace + 1:]
        heading = bool(_HEADING.match(lines[line]))
        m = re.search(r'([A-Za-z][\w-]*)=("?[^\s"{}]*)$', inside)
        if m:
            return Context("attr-value", key=m.group(1), prefix=m.group(2).lstrip('"'),
                           heading=heading)
        word = re.search(r"([A-Za-z][\w-]*)?$", inside).group(1) or ""
        return Context("attr-key", prefix=word, heading=heading)
    return Context("none")


# ---- completion ---------------------------------------------------------------------------

@dataclass
class Item:
    label: str
    detail: str
    documentation: str = ""
    insert: str | None = None
    kind: str = "value"  # value | keyword | property | file | snippet


def _keys_for(ctx: Context) -> dict[str, str]:
    if ctx.heading:
        return {**ALLOWED_ATTRS["slide heading"]}
    keys: dict[str, str] = {}
    for place in ("paragraph", "image", "math block", "animate block"):
        keys.update(ALLOWED_ATTRS[place])
    return keys


def completions(text: str, line: int, col: int, deck_dir: Path | None = None) -> list[Item]:
    ctx = context_at(text, line, col)
    items: list[Item] = []
    if ctx.kind == "attr-key":
        for k, d in _keys_for(ctx).items():
            items.append(Item(k, d, insert=f"{k}=", kind="property"))
    elif ctx.kind == "attr-value":
        if ctx.key == "layout":
            items = [Item(n, summary(c), doc(c)) for n, c in LAYOUTS.items()]
        elif ctx.key == "anim":
            items = [Item(n, summary(c), doc(c)) for n, c in ANIMATIONS.items()]
        elif ctx.key == "mode":
            items = [Item(m, "derivation mode") for m in MODES]
        elif ctx.key == "bg" and deck_dir is not None:
            items = _files(deck_dir, ctx.prefix)
    elif ctx.kind == "fence-name":
        items = [Item(n, d, kind="keyword") for n, d in FENCE_NAMES.items()]
        for n, c in WIDGETS.items():
            required = [k for k, f in c.Params.model_fields.items() if f.is_required()]
            body = "".join(f"\n{k}: " for k in required)
            items.append(Item(n, "widget: " + summary(c), _widget_doc(n, c), insert=n + body,
                              kind="snippet"))
    elif ctx.kind == "widget-param":
        cls = WIDGETS[ctx.widget]
        used = _used_params(text, line)
        for k, f in cls.Params.model_fields.items():
            if k not in used:
                items.append(Item(k, f.description or "", insert=f"{k}: ", kind="property"))
    elif ctx.kind == "path" and deck_dir is not None:
        items = _files(deck_dir, ctx.prefix)
    return [i for i in items if i.label.startswith(ctx.prefix) or ctx.kind == "path"]


def _used_params(text: str, line: int) -> set[str]:
    lines = text.splitlines()
    fence = _open_fence(lines, line)
    if fence is None:
        return set()
    used = set()
    for raw in lines[fence[1] + 1 :]:
        if _FENCE.match(raw):
            break
        m = re.match(r"^\s*([A-Za-z_]\w*)\s*:", raw)
        if m:
            used.add(m.group(1))
    return used


PICTURE_EXT = {".svg", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".wav", ".mp3", ".npy"}


def _files(deck_dir: Path, prefix: str) -> list[Item]:
    out = []
    for p in sorted(deck_dir.rglob("*")):
        if p.is_file() and p.suffix.lower() in PICTURE_EXT and "animations" not in p.parts:
            rel = p.relative_to(deck_dir).as_posix()
            if rel.startswith(prefix):
                out.append(Item(rel, p.suffix[1:], kind="file"))
    return out[:200]


# ---- hover --------------------------------------------------------------------------------

def _widget_doc(name: str, cls) -> str:
    rows = "\n".join(f"| `{k}` | {f.description or ''} |" for k, f in cls.Params.model_fields.items())
    beats = "\n".join(f"{i + 1}. {b}" for i, b in enumerate(cls.beats))
    return f"**```{name}** — {doc(cls)}\n\n| parameter | |\n|---|---|\n{rows}\n\n**Beats**\n{beats}"


def hover(text: str, line: int, col: int) -> str | None:
    lines = text.splitlines()
    if line >= len(lines):
        return None
    raw = lines[line]
    # attribute values
    for m in _KEYVAL.finditer(raw):
        if m.start() <= col <= m.end():
            key, val = m.group(1), m.group(2).strip('"')
            reg = {"layout": LAYOUTS, "anim": ANIMATIONS}.get(key)
            if reg is not None and val in reg:
                return f"**{key}={val}** — {doc(reg[val])}"
            for place, keys in ALLOWED_ATTRS.items():
                if key in keys:
                    return f"**{key}** ({place}): {keys[key]}"
    # fence names
    m = _FENCE.match(raw)
    if m and m.group(3):
        name = m.group(3)
        if name in WIDGETS:
            return _widget_doc(name, WIDGETS[name])
        if name in FENCE_NAMES:
            return f"**```{name}** — {FENCE_NAMES[name]}"
    # widget parameters
    fence = _open_fence(lines, line)
    if fence and fence[0] in WIDGETS:
        pm = re.match(r"^\s*([A-Za-z_]\w*)\s*:", raw)
        if pm:
            f = WIDGETS[fence[0]].Params.model_fields.get(pm.group(1))
            if f is not None:
                return f"**{pm.group(1)}** — {f.description or ''}"
    # headings: explain the heading rule for this file
    hm = _HEADING.match(raw)
    if hm:
        levels = [len(_HEADING.match(x).group(1)) for i, x in enumerate(lines)
                  if _HEADING.match(x) and _open_fence(lines, i) is None]
        deepest = max(levels) if levels else len(hm.group(1))
        level = len(hm.group(1))
        if level == deepest:
            return f"**Slide** (level {level} is the deepest heading level in this file)."
        return (f"**Divider** (level {level}; slides are level {deepest}, the deepest level in "
                "this file). Dividers may carry one subtitle paragraph and `{bg= opacity=}`.")
    return None


# ---- semantic tokens ----------------------------------------------------------------------

TOKEN_TYPES = ["keyword", "property", "enumMember", "string", "comment", "macro"]
_T = {t: i for i, t in enumerate(TOKEN_TYPES)}


def semantic_tokens(text: str) -> list[int]:
    """LSP-encoded tokens: attribute keys/values, fence names, pauses, column breaks, notes."""
    raw_tokens: list[tuple[int, int, int, int]] = []  # line, col, length, type
    lines = text.splitlines()
    in_fence = None
    for i, raw in enumerate(lines):
        fm = _FENCE.match(raw)
        if fm:
            if in_fence is None:
                in_fence = fm.group(2)
                if fm.group(3):
                    raw_tokens.append((i, fm.start(3), len(fm.group(3)), _T["keyword"]))
                _attr_tokens(raw, i, raw_tokens)
            elif raw.strip().startswith(in_fence):
                in_fence = None
            continue
        if in_fence is not None:
            pm = re.match(r"^(\s*)([A-Za-z_]\w*)\s*:", raw)
            if pm:
                raw_tokens.append((i, pm.start(2), len(pm.group(2)), _T["property"]))
            continue
        s = raw.strip()
        if s in (". . .", "|||"):
            raw_tokens.append((i, raw.index(s), len(s), _T["macro"]))
        elif re.match(r"^\s*>\s*(notes?|speaker notes?)\s*:", raw, re.IGNORECASE):
            raw_tokens.append((i, 0, len(raw), _T["comment"]))
        else:
            _attr_tokens(raw, i, raw_tokens)
    out: list[int] = []
    prev_line = prev_col = 0
    for line, col, length, typ in sorted(raw_tokens):
        dl = line - prev_line
        dc = col - prev_col if dl == 0 else col
        out += [dl, dc, length, typ, 0]
        prev_line, prev_col = line, col
    return out


def _attr_tokens(raw: str, i: int, out: list) -> None:
    m = _ATTR_BLOCK.search(raw)
    if not m or "=" not in m.group(1):
        return
    base = m.start(1)
    for kv in _KEYVAL.finditer(m.group(1)):
        out.append((i, base + kv.start(1), len(kv.group(1)), _T["property"]))
        val = kv.group(2)
        if val:
            typ = _T["string"] if kv.group(1) in ("bg", "id") else _T["enumMember"]
            out.append((i, base + kv.start(2), len(val), typ))
