"""Nothing private in the files that are published (the rules: docs/WORKFLOW.md).

``forbidden_terms.txt`` (gitignored, optional) has one case-insensitive regular expression per
line; ``#`` starts a comment. Pixels, sound and the git history are not searched here.
"""

import pytest

from presentation_vibe import eligibility as el
from presentation_vibe.paths import DECKS, PUBLIC_DECK, PUBLIC_THEME, REPO_ROOT
from presentation_vibe.structure import load


def visible() -> list[str]:
    """Files git tracks or would add."""
    try:
        out = el.git("ls-files", "-z", "--cached", "--others", "--exclude-standard", cwd=REPO_ROOT)
    except (OSError, RuntimeError):
        pytest.skip("not a git checkout")
    return sorted(f for f in out.split("\0") if f and (REPO_ROOT / f).is_file())


def test_private_files_are_invisible_to_git_except_on_their_branches():
    files = visible()
    if el.current_branch(REPO_ROOT).startswith(el.LOCAL_BRANCHES):
        pytest.skip("deck and theme branches version private files")
    assert [f for f in files if not el.is_public(f)] == []


def test_the_sample_deck_uses_the_default_theme():
    deck, _, _ = load(DECKS / PUBLIC_DECK / f"{PUBLIC_DECK}.md")
    assert deck.meta.theme == PUBLIC_THEME


def test_no_forbidden_terms():
    files = [f for f in visible() if el.is_public(f)]
    terms = el.load_terms(REPO_ROOT)
    if terms is None:
        pytest.skip(f"no {el.TERMS_FILE} on this machine")
    hits = []
    for f in files:
        hits += el.term_hits(f, "file name", terms)
        data = (REPO_ROOT / f).read_bytes()
        if b"\0" not in data:  # binary (fonts, arrays, sound): not text
            hits += el.term_hits(data.decode("utf-8", "replace"), f, terms)
    assert not hits, "\n".join(hits)
