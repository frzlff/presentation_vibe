"""Decks and themes as zip files: what somebody else needs to get the same result.

``<deck>.deck.zip`` holds the folder ``decks/<deck>/``, ``<theme>.theme.zip`` the folder
``themes/<theme>/``. They are unzipped into ``decks/`` and ``themes/``; there is nothing else
to install. Packing refuses a deck that would not build there (docs/DECKS.md).
"""

from __future__ import annotations

import zipfile
from importlib.metadata import version
from pathlib import Path

import yaml

from .paths import DATA, PUBLIC_THEME, REPO_ROOT, TARGET, THEMES
from .theme import get_theme

FORMAT = 1
PACK_FILE = "pack.yml"  # in a deck zip: what it was made with


class PackError(Exception):
    """The deck or theme cannot be shared as it is."""


def _files(folder: Path) -> list[Path]:
    return [p for p in sorted(folder.rglob("*")) if p.is_file()
            and not any(part.startswith(".") or part == "__pycache__"
                        for part in p.relative_to(folder).parts)]


def _write(folder: Path, out: Path, extra: dict[str, str] | None = None) -> Path:
    extra = extra or {}
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in _files(folder):
            rel = p.relative_to(folder).as_posix()
            if rel not in extra:
                z.write(p, f"{folder.name}/{rel}")
        for rel, text in extra.items():
            z.writestr(f"{folder.name}/{rel}", text)
    return out


def pack_theme(name: str, out_dir: Path = TARGET) -> Path:
    """``themes/<name>/`` -> ``<name>.theme.zip``."""
    from .master import master_class

    try:
        theme = get_theme(name)
        master_class(name)
    except Exception as e:  # noqa: BLE001 - theme files are user code
        raise PackError(f"theme '{name}' cannot be loaded: {e}") from e
    return _write(theme.directory, out_dir / f"{name}.theme.zip")


def pack_deck(deck_path: Path, out_dir: Path = TARGET) -> Path:
    """A deck's folder -> ``<name>.deck.zip``."""
    from .builder import referenced_files
    from .validate import check_file

    deck, diags = check_file(deck_path)
    if deck is None or diags.errors:
        raise PackError("the deck has errors, run `presentation_vibe check` first")
    if deck_path.parent.name != deck_path.stem:
        raise PackError(f"the deck must be in a folder of its own name: {deck_path.stem}/{deck_path.name}")
    allowed = [p.resolve() for p in (deck_path.parent, THEMES / deck.meta.theme, THEMES / PUBLIC_THEME)]
    outside = sorted({f for item in deck.items for f in referenced_files(deck, item)
                      if not any(f.resolve().is_relative_to(a) for a in allowed)})
    if outside:
        why = " (data/ is never shared: make a derived file)" if any(
            f.is_relative_to(DATA) for f in outside) else ""
        raise PackError("the deck uses files outside its folder and theme" + why + ": " + ", ".join(
            str(f.relative_to(REPO_ROOT) if f.is_relative_to(REPO_ROOT) else f) for f in outside))
    info = {"format": FORMAT, "deck": deck_path.stem, "theme": deck.meta.theme,
            "presentation_vibe": version("presentation_vibe")}
    return _write(deck_path.parent, out_dir / f"{deck_path.stem}.deck.zip",
                  {PACK_FILE: yaml.safe_dump(info, sort_keys=False)})
