"""Test helpers: write a deck string to a temporary deck directory and load it."""

from __future__ import annotations

import textwrap
from pathlib import Path

from presentation_vibe.structure import load


def write_deck(tmp_path: Path, text: str, name: str = "deck") -> Path:
    d = tmp_path / name
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name}.md"
    p.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
    return p


def load_text(tmp_path: Path, text: str):
    deck, diags, _ = load(write_deck(tmp_path, text))
    return deck, diags


def codes(diags) -> list[str]:
    return [d.code for d in diags]
