"""Nothing private in the files git would publish.

``forbidden_terms.txt`` (gitignored, optional) has one case-insensitive regular expression per
line; ``#`` starts a comment. Pixels, sound and the git history are not searched.
"""

import re
import subprocess

import pytest

from presentation_vibe.paths import DECKS, PUBLIC_DECK, PUBLIC_THEME, REPO_ROOT
from presentation_vibe.structure import load


def publishable() -> list[str]:
    try:
        out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                             cwd=REPO_ROOT, check=True, capture_output=True, text=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip("not a git checkout")
    return [f for f in out.split("\0") if f and (REPO_ROOT / f).is_file()]


def test_only_the_sample_deck_and_the_default_theme_are_published():
    allowed = {"decks/README.md", "themes/README.md"}
    stray = [f for f in publishable() if f.startswith(("decks/", "themes/")) and f not in allowed
             and not f.startswith((f"decks/{PUBLIC_DECK}/", f"themes/{PUBLIC_THEME}/"))]
    assert not stray


def test_the_sample_deck_uses_the_default_theme():
    deck, _, _ = load(DECKS / PUBLIC_DECK / f"{PUBLIC_DECK}.md")
    assert deck.meta.theme == PUBLIC_THEME


def test_no_forbidden_terms():
    terms_file = REPO_ROOT / "forbidden_terms.txt"
    if not terms_file.exists():
        pytest.skip("no forbidden_terms.txt on this machine")
    terms = [t for line in terms_file.read_text(encoding="utf-8").splitlines()
             if (t := line.split("#")[0].strip())]
    rx = re.compile("|".join(f"(?:{t})" for t in terms), re.IGNORECASE)
    hits = []
    for f in publishable():
        if rx.search(f):
            hits.append(f"{f}: file name")
        data = (REPO_ROOT / f).read_bytes()
        if b"\0" in data:
            data = b""  # binary (fonts, arrays, sound): not text
        for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
            if m := rx.search(line):
                hits.append(f"{f}:{n}: {m.group(0)}")
    assert not hits, "\n".join(hits)
