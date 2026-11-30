"""Themes: every colour, font, size and spacing the renderer uses comes from here.

A theme is a self-contained folder ``themes/<name>/``, shared as ``<name>.theme.zip``::

    theme.yml     colours, fonts, sizes, logo, wordmark (required; keys: :class:`Theme`)
    master.py     class Master(SlideMaster): how title slide, dividers, footer are drawn
    logo.svg      the mark, named by the key ``logo``
    fonts/        .ttf / .otf files, registered automatically
    animations/   described animations tagged ``proprietary=true``

Only ``themes/default`` is published. How to make one: docs/THEMES.md.

Components never hard-code colours or sizes: they read ``canvas.theme``.
This module does not import manim (the language server uses it); ``master.py`` is loaded
by :mod:`presentation_vibe.master`.
"""

from __future__ import annotations

import importlib.util
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from .diagnostics import did_you_mean
from .paths import PUBLIC_THEME, THEMES

Color = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]


class Theme(BaseModel):
    """The keys of ``theme.yml``. Unknown keys are errors."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    format: Literal[1] = Field(description="version of the theme format: 1")
    summary: str = Field(description="one line: what the theme looks like")
    # colours
    background: Color = Field(description="slide background")
    text: Color = Field(description="text, formulas, third series in plots")
    muted: Color = Field(description="secondary text: footer, captions")
    accent: Color = Field(description="the one signal colour: focus, first series, slide number")
    accent_alt: Color = Field(description="second series; must be distinguishable from `accent`")
    grid: Color = Field(description="axes, rules, thin structure")
    # fonts: families from fonts/, or installed on the system
    font_title: str = Field(description="font family of titles")
    font_body: str = Field(description="font family of text")
    font_label: str = Field(description="font family of footer, axis names, annotations")
    font_code: str = Field("DejaVu Sans Mono", description="font family of `code`")
    label_letter_spacing: int = Field(1800, description="letter spacing of labels, 1/1024 pt")
    label_uppercase: bool = Field(True, description="labels in capitals")
    # sizes (manim font_size units; the frame is 14.22 x 8 units)
    size_display: float = Field(60, description="title slide, top-level dividers")
    size_title: float = Field(38, description="slide titles")
    size_body: float = Field(28, description="text")
    size_small: float = Field(21, description="captions, small text")
    size_label: float = Field(15, description="labels")
    size_formula: float = Field(44, description="formulas")
    # geometry (manim units)
    margin_x: float = Field(0.9, description="left and right margin")
    margin_top: float = Field(0.6, description="top margin")
    margin_bottom: float = Field(0.55, description="height of the footer line above the bottom edge")
    title_gap: float = Field(0.45, description="space between title and content")
    para_gap: float = Field(0.32, description="space between stacked elements")
    bullet_gap: float = Field(0.2, description="space between bullets")
    stroke_width: float = Field(4, description="line width")
    # timing (seconds)
    t_fast: float = Field(0.5, description="duration of fades")
    t_normal: float = Field(1.0, description="duration of most animations")
    t_slow: float = Field(2.0, description="duration of drawing curves")
    # brand
    logo: str | None = Field(None, description="SVG file in the theme folder: title slide and footer")
    wordmark: str = Field("", description="organisation, bottom left on title and closing slide")

    # set from the folder by get_theme(), not keys of theme.yml
    name: str = Field("", exclude=True)
    directory: Path = Field(Path(), exclude=True)

    @property
    def logo_path(self) -> Path | None:
        return self.directory / self.logo if self.logo else None


FOLDER_KEYS = ("name", "directory")
KEYS = [k for k in Theme.model_fields if k not in FOLDER_KEYS]


def theme_table() -> str:
    """The keys of theme.yml as a Markdown table (docs/THEMES.md)."""
    rows = ["| key | default | meaning |", "|---|---|---|"]
    for key in KEYS:
        f = Theme.model_fields[key]
        default = "required" if f.is_required() else f"`{f.default!r}`"
        rows.append(f"| `{key}` | {default} | {f.description} |")
    return "\n".join(rows) + "\n"


def load_module(path: Path, kind: str):
    """Import a theme's ``master.py`` by path."""
    spec = importlib.util.spec_from_file_location(f"_{kind}_{path.parent.name.replace('-', '_')}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def theme_names() -> list[str]:
    return sorted(p.parent.name for p in THEMES.glob("*/theme.yml"))


@lru_cache(maxsize=None)
def get_theme(name: str = PUBLIC_THEME) -> Theme:
    """The theme ``themes/<name>/``. KeyError: no such folder; ValueError: theme.yml is wrong."""
    path = THEMES / name / "theme.yml"
    if not path.is_file():
        raise KeyError(f"no theme '{name}' in {THEMES}")
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ValueError(f"theme.yml is not valid YAML: {e}") from None
    if not isinstance(data, dict):
        raise ValueError("theme.yml must be a YAML mapping (key: value)")
    if bad := [k for k in data if k not in KEYS]:
        raise ValueError("; ".join(f"unknown key '{k}'{did_you_mean(str(k), KEYS)}" for k in bad))
    try:
        theme = Theme(**data, name=name, directory=path.parent)
    except ValidationError as e:
        raise ValueError("; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}"
                                   for x in e.errors())) from None
    if theme.logo_path and not theme.logo_path.is_file():
        raise ValueError(f"logo '{theme.logo}' does not exist in the theme folder")
    return theme


@lru_cache(maxsize=None)
def register_fonts() -> tuple[str, ...]:
    """Make the fonts of all themes visible to Pango (idempotent). Returns their file names."""
    import manimpango

    files = sorted(p for p in THEMES.glob("*/fonts/*") if p.suffix.lower() in (".ttf", ".otf"))
    for f in files:
        if not manimpango.register_font(str(f)):
            raise RuntimeError(f"could not register font {f}")
    return tuple(f.name for f in files)
