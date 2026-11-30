"""Registries: the closed vocabulary of the deck language.

The registries - :data:`LAYOUTS`, :data:`ANIMATIONS`, :data:`WIDGETS` (deck vocabulary) and
:data:`RECIPES` (how derived assets are made from ``data/``) - are filled by decorators in
the component packages (``layouts/``, ``animations/``, ``widgets/``, ``recipes/``).
Every component is a class whose docstring is its documentation; ``docs/VOCABULARY.md``,
the CLI error hints and the language server's completion/hover all read from here.

Adding a component = adding one file with one decorated class (and a test). Nothing else
needs to be edited: the packages are discovered automatically.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import Generic, Iterator, TypeVar

T = TypeVar("T")


class Registry(Generic[T]):
    def __init__(self, kind: str, package: str):
        self.kind = kind
        self.package = package
        self._items: dict[str, type[T]] = {}
        self._loaded = False

    def register(self, cls: type[T]) -> type[T]:
        name = getattr(cls, "name", None)
        if not name:
            raise TypeError(f"{cls.__qualname__} needs a class attribute 'name'")
        if name in self._items and self._items[name] is not cls:
            raise ValueError(f"{self.kind} '{name}' registered twice")
        if not inspect.getdoc(cls):
            raise TypeError(f"{self.kind} '{name}' needs a docstring (it is its documentation)")
        self._items[name] = cls
        return cls

    def _load(self) -> None:
        if self._loaded:
            return
        self._loaded = True
        pkg = importlib.import_module(self.package)
        for mod in pkgutil.iter_modules(pkg.__path__):
            if not mod.name.startswith("_"):
                importlib.import_module(f"{self.package}.{mod.name}")

    def get(self, name: str) -> type[T] | None:
        self._load()
        return self._items.get(name)

    def __getitem__(self, name: str) -> type[T]:
        item = self.get(name)
        if item is None:
            raise KeyError(f"unknown {self.kind} '{name}'")
        return item

    def __contains__(self, name: object) -> bool:
        self._load()
        return name in self._items

    def names(self) -> list[str]:
        self._load()
        return sorted(self._items)

    def items(self) -> Iterator[tuple[str, type[T]]]:
        self._load()
        return iter(sorted(self._items.items()))


def summary(cls: type) -> str:
    """First line of a component's docstring."""
    return (inspect.getdoc(cls) or "").strip().splitlines()[0]


def doc(cls: type) -> str:
    return inspect.getdoc(cls) or ""


LAYOUTS: Registry = Registry("layout", "presentation_vibe.layouts")
ANIMATIONS: Registry = Registry("animation", "presentation_vibe.animations")
WIDGETS: Registry = Registry("widget", "presentation_vibe.widgets")
RECIPES: Registry = Registry("recipe", "presentation_vibe.recipes")
