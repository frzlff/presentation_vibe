"""May this commit go to a public repository? (docs/WORKFLOW.md)

Files are *framework* (published) or *private* (everything else): :data:`PUBLIC` is the whole
list, so a new kind of file is private until it is added there. A commit is eligible if it
touches only framework files and neither its added lines, its file names nor its message match
a term in ``forbidden_terms.txt``.

The same checks run as git hooks (``presentation_vibe hooks`` installs them):

* pre-commit: no commit mixes framework and private files; private files only on
  ``deck/...`` and ``theme/...``;
* commit-msg: a framework commit's message names nothing private;
* pre-push:   only eligible commits reach a remote that is not marked private.

Only the standard library is used: hooks must be fast and must not break.
"""

from __future__ import annotations

import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

#: Paths that are published; a trailing slash means the whole folder.
PUBLIC = (
    "README.md", "LICENSE", "CHANGELOG.md", "CLAUDE.md", "environment.yml", "pyproject.toml", "vibe",
    ".gitignore", ".claude/skills/", "docs/", "editors/", "src/", "test/",
    "data/.gitkeep", "target/.gitkeep",
    "decks/README.md", "decks/sample/", "themes/README.md", "themes/default/",
)
DECK_BRANCH = "deck/"
THEME_BRANCH = "theme/"
LOCAL_BRANCHES = (DECK_BRANCH, THEME_BRANCH)  # may hold private files, never go public
SERVER_MAIN = "main-"  # main-<remote>: that private server's main, if it has its own history
TERMS_FILE = "forbidden_terms.txt"
PRIVATE_REMOTE = "presentation-vibe.privateRemote"  # git config key: URL of a private remote
HOOKS = ("pre-commit", "commit-msg", "pre-push")
HOOK_MARK = "presentation_vibe eligibility hook"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"  # known to every git repository
ZERO = re.compile(r"^0+$")


def git(*args: str, cwd: Path | None = None, check: bool = True) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout


def is_public(path: str) -> bool:
    return any(path.startswith(p) if p.endswith("/") else path == p for p in PUBLIC)


def main_checkout(cwd: Path | None = None) -> Path:
    """The first checkout: worktrees share its terms and private themes."""
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=cwd).strip())
    return common.parent


def load_terms(cwd: Path | None = None) -> re.Pattern | None:
    """``forbidden_terms.txt`` of the main checkout: one regular expression per line."""
    p = main_checkout(cwd) / TERMS_FILE
    if not p.is_file():
        return None
    terms = [t for line in p.read_text(encoding="utf-8").splitlines()
             if (t := line.split("#")[0].strip())]
    return re.compile("|".join(f"(?:{t})" for t in terms), re.IGNORECASE) if terms else None


def term_hits(text: str, where: str, terms: re.Pattern | None) -> list[str]:
    if terms is None:
        return []
    return [f"{where}: '{m.group(0)}'" for line in text.splitlines() if (m := terms.search(line))]


def _paths(out: str) -> list[str]:
    return sorted({p for p in out.split("\0") if p})


def _added_hits(diff: str, terms: re.Pattern | None) -> list[str]:
    """Term hits in the added lines of a ``git diff -U0`` (binary files have none)."""
    hits, name = [], ""
    for line in diff.splitlines():
        if line.startswith("+++ "):
            name = line[4:].removeprefix("b/").strip('"')
        elif line.startswith("+"):
            hits += term_hits(line[1:], name, terms)
    return hits


@dataclass
class Verdict:
    sha: str
    subject: str
    kind: str  # framework | private | mixed | empty
    problems: list[str] = field(default_factory=list)

    @property
    def eligible(self) -> bool:
        return self.kind in ("framework", "empty") and not self.problems


def kind_of(paths: list[str]) -> str:
    public = {is_public(p) for p in paths}
    return "empty" if not public else "mixed" if len(public) == 2 else \
        "framework" if True in public else "private"


DIFF = ("-U0", "--no-color", "--no-ext-diff", "--no-renames", "--no-textconv")


def judge(sha: str, terms: re.Pattern | None, cwd: Path | None = None) -> Verdict:
    """One commit: what it touches and what speaks against publishing it."""
    parents = git("rev-list", "--parents", "-n", "1", sha, cwd=cwd).split()[1:]
    paths, hits = set(), []
    for base in parents or [EMPTY_TREE]:
        paths |= set(_paths(git("diff", "--name-only", "-z", "--no-renames", base, sha, cwd=cwd)))
        hits += _added_hits(git("diff", *DIFF, base, sha, cwd=cwd), terms)
    message = git("log", "-1", "--format=%B", sha, cwd=cwd)
    kind = kind_of(sorted(paths))
    problems = [f"private file: {p}" for p in sorted(paths) if not is_public(p)]
    problems += [h for p in sorted(paths) if is_public(p) for h in term_hits(p, "file name", terms)]
    problems += hits + term_hits(message, "message", terms)
    return Verdict(sha, message.splitlines()[0] if message.strip() else "", kind,
                   list(dict.fromkeys(problems)))


def current_branch(cwd: Path | None = None) -> str:
    return git("branch", "--show-current", cwd=cwd).strip()


def waiting(base: str, head: str = "HEAD", cwd: Path | None = None) -> list[str]:
    """Commits of ``head`` that ``base`` does not have (also not as a copy), oldest first."""
    commits = git("rev-list", "--reverse", "--no-merges", "--cherry-pick", "--right-only",
                  f"{base}...{head}", cwd=cwd).split()
    # a private server's own older history is not work of this branch; main's commits are, though
    # the server has them too
    server = git("for-each-ref", "--format=%(refname)", f"refs/heads/{SERVER_MAIN}*", cwd=cwd).split()
    if server:
        not_main = ["^main"] if git("branch", "--list", "main", cwd=cwd).strip() else []
        own = set(git("rev-list", *server, *not_main, cwd=cwd).split())
        commits = [c for c in commits if c not in own]
    return commits


def default_base(cwd: Path | None = None) -> str:
    """What a branch is compared with: ``main``; for ``main`` itself, GitHub's."""
    bases = ("github/main", "main") if current_branch(cwd) == "main" else ("main", "github/main")
    for b in bases:
        if git("rev-parse", "--verify", "-q", b, cwd=cwd, check=False).strip():
            return b
    raise RuntimeError("there is no branch main or github/main, use --base")


# ---- hooks ----------------------------------------------------------------------------------

def check_staged(cwd: Path | None = None) -> list[str]:
    """pre-commit: problems of what is staged."""
    paths = _paths(git("diff", "--cached", "--name-only", "-z", "--no-renames", cwd=cwd))
    private = [p for p in paths if not is_public(p)]
    branch = current_branch(cwd)
    if private and len(private) < len(paths):
        return ["this commit mixes framework files and private files; commit them separately.",
                "private: " + ", ".join(private[:5]) + (" ..." if len(private) > 5 else ""),
                "keep only the framework files: git restore --staged " + " ".join(private[:5])]
    if private and not branch.startswith(LOCAL_BRANCHES):
        return [f"private files on branch '{branch or 'detached HEAD'}': " + ", ".join(private[:5]),
                "a deck or theme lives on its own branch: presentation_vibe work <deck>, "
                "presentation_vibe work --theme <theme>"]
    if private:
        return []
    terms = load_terms(cwd)
    hits = _added_hits(git("diff", "--cached", *DIFF, cwd=cwd), terms)
    hits += [h for p in paths for h in term_hits(p, "file name", terms)]
    return ["framework files name something private:", *hits] if hits else []


def check_message(message: str, cwd: Path | None = None) -> list[str]:
    """commit-msg: a framework commit's message is published with it."""
    paths = _paths(git("diff", "--cached", "--name-only", "-z", "--no-renames", cwd=cwd))
    if kind_of(paths) != "framework":
        return []
    if current_branch(cwd).startswith(LOCAL_BRANCHES) and git(
            "rev-parse", "--verify", "-q", "MERGE_HEAD", cwd=cwd, check=False).strip():
        return []  # "Merge branch 'main' into deck/<name>": merges of a deck branch stay there
    text = "\n".join(x for x in message.splitlines() if not x.startswith("#"))
    hits = term_hits(text, "message", load_terms(cwd))
    return ["the message of a framework commit names something private:", *hits] if hits else []


def is_private_remote(url: str, cwd: Path | None = None) -> bool:
    """By URL, not by name: a name can be pointed elsewhere."""
    return url in git("config", "--get-all", PRIVATE_REMOTE, cwd=cwd, check=False).splitlines()


def private_remotes(cwd: Path | None = None) -> list[str]:
    return [r for r in git("remote", cwd=cwd).split()
            if is_private_remote(git("remote", "get-url", "--push", r, cwd=cwd).strip(), cwd)]


def check_push(name: str, url: str, refs: list[str], cwd: Path | None = None) -> list[str]:
    """pre-push: problems of the refs about to be pushed (the lines git gives the hook)."""
    if is_private_remote(url, cwd):
        return []
    terms = load_terms(cwd)
    problems = []
    for line in refs:
        local_ref, sha, remote_ref, remote_sha = line.split()
        if ZERO.match(sha):  # a branch is deleted
            continue
        for ref in (local_ref, remote_ref):
            if ref.removeprefix("refs/heads/").startswith(LOCAL_BRANCHES):
                problems.append(f"{ref}: deck and theme branches are private")
        problems += term_hits(remote_ref, "branch name", terms)
        if git("cat-file", "-t", sha, cwd=cwd).strip() == "tag":
            problems += term_hits(git("cat-file", "tag", sha, cwd=cwd), remote_ref, terms)
        known = not ZERO.match(remote_sha) and subprocess.run(
            ["git", "cat-file", "-e", f"{remote_sha}^{{commit}}"], cwd=cwd, capture_output=True
        ).returncode == 0
        for c in git("rev-list", sha, *([f"^{remote_sha}"] if known else []), cwd=cwd).split():
            v = judge(c, terms, cwd)
            if not v.eligible:
                more = f" (+{len(v.problems) - 3} more)" if len(v.problems) > 3 else ""
                problems.append(f"{c[:8]} {v.subject}: " + "; ".join(v.problems[:3]) + more)
    problems = list(dict.fromkeys(problems))
    if problems:
        head = [f"not eligible for '{name}' (treated as public):", *problems[:20]]
        if len(problems) > 20:
            head.append(f"... and {len(problems) - 20} more")
        return head + ["if this remote is private: "
                       f"git config --add {PRIVATE_REMOTE} {url}"]
    if terms is None:
        print(f"note: no {TERMS_FILE}, only paths were checked", file=sys.stderr)
    return []


def install_hooks(cwd: Path | None = None) -> list[Path]:
    """Write the hooks into .git/hooks, which all branches and worktrees share."""
    folder = Path(git("rev-parse", "--path-format=absolute", "--git-path", "hooks", cwd=cwd).strip())
    folder.mkdir(parents=True, exist_ok=True)
    src = Path(__file__).resolve().parents[1]
    done = []
    for hook in HOOKS:
        p = folder / hook
        if p.exists() and HOOK_MARK not in p.read_text(encoding="utf-8", errors="replace"):
            raise FileExistsError(f"{p} exists and is not ours; add the call to it by hand:\n"
                                  f"  python -m presentation_vibe.eligibility {hook} \"$@\"")
        p.write_text(f"#!/bin/sh\n# {HOOK_MARK}\n"
                     f'PYTHONPATH="{src}" exec "{sys.executable}" -m presentation_vibe.eligibility '
                     f'{hook} "$@"\n', encoding="utf-8")
        p.chmod(0o755)
        done.append(p)
    return done


def main(argv: list[str]) -> int:
    hook, args = argv[0], argv[1:]
    if hook == "pre-commit":
        problems = check_staged()
    elif hook == "commit-msg":
        problems = check_message(Path(args[0]).read_text(encoding="utf-8", errors="replace"))
    elif hook == "pre-push":
        problems = check_push(args[0], args[1], [x for x in sys.stdin.read().splitlines() if x])
    else:
        problems = [f"unknown hook {hook}"]
    if problems:
        print(f"presentation_vibe {hook}: " + "\n  ".join(problems), file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
