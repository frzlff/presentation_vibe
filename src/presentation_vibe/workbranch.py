"""Decks and themes on their own local branches: ``presentation_vibe work`` and ``backup``.

A deck lives on ``deck/<name>``, a theme on ``theme/<name>``; a deck branch contains its theme by
merging it (docs/WORKFLOW.md).
"""

from __future__ import annotations

from pathlib import Path

from .eligibility import (
    DECK_BRANCH,
    LOCAL_BRANCHES,
    THEME_BRANCH,
    current_branch,
    git,
    main_checkout,
    private_remotes,
)
from .paths import DECKS, PUBLIC_DECK, PUBLIC_THEME, REPO_ROOT, THEMES

#: decks/* and themes/* are ignored; this file inside a folder lets git see it on its branch
MARKER = "# Versioned on its own local branch (docs/WORKFLOW.md); never on main.\n!*\n__pycache__/\n"
#: push target without a private remote: does not exist, so a plain `git push` fails
NO_REMOTE = "local-only"


class WorkError(Exception):
    """The branch cannot be created or switched to, or there is nowhere to back up to."""


def _has_branch(branch: str) -> bool:
    return bool(git("branch", "--list", branch, cwd=REPO_ROOT).strip())


def _rel(folder: Path) -> str:
    return folder.relative_to(REPO_ROOT).as_posix()


def is_loose(folder: Path) -> bool:
    """The folder has files that are not in git here (git would overwrite them silently)."""
    if folder.is_symlink():
        return True
    files = [p for p in folder.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    return bool(files) and not git("ls-files", "--", _rel(folder), cwd=REPO_ROOT).strip()


def _refuse_loose(folder: Path, branch: str) -> None:
    if is_loose(folder):
        raise WorkError(f"{_rel(folder)} exists here and on branch {branch}; move the folder away "
                        "first (git would overwrite it)")


def _open(folder: Path, branch: str, create) -> list[str]:
    """Switch to ``branch``; the first time, create it from here and commit ``folder`` on it."""
    if _has_branch(branch):
        if current_branch(REPO_ROOT) != branch:
            tracked = git("ls-tree", "-d", "--name-only", branch, "decks/", "themes/", cwd=REPO_ROOT)
            for sub in tracked.split():
                _refuse_loose(REPO_ROOT / sub, branch)
            git("switch", branch, cwd=REPO_ROOT)
        done = [f"on branch {branch}"]
    else:
        if git("diff", "--cached", "--name-only", cwd=REPO_ROOT).strip():
            raise WorkError("there are staged changes; commit or unstage them first")
        here = current_branch(REPO_ROOT)
        if here.startswith(LOCAL_BRANCHES):
            raise WorkError(f"you are on {here}; start from the framework: git switch main")
        git("switch", "--create", branch, cwd=REPO_ROOT)
        done = [f"created branch {branch}"]
        if not is_loose(folder):
            create(folder.name)
            done.append(f"created {_rel(folder)}/")
        (folder / ".gitignore").write_text(MARKER, encoding="utf-8")
        git("add", "--force", f"{_rel(folder)}/.gitignore", cwd=REPO_ROOT)
        git("add", _rel(folder), cwd=REPO_ROOT)
        git("commit", "-m", f"{branch.split('/')[0].capitalize()} {folder.name}", "--", _rel(folder),
            cwd=REPO_ROOT)
        done.append(f"committed {_rel(folder)}/")
    remotes = private_remotes(REPO_ROOT)
    git("config", f"branch.{branch}.pushRemote", remotes[0] if remotes else NO_REMOTE, cwd=REPO_ROOT)
    return done


def work_theme(name: str, create) -> list[str]:
    if name == PUBLIC_THEME:
        raise WorkError(f"'{PUBLIC_THEME}' is the public theme; it belongs to the framework")
    return _open(THEMES / name, THEME_BRANCH + name, create)


def work_deck(name: str, create) -> list[str]:
    if name == PUBLIC_DECK:
        raise WorkError(f"'{PUBLIC_DECK}' is the public sample deck; it belongs to the framework")
    done = _open(DECKS / name, DECK_BRANCH + name, create)
    return done + _bring_theme(DECKS / name / f"{name}.md")


def _bring_theme(deck_path: Path) -> list[str]:
    """Merge the deck's theme branch if its theme is not here; in a worktree link a loose theme."""
    from .structure import load

    deck, _, _ = load(deck_path)
    theme = deck.meta.theme if deck else PUBLIC_THEME
    here, branch = THEMES / theme, THEME_BRANCH + theme
    if theme == PUBLIC_THEME or git("ls-files", "--", _rel(here), cwd=REPO_ROOT).strip():
        return []
    if _has_branch(branch):
        _refuse_loose(here, branch)
        git("merge", "--no-edit", branch, cwd=REPO_ROOT)
        return [f"merged {branch}"]
    loose = main_checkout(REPO_ROOT) / "themes" / theme
    if not here.exists() and (loose / "theme.yml").is_file():
        here.symlink_to(loose, target_is_directory=True)
        return [f"linked theme {theme} (it has no branch)"]
    return []


def backup() -> tuple[str, list[str]]:
    """Push ``main`` and all deck and theme branches to the private remote. Never forces."""
    remotes = private_remotes(REPO_ROOT)
    if not remotes:
        raise WorkError("no private remote: mark one with\n  git config --add "
                        "presentation-vibe.privateRemote <its URL>")
    names = git("for-each-ref", "--format=%(refname:short)", "refs/heads/", cwd=REPO_ROOT).split()
    branches = [b for b in names if b == "main" or b.startswith(LOCAL_BRANCHES)]
    git("push", remotes[0], *branches, cwd=REPO_ROOT)
    return remotes[0], branches
