"""Parser: deck Markdown -> flat list of :class:`Block` with exact source positions.

The deck language is a strict, line-oriented subset of Markdown (see docs/SYNTAX.md).
This module only recognises *blocks*; it knows nothing about slides, layouts or the
vocabulary. :mod:`presentation_vibe.structure` turns blocks into slides.

Positions are 1-based lines and columns. They are kept for every block, every list item,
every attribute block and every fenced-block body line, because both the CLI error
messages and the language server point at them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal

import yaml

from .diagnostics import Diagnostic, Diagnostics

BlockKind = Literal[
    "heading", "paragraph", "image", "list", "fence", "math", "pause", "column_break",
    "quote", "notes", "hr", "table",
]

AUDIO_EXTENSIONS = (".wav", ".mp3", ".ogg", ".flac")

# key=value only (no bare flags), so that LaTeX like \frac{a}{b} is never mistaken for attributes
_ATTR_TOKEN = r'[A-Za-z][\w-]*=(?:"[^"]*"|[^\s"{}]+)'
_TRAILING_ATTRS = re.compile(r"\s*\{(\s*" + _ATTR_TOKEN + r"(?:\s+" + _ATTR_TOKEN + r")*\s*)\}\s*$")
_ATTR_ITEM = re.compile(r'([A-Za-z][\w-]*)=("[^"]*"|[^\s"{}]+)')
_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
_LIST_ITEM = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
_FENCE_OPEN = re.compile(r"^(\s*)(`{3,}|~{3,})\s*([A-Za-z][\w-]*)?\s*(.*)$")
_IMAGE = re.compile(r"^!\[([^\]]*)\]\(([^)\s]+)\)$")
_HR = re.compile(r"^\s*([-*_])(\s*\1){2,}\s*$")
_NOTE_PREFIX = re.compile(r"^(notes?|speaker notes?)\s*:\s*", re.IGNORECASE)


@dataclass
class Attrs:
    """A parsed ``{key=value key2="quoted value"}`` block. Values are strings."""

    values: dict[str, Any] = field(default_factory=dict)
    line: int = 0
    col: int = 0  # column of the opening brace (1-based); 0 = no attribute block
    end_col: int = 0

    def __bool__(self) -> bool:
        return bool(self.values)

    def get(self, key: str, default: Any = None) -> Any:
        return self.values.get(key, default)


@dataclass
class ListItem:
    text: str
    level: int  # 0 = top level
    ordered: bool
    line: int
    col: int  # column where the item text starts
    attrs: Attrs = field(default_factory=Attrs)


@dataclass
class Block:
    kind: BlockKind
    line: int  # first line, 1-based
    end_line: int  # last line, 1-based
    text: str = ""  # heading text, paragraph text, formula TeX, quote/notes text
    level: int = 0  # heading level
    name: str = ""  # fence name
    body: list[str] = field(default_factory=list)  # fence body lines
    body_line: int = 0  # line of the first body line
    items: list[ListItem] = field(default_factory=list)
    attrs: Attrs = field(default_factory=Attrs)
    src: str = ""  # image source
    alt: str = ""  # image alt text


@dataclass
class ParsedDeck:
    path: Path
    meta: dict[str, Any]
    meta_line: int  # line of the opening '---' (0 if none)
    meta_end_line: int
    blocks: list[Block]
    diagnostics: Diagnostics
    lines: list[str]


def split_attrs(text: str, line: int, col_offset: int = 1) -> tuple[str, Attrs]:
    """Split a trailing ``{...}`` attribute block off ``text``.

    ``col_offset`` is the column where ``text`` starts in the source line.
    Text that merely *contains* braces (LaTeX!) is left alone unless the trailing block
    is a valid attribute list.
    """
    m = _TRAILING_ATTRS.search(text)
    if not m:
        return text, Attrs()
    values: dict[str, Any] = {}
    for key, val in _ATTR_ITEM.findall(m.group(1)):
        values[key] = val[1:-1] if val.startswith('"') else val
    brace = text.index("{", m.start())
    attrs = Attrs(values, line, col_offset + brace, col_offset + len(text.rstrip()))
    return text[: m.start()].rstrip(), attrs


def parse_attr_string(s: str, line: int, col: int) -> Attrs:
    """Parse a bare ``{...}`` (fence info strings)."""
    s = s.strip()
    if not s:
        return Attrs()
    _, attrs = split_attrs("x " + s, line, col - 2)
    return attrs


def parse(text: str, path: Path) -> ParsedDeck:
    lines = text.splitlines()
    diags = Diagnostics()
    blocks: list[Block] = []

    def err(code: str, msg: str, line: int, col: int = 1, hints: list[str] | None = None) -> None:
        diags.append(Diagnostic(code, msg, path, line, col, hints=hints or []))

    # ---- front matter -------------------------------------------------------------
    meta: dict[str, Any] = {}
    meta_line = meta_end = 0
    i = 0
    if lines and lines[0].strip() == "---":
        meta_line = 1
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                meta_end = j + 1
                break
        if not meta_end:
            err("unclosed-block", "front matter opened with '---' is never closed", 1)
            meta_end = 1
        else:
            try:
                loaded = yaml.safe_load("\n".join(lines[1 : meta_end - 1])) or {}
                if not isinstance(loaded, dict):
                    err("front-matter", "front matter must be a YAML mapping (key: value)", 2)
                else:
                    meta = loaded
            except yaml.YAMLError as e:
                mark = getattr(e, "problem_mark", None)
                err("front-matter", f"invalid YAML: {getattr(e, 'problem', e)}",
                    2 + (mark.line if mark else 0))
        i = meta_end

    # ---- blocks ----------------------------------------------------------------------
    para: list[tuple[int, str]] = []

    def flush_para() -> None:
        if not para:
            return
        first, last = para[0][0], para[-1][0]
        raw_last = para[-1][1]
        indent = len(raw_last) - len(raw_last.lstrip())
        body, attrs = split_attrs(raw_last.strip(), last, indent + 1)
        joined = " ".join([p[1].strip() for p in para[:-1]] + [body]).strip()
        m = _IMAGE.match(joined)
        if m:
            blocks.append(Block("image", first, last, alt=m.group(1), src=m.group(2), attrs=attrs))
        else:
            blocks.append(Block("paragraph", first, last, text=joined, attrs=attrs))
        para.clear()

    n = len(lines)
    while i < n:
        raw = lines[i]
        ln = i + 1
        s = raw.strip()

        if not s:
            flush_para()
            i += 1
            continue

        # HTML comments are author comments: skipped entirely
        if s.startswith("<!--"):
            flush_para()
            while i < n and "-->" not in lines[i]:
                i += 1
            if i >= n:
                err("unclosed-block", "HTML comment '<!--' is never closed with '-->'", ln)
            i += 1
            continue

        # fenced block
        m = _FENCE_OPEN.match(raw)
        if m:
            flush_para()
            fence, name, rest = m.group(2), m.group(3) or "", m.group(4)
            attrs = parse_attr_string(rest, ln, raw.index(rest) + 1 if rest else 1)
            if rest.strip() and not attrs:
                err("bad-attributes", f"cannot parse '{rest.strip()}' after the block name; "
                    "expected {key=value ...}", ln, raw.index(rest) + 1)
            body: list[str] = []
            j = i + 1
            while j < n and not lines[j].strip().startswith(fence[0] * len(fence)):
                body.append(lines[j])
                j += 1
            if j >= n:
                err("unclosed-block", f"fenced block '{name or fence}' is never closed with {fence}", ln)
            blocks.append(Block("fence", ln, min(j + 1, n), name=name, body=body,
                                body_line=ln + 1, attrs=attrs))
            i = j + 1
            continue

        # display math $$ ... $$ {attrs}
        if s.startswith("$$"):
            flush_para()
            start = ln
            if s.count("$$") >= 2 and len(s) > 2:  # single-line
                inner, _, after = s[2:].partition("$$")
                end = ln
                after_line = raw
            else:
                parts = [s[2:]]
                j = i + 1
                while j < n and "$$" not in lines[j]:
                    parts.append(lines[j])
                    j += 1
                if j >= n:
                    err("unclosed-block", "formula opened with '$$' is never closed", ln)
                    i = n
                    continue
                before, _, after = lines[j].partition("$$")
                parts.append(before)
                inner = "\n".join(parts)
                end = j + 1
                after_line = lines[j]
                i = j
            attrs = Attrs()
            if after.strip():
                _, attrs = split_attrs("x " + after.strip(), end,
                                       after_line.rindex(after.strip()) - 1)
                if not attrs:
                    err("bad-attributes", f"unexpected text after closing '$$': '{after.strip()}'",
                        end)
            blocks.append(Block("math", start, end, text=inner.strip(), attrs=attrs))
            i += 1
            continue

        mh = _HEADING.match(raw)
        if mh:
            flush_para()
            hashes, content = mh.group(1), mh.group(2)
            title, attrs = split_attrs(content, ln, len(hashes) + 2)
            if "{" in title and title.rstrip().endswith("}"):
                err("bad-attributes", "cannot parse the attribute block at the end of this "
                    "heading; expected {key=value ...}", ln, raw.rindex("{") + 1)
            blocks.append(Block("heading", ln, ln, text=title, level=len(hashes), attrs=attrs))
            i += 1
            continue

        if s == ". . .":
            flush_para()
            blocks.append(Block("pause", ln, ln))
            i += 1
            continue

        if s == "|||":
            flush_para()
            blocks.append(Block("column_break", ln, ln))
            i += 1
            continue

        if _HR.match(raw):
            flush_para()
            blocks.append(Block("hr", ln, ln))
            i += 1
            continue

        if s.startswith(">"):
            flush_para()
            start = ln
            parts = []
            while i < n and lines[i].strip().startswith(">"):
                parts.append(lines[i].strip()[1:].strip())
                i += 1
            joined = " ".join(p for p in parts).strip()
            nm = _NOTE_PREFIX.match(joined)
            if nm:
                blocks.append(Block("notes", start, i, text=joined[nm.end():]))
            else:
                blocks.append(Block("quote", start, i, text=joined))
            continue

        if s.startswith("|"):
            flush_para()
            start = ln
            while i < n and lines[i].strip().startswith("|"):
                i += 1
            blocks.append(Block("table", start, i))
            continue

        ml = _LIST_ITEM.match(raw)
        # like CommonMark, a bullet (or a list starting at 1) may interrupt a paragraph
        if ml and (not para or ml.group(2) in "-*+" or ml.group(2)[:-1] == "1"):
            flush_para()
            start = ln
            items: list[ListItem] = []
            indents: list[int] = []
            while i < n:
                ml = _LIST_ITEM.match(lines[i])
                if ml:
                    indent = len(ml.group(1).expandtabs(4))
                    while indents and indent < indents[-1]:
                        indents.pop()
                    if not indents or indent > indents[-1]:
                        indents.append(indent)
                    level = len(indents) - 1
                    text_col = ml.start(3) + 1
                    text, attrs = split_attrs(ml.group(3), i + 1, text_col)
                    items.append(ListItem(text, level, ml.group(2)[0].isdigit(), i + 1,
                                          text_col, attrs))
                    i += 1
                elif lines[i].strip() and lines[i].startswith((" ", "\t")) and items:
                    # lazy continuation of the previous item
                    cont, attrs = split_attrs(lines[i].strip(), i + 1,
                                              len(lines[i]) - len(lines[i].lstrip()) + 1)
                    items[-1].text += " " + cont
                    if attrs:
                        items[-1].attrs = attrs
                    i += 1
                else:
                    break
            blocks.append(Block("list", start, i, items=items))
            continue

        para.append((ln, raw))
        i += 1

    flush_para()
    return ParsedDeck(path, meta, meta_line, meta_end, blocks, diags, lines)
