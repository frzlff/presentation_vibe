"""Derived assets: files under ``<deck>/derived/`` made by recipes, usually from ``data/``.

``<deck>/derived/manifest.yml``::

    singing_dry.wav:            # the file, relative to derived/
      recipe: trim_audio
      inputs: {audio: data/singing.wav}
      params: {start: 1.5, duration: 4}
      input_sha256: {audio: 3f2a...}     # written by `derive`; used to detect stale assets

A deck references ``derived/singing_dry.wav``. If it is missing, ``check`` says which
recipe makes it from which data, and whether that data is present on this machine.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError

from .diagnostics import Diagnostic, Diagnostics, did_you_mean
from .paths import REPO_ROOT, resolve_asset
from .registry import RECIPES

MANIFEST = "manifest.yml"


@dataclass
class Entry:
    file: str  # relative to derived/
    recipe: str
    params: dict[str, Any] = field(default_factory=dict)
    inputs: dict[str, str] = field(default_factory=dict)
    input_sha256: dict[str, str] = field(default_factory=dict)


def derived_dir(deck_dir: Path) -> Path:
    return deck_dir / "derived"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_manifest(deck_dir: Path) -> dict[str, Entry]:
    p = derived_dir(deck_dir) / MANIFEST
    if not p.exists():
        return {}
    raw = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    out = {}
    for name, spec in raw.items():
        spec = spec or {}
        out[name] = Entry(name, spec.get("recipe", ""), spec.get("params") or {},
                          spec.get("inputs") or {}, spec.get("input_sha256") or {})
    return out


def save_manifest(deck_dir: Path, entries: dict[str, Entry]) -> None:
    p = derived_dir(deck_dir) / MANIFEST
    p.parent.mkdir(parents=True, exist_ok=True)
    data = {}
    for name, e in sorted(entries.items()):
        d: dict[str, Any] = {"recipe": e.recipe}
        if e.inputs:
            d["inputs"] = e.inputs
        if e.params:
            d["params"] = e.params
        if e.input_sha256:
            d["input_sha256"] = e.input_sha256
        data[name] = d
    p.write_text("# Derived assets of this deck. Edit recipe/inputs/params; `presentation_vibe "
                 "derive` writes the hashes.\n" + yaml.safe_dump(data, sort_keys=False),
                 encoding="utf-8")


def _display(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(p)


def is_derived(ref: str, deck_dir: Path) -> bool:
    p = resolve_asset(ref, deck_dir).resolve()
    return derived_dir(deck_dir).resolve() in p.parents


def relname(ref: str, deck_dir: Path) -> str:
    return resolve_asset(ref, deck_dir).resolve().relative_to(derived_dir(deck_dir).resolve()).as_posix()


def check_ref(ref: str, deck_dir: Path, file: Path, line: int, deck_name: str,
              manifest: dict[str, Entry] | None = None) -> Diagnostics:
    """Diagnostics for one reference to a derived asset (empty if all is well)."""
    manifest = load_manifest(deck_dir) if manifest is None else manifest
    diags = Diagnostics()
    name = relname(ref, deck_dir)
    path = resolve_asset(ref, deck_dir)
    entry = manifest.get(name)

    def add(code: str, msg: str, hints: list[str], severity: str = "error") -> None:
        diags.append(Diagnostic(code, msg, file, line, hints=hints, severity=severity))  # type: ignore[arg-type]

    if entry is None:
        if not path.exists():
            add("missing-derived", f"asset missing: {ref}, and derived/{MANIFEST} has no entry "
                "for it", [f"add '{name}:' with recipe/inputs/params to "
                           f"{_display(derived_dir(deck_dir) / MANIFEST)}",
                           "recipes: " + ", ".join(RECIPES.names())])
        return diags
    if entry.recipe not in RECIPES:
        add("unknown-recipe", f"derived/{MANIFEST}: '{name}' names unknown recipe "
            f"'{entry.recipe}'" + did_you_mean(entry.recipe, RECIPES.names()),
            ["recipes: " + ", ".join(RECIPES.names())])
        return diags
    missing_inputs = [(k, v) for k, v in entry.inputs.items() if not resolve_asset(v, deck_dir).exists()]
    if not path.exists():
        src = ", ".join(entry.inputs.values()) or "no input data (synthetic)"
        add("missing-derived", f"asset missing: {ref} - it needs to be re-rendered from data",
            [f"made by recipe '{entry.recipe}' from {src}",
             f"→ presentation_vibe derive {deck_name} {name}"])
        for k, v in missing_inputs:
            add("missing-data", f"{v} (input '{k}' of {name}) is not present on this machine",
                ["data/ is never pushed: copy the file into data/ first, then derive"])
        return diags
    for k, v in entry.inputs.items():
        p = resolve_asset(v, deck_dir)
        if p.exists() and entry.input_sha256.get(k) and sha256(p) != entry.input_sha256[k]:
            add("stale-derived", f"{ref} is stale: {v} changed since it was derived",
                [f"→ presentation_vibe derive {deck_name} {name}"], "warning")
    return diags


def dependency_order(deck_dir: Path, manifest: dict[str, Entry], names: list[str]) -> list[str]:
    """``names`` plus the derived files they are made from, inputs first.

    Recipes may read other derived files (e.g. ``wet.npy`` from ``voice.npy``), which must
    be made first. Cycles are reported.
    """
    order: list[str] = []
    visiting: set[str] = set()

    def visit(n: str) -> None:
        if n in order:
            return
        if n in visiting:
            raise ValueError(f"derived/{MANIFEST}: '{n}' depends on itself")
        visiting.add(n)
        for ref in manifest[n].inputs.values():
            if is_derived(ref, deck_dir) and relname(ref, deck_dir) in manifest:
                visit(relname(ref, deck_dir))
        visiting.discard(n)
        order.append(n)

    for n in names:
        visit(n)
    return order


def derive(deck_dir: Path, names: list[str] | None = None) -> list[str]:
    """Run recipes for ``names`` (default: all entries). Returns what was written."""
    manifest = load_manifest(deck_dir)
    for name in names or []:
        if name not in manifest:
            raise KeyError(f"'{name}' is not in derived/{MANIFEST}" + did_you_mean(name, manifest))
    todo = dependency_order(deck_dir, manifest, names or list(manifest))
    done = []
    for name in todo:
        e = manifest[name]
        recipe_cls = RECIPES[e.recipe]
        try:
            params = recipe_cls.Params.model_validate(e.params)
        except ValidationError as err:
            raise ValueError(f"derived/{MANIFEST} '{name}': bad params: {err}") from None
        unknown = set(e.inputs) - set(recipe_cls.inputs)
        missing = set(recipe_cls.inputs) - set(e.inputs)
        if unknown or missing:
            raise ValueError(f"'{name}': recipe '{e.recipe}' takes inputs "
                             f"{sorted(recipe_cls.inputs)}, manifest gives {sorted(e.inputs)}")
        inputs = {k: resolve_asset(v, deck_dir) for k, v in e.inputs.items()}
        for k, p in inputs.items():
            if not p.exists():
                raise FileNotFoundError(f"input '{k}' of {name}: {e.inputs[k]} is not present "
                                        "on this machine (data/ is never pushed)")
        out = derived_dir(deck_dir) / name
        out.parent.mkdir(parents=True, exist_ok=True)
        recipe_cls().run(params, inputs, out)
        e.input_sha256 = {k: sha256(p) for k, p in inputs.items()}
        done.append(name)
    save_manifest(deck_dir, manifest)
    return done
