"""Which talks are there, and in what state (``presentation_vibe talks``, used by /talks)."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path

import yaml

from .eligibility import DECK_BRANCH, git, private_remotes
from .paths import PUBLIC_DECK, REPO_ROOT


@dataclass
class Talk:
    name: str
    title: str
    kind: str  # branch | folder (not versioned) | server (only on the private server)
    branch: str | None = None
    checkout: str | None = None  # folder it is open in, None = put away
    here: bool = False  # open in this checkout
    unsaved: int = 0  # files with uncommitted changes in that checkout
    building: list[str] | None = None  # decks being built in that checkout
    last_commit: str | None = None  # YYYY-MM-DD
    not_backed_up: int | None = None  # commits the private server lacks; None = no server

    def as_dict(self) -> dict:
        return asdict(self)


def building(checkout: Path) -> list[str]:
    """Decks with a running build in ``checkout`` (their build lock is held)."""
    try:
        import fcntl
    except ImportError:  # Windows: builds take no lock
        return []
    busy = []
    for lock in sorted((checkout / "target").glob("*/.build.lock")):
        with open(lock, "rb") as f:
            try:
                fcntl.flock(f, fcntl.LOCK_SH | fcntl.LOCK_NB)
                fcntl.flock(f, fcntl.LOCK_UN)
            except BlockingIOError:
                busy.append(lock.parent.name)
    return busy


def unsaved(checkout: Path, *paths: str) -> list[str]:
    out = git("status", "--porcelain", "-z", "--no-renames", "--", *paths, cwd=checkout)
    return [x[3:] for x in out.split("\0") if x]


def checkouts(cwd: Path) -> dict[Path, str]:
    """Folder -> branch ('' if detached) of the main checkout and all worktrees."""
    found: dict[Path, str] = {}
    for block in git("worktree", "list", "--porcelain", cwd=cwd).split("\n\n"):
        lines = dict(x.partition(" ")[::2] for x in block.splitlines())
        if "worktree" in lines and "prunable" not in lines and Path(lines["worktree"]).is_dir():
            found[Path(lines["worktree"])] = lines.get("branch", "").removeprefix("refs/heads/")
    return found


def _title(text: str, name: str) -> str:
    parts = text.split("---\n", 2)
    try:
        return str(yaml.safe_load(parts[1])["title"]) if len(parts) == 3 else name
    except (yaml.YAMLError, KeyError, TypeError):
        return name


def talks(cwd: Path = REPO_ROOT) -> list[Talk]:
    """All talks: on deck branches, as plain folders, or only on the private server."""
    here = Path(git("rev-parse", "--show-toplevel", cwd=cwd).strip())
    open_in = checkouts(cwd)
    remote = next(iter(private_remotes(cwd)), None)
    out: list[Talk] = []

    def refs(prefix: str) -> list[str]:
        return git("for-each-ref", "--format=%(refname)", prefix, cwd=cwd).split()

    for ref in refs(f"refs/heads/{DECK_BRANCH}"):
        branch = ref.removeprefix("refs/heads/")
        name = branch.removeprefix(DECK_BRANCH)
        t = Talk(name, _title(git("show", f"{ref}:decks/{name}/{name}.md", cwd=cwd, check=False), name),
                 "branch", branch)
        t.last_commit = git("log", "-1", "--format=%cs", ref, cwd=cwd).strip()
        if remote:
            there = f"refs/remotes/{remote}/{branch}"
            known = git("rev-parse", "--verify", "-q", there, cwd=cwd, check=False).strip()
            t.not_backed_up = int(git("rev-list", "--count", ref, *([f"^{there}"] if known else
                                                                   ["--not", "--remotes"]), cwd=cwd))
        for folder, b in open_in.items():
            if b == branch:
                t.checkout, t.here = str(folder), folder == here
                t.unsaved, t.building = len(unsaved(folder)), building(folder)
        out.append(t)
    for folder in open_in:
        tracked = {p.split("/")[1] for p in git("ls-files", "--", "decks", cwd=folder).split("\n") if p}
        for md in sorted((folder / "decks").glob("*/*.md")):
            name = md.parent.name
            if md.stem == name and name != PUBLIC_DECK and name not in tracked:
                out.append(Talk(name, _title(md.read_text(encoding="utf-8"), name), "folder",
                                checkout=str(folder), here=folder == here, building=building(folder)))
    if remote:
        local = {t.name for t in out if t.kind == "branch"}
        for ref in refs(f"refs/remotes/{remote}/{DECK_BRANCH}"):
            name = ref.removeprefix(f"refs/remotes/{remote}/{DECK_BRANCH}")
            if name not in local:
                out.append(Talk(name, _title(git("show", f"{ref}:decks/{name}/{name}.md", cwd=cwd,
                                                 check=False), name), "server",
                                f"{remote}/{DECK_BRANCH}{name}"))
    return out
