"""``presentation_vibe work <deck>``: a presentation on its own local branch (docs/WORKFLOW.md)."""

from __future__ import annotations

from pathlib import Path

from .eligibility import DECK_BRANCH, current_branch, git, main_checkout
from .paths import DECKS, PUBLIC_DECK, PUBLIC_THEME, REPO_ROOT, THEMES

#: decks/* is ignored; this file inside a deck folder lets git see the deck on its branch
MARKER = ("# This deck is versioned on its local branch deck/<name>; never on main.\n"
          "!*\n__pycache__/\n")


#: push target of deck branches: no such remote, so a plain `git push` fails even without hooks
NO_REMOTE = "local-only"


class WorkError(Exception):
    """The branch cannot be created or switched to."""


def link_themes(root: Path = REPO_ROOT) -> list[str]:
    """In a worktree: link the main checkout's private themes, which are not in git."""
    main = main_checkout(root)
    if main.resolve() == root.resolve():
        return []
    linked = []
    for d in sorted((main / "themes").glob("*/theme.yml")):
        here = THEMES / d.parent.name
        if d.parent.name != PUBLIC_THEME and not here.exists():
            here.symlink_to(d.parent, target_is_directory=True)
            linked.append(d.parent.name)
    return linked


def work(name: str, create_deck) -> list[str]:
    """Switch to ``deck/<name>``; the first time, create the branch and commit the deck on it.

    ``create_deck(name)`` writes a new deck if there is none. Returns what was done.
    """
    if name == PUBLIC_DECK:
        raise WorkError(f"'{PUBLIC_DECK}' is the public sample deck; it belongs to the framework")
    root, branch, deck = REPO_ROOT, DECK_BRANCH + name, DECKS / name
    done = []
    exists = bool(git("branch", "--list", branch, cwd=root).strip())
    if exists:
        if current_branch(root) != branch:
            if deck.exists():
                raise WorkError(f"{deck.relative_to(root)} exists here and on branch {branch}; move "
                                "the folder away first (git would overwrite it)")
            git("switch", branch, cwd=root)
        done.append(f"on branch {branch}")
    else:
        if git("diff", "--cached", "--name-only", cwd=root).strip():
            raise WorkError("there are staged changes; commit or unstage them first")
        git("switch", "--create", branch, cwd=root)
        done.append(f"created branch {branch}")
        if not deck.exists():
            create_deck(name)
            done.append(f"created {deck.relative_to(root)}/")
        (deck / ".gitignore").write_text(MARKER, encoding="utf-8")
        rel = deck.relative_to(root).as_posix()
        git("add", "--force", f"{rel}/.gitignore", cwd=root)
        git("add", rel, cwd=root)
        git("commit", "-m", f"Deck {name}", "--", rel, cwd=root)
        done.append(f"committed {rel}/ (local only)")
    git("config", f"branch.{branch}.pushRemote", NO_REMOTE, cwd=root)
    if linked := link_themes(root):
        done.append("linked themes: " + ", ".join(linked))
    return done
