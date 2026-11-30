"""Widget interface.

To add a widget, create ``widgets/<name>.py``::

    class Params(WidgetParams):
        signal: AssetPath = Field(description="...")   # paths to assets: use AssetPath
        speed: float = Field(1.0, description="...")

    @WIDGETS.register
    class MyWidget(Widget):
        '''One-line summary.

        Longer description.
        '''
        name = "my-widget"
        Params = Params
        beats = ["what the first beat shows", "what the second click adds", ...]

        def animate(self, canvas):          # canvas: presentation_vibe.canvas.Canvas
            ...                             # build inside canvas.region, canvas.play(...)
            canvas.beat()                   # click: next beat

and a test in ``test/test_widgets.py``. Use ``presentation_vibe.library`` helpers and
``canvas.theme`` for every colour / size; build only inside ``canvas.region``.
"""

from __future__ import annotations

from typing import Annotated, Any, ClassVar, get_args, get_origin

from pydantic import BaseModel, ConfigDict


class _AssetMarker:
    def __repr__(self) -> str:
        return "ASSET"


_ASSET = _AssetMarker()

#: a path to an asset (resolved like image paths: relative to the deck, or themes/... / data/...)
#: Fields typed AssetPath (also Optional / list) are existence-checked by `check`.
AssetPath = Annotated[str, _ASSET]


def _has_asset_marker(tp: Any) -> bool:
    if get_origin(tp) is Annotated:
        args = get_args(tp)
        return _ASSET in args[1:] or _has_asset_marker(args[0])
    return any(_has_asset_marker(a) for a in get_args(tp))


class WidgetParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


def asset_fields(params: BaseModel) -> list[tuple[str, str]]:
    """(field name, path) of every AssetPath field that is set."""
    out = []
    for name, f in type(params).model_fields.items():
        if _ASSET in f.metadata or _has_asset_marker(f.annotation):
            v = getattr(params, name)
            if isinstance(v, str):
                out.append((name, v))
            elif isinstance(v, list):
                out += [(name, x) for x in v if isinstance(x, str)]
    return out


class Widget:
    name: ClassVar[str]
    Params: ClassVar[type[WidgetParams]]
    #: human description of each beat (documentation; one click per beat after the first)
    beats: ClassVar[list[str]]

    def __init__(self, params: WidgetParams):
        self.params = params

    def extra_checks(self) -> list[tuple[str, str]]:
        """Semantic checks beyond the schema: list of (field, message)."""
        return []

    def animate(self, canvas: Any) -> None:
        raise NotImplementedError
