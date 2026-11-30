"""Inline Markdown -> styled runs (bold / italic / code / inline math ``$...$``).

The text renderer flows runs into lines; math runs become LaTeX, the rest Pango markup.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from markdown_it import MarkdownIt
from mdit_py_plugins.dollarmath import dollarmath_plugin


@dataclass(frozen=True)
class Run:
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    math: bool = False


@lru_cache(maxsize=1)
def _md() -> MarkdownIt:
    return MarkdownIt("commonmark").use(dollarmath_plugin, allow_space=True, double_inline=False)


def parse_inline(text: str) -> list[Run]:
    tokens = _md().parseInline(text)
    runs: list[Run] = []
    bold = italic = False
    for tok in tokens:
        for child in tok.children or []:
            t = child.type
            if t == "strong_open":
                bold = True
            elif t == "strong_close":
                bold = False
            elif t == "em_open":
                italic = True
            elif t == "em_close":
                italic = False
            elif t == "code_inline":
                runs.append(Run(child.content, bold, italic, code=True))
            elif t == "math_inline":
                runs.append(Run(child.content, math=True))
            elif t in ("text", "html_inline"):
                runs.append(Run(child.content, bold, italic))
            elif t in ("softbreak", "hardbreak"):
                runs.append(Run(" ", bold, italic))
            elif t == "image":
                runs.append(Run(child.content or "", bold, italic))
            # link_open / link_close: keep the link text only
    return _merge(runs)


def _merge(runs: list[Run]) -> list[Run]:
    out: list[Run] = []
    for r in runs:
        if not r.text:
            continue
        if out and not r.math and not out[-1].math and (out[-1].bold, out[-1].italic, out[-1].code) == (
            r.bold, r.italic, r.code
        ):
            out[-1] = Run(out[-1].text + r.text, r.bold, r.italic, r.code)
        else:
            out.append(r)
    return out


def plain(text: str) -> str:
    """Text without markup (for titles in error messages, breadcrumbs, hashes)."""
    return "".join(r.text if not r.math else f"${r.text}$" for r in parse_inline(text))
