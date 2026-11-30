"""Diagnostics: every problem the tool reports points at a file, a line and (if known) a slide.

All checks *collect* diagnostics instead of raising, so one run reports every problem.
Every diagnostic has a ``code`` from :data:`CODES`; ``docs/ERRORS.md`` is generated from it.
"""

from __future__ import annotations

import difflib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Literal

Severity = Literal["error", "warning", "info"]

#: code -> explanation. Adding a code here documents it (docs/ERRORS.md is generated).
CODES: dict[str, str] = {
    # structure
    "no-slides": "The deck has no headings, so there is nothing to show.",
    "content-before-heading": "Only front matter may come before the first heading.",
    "skipped-level": "A heading is more than one level deeper than the heading before it "
    "(e.g. `#` followed by `###`). Every level in between must exist.",
    "stray-deep-heading": "The deepest heading level is the slide level. A few headings at a "
    "deeper level than the rest turn every other heading into a divider; the error names them.",
    "content-under-divider": "A divider heading (shallower than the slide level) may only carry "
    "one paragraph (its subtitle) and speaker notes.",
    "horizontal-rule": "`---` is not a slide separator here: headings define slides.",
    "unsupported-block": "A Markdown construct that the deck language does not support (yet).",
    "unclosed-block": "A fenced block or `$$` formula is opened but never closed.",
    # front matter
    "front-matter": "The YAML front matter is malformed or has unknown / missing keys.",
    # attributes and vocabulary
    "bad-attributes": "An `{...}` attribute block cannot be parsed.",
    "unknown-attribute": "An attribute that is not allowed at this place.",
    "bad-attribute-value": "An attribute value has the wrong type or range.",
    "missing-layout": "Every content slide must declare `{layout=...}` on its heading.",
    "unknown-layout": "The layout name is not in the vocabulary.",
    "layout-rule": "The slide's content does not match what its layout expects.",
    "unknown-animation": "The `anim=` name is not in the vocabulary.",
    "unknown-block": "A fenced block's name is neither `math`, `animate` nor a widget.",
    "widget-params": "The YAML parameters of a widget are malformed or invalid.",
    # assets
    "missing-image": "A referenced picture (or background) does not exist.",
    "missing-audio": "A referenced audio file does not exist.",
    "missing-file": "A file referenced by a widget parameter does not exist.",
    "missing-derived": "An asset under `derived/` is missing; it is produced from `data/` by a "
    "recipe (`presentation_vibe derive`).",
    "missing-data": "The `data/` input of a recipe is not present on this machine.",
    "stale-derived": "The `data/` input changed since the derived asset was produced.",
    "unknown-recipe": "The manifest names a recipe that does not exist.",
    # described animations
    "animate-id": "An `animate` block needs a unique `{id=...}`; it is the key of its cache.",
    "animate-missing": "A described animation has no implementation yet (run `/animate`).",
    "animate-stale": "A described animation changed since its code was generated (run `/animate`).",
    "proprietary-reference": "An animation uses a file of a private theme but is not tagged "
    "`proprietary=true`, so its code would be shared with the deck.",
    "proprietary-theme": "An animation is tagged `proprietary=true`, but the deck uses the public "
    "theme, where its code would be published.",
    "animate-broken": "The generated `scene.py` of a described animation cannot be loaded.",
    # rendering-related checks
    "latex": "A formula does not compile with LaTeX.",
    "latex-missing": "LaTeX, dvisvgm or a LaTeX package is not installed on the system.",
    "overflow": "Content does not fit into its layout region.",
    "render": "manim failed while rendering a slide.",
}


@dataclass(frozen=True)
class SlideRef:
    """Which slide a diagnostic belongs to (number is 1-based, in presentation order)."""

    number: int
    title: str
    trail: tuple[str, ...] = ()

    def __str__(self) -> str:
        s = f'slide {self.number} "{self.title}"'
        if self.trail:
            s += "  (" + " › ".join(self.trail) + ")"
        return s


@dataclass
class Diagnostic:
    code: str
    message: str
    file: Path
    line: int  # 1-based
    col: int = 1  # 1-based
    end_line: int | None = None
    end_col: int | None = None
    severity: Severity = "error"
    slide: SlideRef | None = None
    hints: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.code not in CODES:
            raise ValueError(f"undocumented diagnostic code {self.code!r}; add it to CODES")

    def format(self, root: Path | None = None) -> str:
        path = self.file
        if root is not None:
            try:
                path = self.file.relative_to(root)
            except ValueError:
                pass
        head = f"{path}:{self.line}"
        if self.slide:
            head += f"  {self.slide}"
        lines = [head, f"  {self.severity}[{self.code}]: {self.message}"]
        lines += [f"         {h}" for h in self.hints]
        return "\n".join(lines)


class Diagnostics(list[Diagnostic]):
    """A list of diagnostics with helpers."""

    @property
    def errors(self) -> list[Diagnostic]:
        return [d for d in self if d.severity == "error"]

    @property
    def warnings(self) -> list[Diagnostic]:
        return [d for d in self if d.severity == "warning"]

    def sorted(self) -> "Diagnostics":
        return Diagnostics(sorted(self, key=lambda d: (str(d.file), d.line, d.col)))

    def format(self, root: Path | None = None) -> str:
        return "\n".join(d.format(root) for d in self.sorted())


class DeckError(Exception):
    """Raised when a deck cannot be built; carries all diagnostics."""

    def __init__(self, diagnostics: Iterable[Diagnostic]):
        self.diagnostics = Diagnostics(diagnostics)
        super().__init__(self.diagnostics.format())


def did_you_mean(name: str, options: Iterable[str]) -> str:
    """'— did you mean 'x'?' suffix, or '' if nothing is close."""
    close = difflib.get_close_matches(name, list(options), n=1, cutoff=0.6)
    return f" — did you mean '{close[0]}'?" if close else ""
