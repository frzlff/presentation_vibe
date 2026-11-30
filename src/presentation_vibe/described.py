"""Described animations: ```animate {id=...} blocks implemented by generated code.

The build never calls an LLM. It renders the code cached next to the deck::

    <deck>/animations/<id>/
        scene.py    def animate(canvas): ...   (written by the /animate skill, or by hand)
        spec.yml    the description it implements + its sha256, the interpretation
                    (one entry per beat), questions & answers, library parts used

A block tagged ``{id=... proprietary=true}`` shows something that belongs to the theme's
identity (its logo, ...); its folder is ``themes/<theme>/animations/<id>/``, shared by all
decks in that theme and packed with the theme, not with the deck.

Status of a block (``presentation_vibe status``):

* ``up-to-date`` - spec.yml's hash matches the description in the deck;
* ``stale``      - the description changed since the code was generated;
* ``missing``    - there is no scene.py / spec.yml yet;
* ``broken``     - scene.py cannot be imported or has no ``animate(canvas)``.

``build`` refuses stale / missing / broken animations (``--draft`` renders a placeholder).
After writing scene.py and spec.yml, run ``presentation_vibe stamp <deck> <id>`` to record
the description and its hash.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Literal

import yaml

from .model import Animate, Deck, Slide
from .paths import REPO_ROOT, THEMES, resolve_asset

State = Literal["up-to-date", "stale", "missing", "broken"]
ANIMATIONS_DIR = "animations"


def description_hash(description: str) -> str:
    """Hash of the description with whitespace normalised (re-wrapping is not a change)."""
    norm = re.sub(r"\s+", " ", description).strip()
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


def anim_dir(deck: Deck, anim_id: str, proprietary: bool = False) -> Path:
    home = THEMES / deck.meta.theme if proprietary else deck.deck_dir
    return home / ANIMATIONS_DIR / anim_id


def shown_dir(directory: Path, deck_dir: Path) -> Path:
    """``directory`` as messages name it: relative to the deck or to the repository."""
    for root in (deck_dir, REPO_ROOT):
        if directory.is_relative_to(root):
            return directory.relative_to(root)
    return directory


def scene_assets(deck: Deck, anim_id: str, proprietary: bool = False) -> list[Path]:
    """Files a scene.py names as string literals (``canvas.asset("derived/rir.npy")``, ...).

    They are part of the slide's cache key: re-deriving an asset re-renders the scenes
    that use it. Only literals that resolve to an existing file count.
    """
    scene = anim_dir(deck, anim_id, proprietary) / "scene.py"
    try:
        tree = ast.parse(scene.read_text())
    except (OSError, SyntaxError):  # missing / broken: status reports it
        return []
    refs = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant)
            and isinstance(n.value, str) and "\n" not in n.value and 0 < len(n.value) < 260}
    found = []
    for ref in sorted(refs):
        try:
            path = resolve_asset(ref, deck.deck_dir)
            if path.is_file():
                found.append(path)
        except (OSError, ValueError):
            pass
    return found


def read_spec(directory: Path) -> dict[str, Any] | None:
    p = directory / "spec.yml"
    if not p.exists():
        return None
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


@dataclass
class AnimStatus:
    id: str
    state: State
    slide: Slide
    element: Animate
    directory: Path
    message: str = ""

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "state": self.state, "slide": self.slide.number,
                "slide_title": self.slide.title, "line": self.element.line,
                "proprietary": self.element.proprietary,
                "directory": str(self.directory), "description": self.element.description,
                "description_sha256": description_hash(self.element.description),
                "message": self.message}


def iter_animate(deck: Deck):
    for slide in deck.slides():
        for e in slide.elements:
            if isinstance(e, Animate):
                yield slide, e


def status_of(deck: Deck, slide: Slide, e: Animate) -> AnimStatus:
    d = anim_dir(deck, e.id, e.proprietary)
    try:
        spec = read_spec(d)
    except yaml.YAMLError as err:
        return AnimStatus(e.id, "broken", slide, e, d, f"spec.yml is not valid YAML: {err}")
    if spec is None or not (d / "scene.py").exists():
        other = anim_dir(deck, e.id, not e.proprietary)
        msg = "no generated code yet"
        if (other / "scene.py").exists():  # the tag was added or removed
            msg = (f"its code is in {shown_dir(other, deck.deck_dir)}/, move the folder to "
                   f"{shown_dir(d, deck.deck_dir)}/")
        return AnimStatus(e.id, "missing", slide, e, d, msg)
    if spec.get("description_sha256") != description_hash(e.description):
        return AnimStatus(e.id, "stale", slide, e, d, "the description changed since the code "
                          "was generated")
    try:
        load_scene(d)
    except Exception as err:  # noqa: BLE001 - report anything that breaks the import
        return AnimStatus(e.id, "broken", slide, e, d, f"{type(err).__name__}: {err}")
    return AnimStatus(e.id, "up-to-date", slide, e, d)


def status(deck: Deck) -> list[AnimStatus]:
    return [status_of(deck, s, e) for s, e in iter_animate(deck)]


def load_scene(directory: Path) -> Callable[[Any], None]:
    """Import ``scene.py`` and return its ``animate(canvas)`` function."""
    path = directory / "scene.py"
    spec = importlib.util.spec_from_file_location(f"vibe_anim_{directory.name.replace('-', '_')}", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot import {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fn = getattr(module, "animate", None)
    if not callable(fn):
        raise AttributeError(f"{path} defines no animate(canvas) function")
    return fn


def stamp(deck: Deck, anim_id: str) -> Path:
    """Record the current description and its hash in ``spec.yml`` (keeps all other keys)."""
    for _, e in iter_animate(deck):
        if e.id == anim_id:
            d = anim_dir(deck, anim_id, e.proprietary)
            if not (d / "scene.py").exists():
                raise FileNotFoundError(f"{d / 'scene.py'} does not exist; write it first")
            spec = read_spec(d) or {}
            spec.update({"id": anim_id, "description": e.description,
                         "description_sha256": description_hash(e.description)})
            order = ["id", "description", "description_sha256", "interpretation", "decisions",
                     "library", "notes"]
            ordered = {k: spec[k] for k in order if k in spec}
            ordered.update({k: v for k, v in spec.items() if k not in ordered})
            (d / "spec.yml").write_text(yaml.safe_dump(ordered, sort_keys=False, allow_unicode=True,
                                                       width=100), encoding="utf-8")
            return d / "spec.yml"
    raise KeyError(f"no ```animate block with id '{anim_id}' in {deck.path.name}")
