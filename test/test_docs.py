"""Generated docs must match the code (run `presentation_vibe docs` after changes)."""

from presentation_vibe.docs import write_all


def test_docs_are_up_to_date():
    changed = write_all(check_only=True)
    assert not changed, f"outdated: {[str(p) for p in changed]} - run `presentation_vibe docs`"
