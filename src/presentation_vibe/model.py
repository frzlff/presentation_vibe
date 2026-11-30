"""The deck model: what a parsed, structured deck *is*. Pure data, no rendering.

    Deck
     ├─ meta: DeckMeta            (front matter)
     └─ items: [Divider | Slide]  (presentation order; the title slide is built from meta)

A :class:`Slide` holds :data:`Element` s in document order. ``Pause`` and ``ColumnBreak``
are elements too, so the builder can walk one list and react to them in place.

Every model keeps ``line`` (1-based) so diagnostics can point back into the Markdown.
The JSON dump of a slide is part of its render-cache key.
"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .inline import Run


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=False)


class DeckMeta(Model):
    """Front matter. Unknown keys are errors."""

    title: str = Field(description="Title shown on the title slide.")
    subtitle: str | None = Field(None, description="Line under the title.")
    author: str | None = Field(None, description="Author line on the title slide.")
    date: str | None = Field(None, description="Date line on the title slide (free text).")
    theme: str = Field("default", description="Theme: a folder in themes/ (see THEMES.md).")
    latex_packages: list[str] = Field(
        default_factory=list,
        description="Extra LaTeX packages for formulas, e.g. [physics, siunitx].",
    )
    title_slide: bool = Field(True, description="Generate a title slide from this front matter.")
    end_slide: bool = Field(True, description="Generate a closing slide after the last slide.")
    end_title: str = Field("Thank you", description="Large line on the closing slide.")
    end_subtitle: str | None = Field(None, description="Line under it, e.g. 'Questions?' "
                                     "(default: the deck title).")
    contact: str | None = Field(None, description="Contact line on the closing slide "
                                "(e-mail, web address).")

    @field_validator("date", mode="before")
    @classmethod
    def _date_to_str(cls, v: Any) -> Any:
        return None if v is None else str(v)


# ---- elements ---------------------------------------------------------------------------


class ElementBase(Model):
    line: int
    end_line: int
    anim: str | None = None  # entrance animation; None = default for the element kind


class Text(ElementBase):
    kind: Literal["text"] = "text"
    runs: list[Run]


class BulletItem(Model):
    runs: list[Run]
    level: int = 0
    ordered: bool = False
    line: int
    anim: str | None = None


class Bullets(ElementBase):
    kind: Literal["bullets"] = "bullets"
    items: list[BulletItem]


class Image(ElementBase):
    kind: Literal["image"] = "image"
    src: str
    alt: str = ""
    width: float | None = None  # fraction of the region width (0..1]
    credit: str | None = None  # owner / licence, shown small and centred under the picture
    vignette: float | None = None  # edge fade width (fraction of the picture size), raster only


class Audio(ElementBase):
    kind: Literal["audio"] = "audio"
    src: str
    label: str = ""


class Formula(ElementBase):
    kind: Literal["formula"] = "formula"
    tex: str


class Derivation(ElementBase):
    """```math block: one formula per line, one click per step."""

    kind: Literal["derivation"] = "derivation"
    steps: list[str]
    step_lines: list[int]
    mode: Literal["transform", "stack"] = "transform"


class Widget(ElementBase):
    """```<widget-name> block with YAML parameters (validated by the widget's schema)."""

    kind: Literal["widget"] = "widget"
    name: str
    params: dict[str, Any] = Field(default_factory=dict)
    body_line: int = 0


class Animate(ElementBase):
    """```animate block: a described animation implemented by generated code."""

    kind: Literal["animate"] = "animate"
    id: str
    description: str
    proprietary: bool = False  # code in the theme, not in the deck
    body_line: int = 0


class Quote(ElementBase):
    kind: Literal["quote"] = "quote"
    runs: list[Run]


class Pause(ElementBase):
    kind: Literal["pause"] = "pause"


class ColumnBreak(ElementBase):
    kind: Literal["column_break"] = "column_break"


Element = Annotated[
    Union[Text, Bullets, Image, Audio, Formula, Derivation, Widget, Animate, Quote, Pause,
          ColumnBreak],
    Field(discriminator="kind"),
]

#: Elements that occupy space on the slide (everything except pauses / column breaks / audio).
VISUAL_KINDS = {"text", "bullets", "image", "formula", "derivation", "widget", "animate", "quote"}
#: Elements that count as "the figure" for figure-centred layouts.
FIGURE_KINDS = {"image", "widget", "animate"}


# ---- slides ----------------------------------------------------------------------------


class Background(Model):
    src: str
    opacity: float = Field(1.0, ge=0.0, le=1.0)


class Divider(Model):
    """A heading shallower than the slide level: announces the next part of the talk."""

    kind: Literal["divider"] = "divider"
    title: str
    depth: int  # 0 = top-most divider level
    subtitle: str | None = None
    background: Background | None = None
    notes: str = ""
    line: int
    trail: list[str] = Field(default_factory=list)  # titles of enclosing dividers
    number: int = 0  # 1-based position in the presentation


class Slide(Model):
    kind: Literal["slide"] = "slide"
    title: str
    layout: str
    elements: list[Element] = Field(default_factory=list)
    background: Background | None = None
    notes: str = ""
    line: int
    end_line: int
    trail: list[str] = Field(default_factory=list)
    number: int = 0
    anim: str | None = None  # default entrance of elements without their own anim=


Item = Annotated[Union[Divider, Slide], Field(discriminator="kind")]


class Deck(Model):
    path: Path
    meta: DeckMeta
    slide_level: int
    items: list[Item]

    @property
    def deck_dir(self) -> Path:
        return self.path.parent

    @property
    def total(self) -> int:
        """Number of presentation slides: title and end slide (if any) plus every item."""
        return len(self.items) + bool(self.meta.title_slide) + bool(self.meta.end_slide)

    def slides(self) -> list[Slide]:
        return [i for i in self.items if isinstance(i, Slide)]
