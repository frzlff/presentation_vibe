"""Repository-relative paths. Every path the tool reads or writes is resolved here.

Rules (see CLAUDE.md):
- ``decks/<name>/`` and ``themes/<name>/`` are self-contained folders, shared as zip files;
  git publishes only ``decks/sample`` and ``themes/default``;
- inputs that must never reach the remote live in ``data/``;
- everything the tool produces goes to ``target/``.
Never use the current working directory to resolve anything.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DECKS = REPO_ROOT / "decks"
THEMES = REPO_ROOT / "themes"
DATA = REPO_ROOT / "data"
TARGET = REPO_ROOT / "target"
PUBLIC_DECK = "sample"
PUBLIC_THEME = "default"
DOCS = REPO_ROOT / "docs"


def resolve_asset(ref: str, deck_dir: Path) -> Path:
    """Resolve a path written in a deck.

    ``themes/...`` and ``data/...`` are relative to the repository root, everything else is
    relative to the directory of the deck file. There is no fallback search: one written
    path means exactly one file.
    """
    if ref.startswith(("themes/", "data/")):
        return REPO_ROOT / ref
    return deck_dir / ref


def deck_target(deck_path: Path) -> Path:
    """Build directory of a deck: ``target/<deck name>/``."""
    return TARGET / deck_path.stem


def find_deck(name_or_path: str) -> Path:
    """Accept ``sample``, ``sample.md``, ``decks/sample/sample.md`` or any path."""
    p = Path(name_or_path)
    candidates = [p, REPO_ROOT / p, DECKS / p / f"{p.name}.md", DECKS / p.stem / f"{p.stem}.md"]
    for c in candidates:
        if c.is_file():
            return c.resolve()
    raise FileNotFoundError(
        f"deck '{name_or_path}' not found; looked at: " + ", ".join(str(c) for c in candidates)
    )
