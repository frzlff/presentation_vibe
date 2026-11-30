"""Entrance interface. See animations/entrances.py for the built-in set."""

from __future__ import annotations

from typing import ClassVar

#: all element kinds an entrance can apply to; pictures are split into svg / raster
ALL_KINDS = frozenset({"text", "bullets", "formula", "derivation", "quote", "image:svg",
                       "image:raster"})
#: kinds made of vector strokes (can be written / drawn)
VECTOR_KINDS = ALL_KINDS - {"image:raster"}


class Entrance:
    name: ClassVar[str]
    #: element kinds this entrance works for
    applies_to: ClassVar[frozenset[str]] = ALL_KINDS

    def make(self, mob, theme):  # -> manim.Animation | None (None = just add it)
        raise NotImplementedError
