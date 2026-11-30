"""What may be published: classification, hooks and deck branches, in throw-away repositories."""

import shutil
import subprocess

import pytest

from presentation_vibe import eligibility as el
from presentation_vibe import talks, workbranch
from presentation_vibe.paths import REPO_ROOT


def sh(cwd, *args, ok=True):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    assert not ok or r.returncode == 0, r.stderr
    return r


@pytest.fixture
def repo(tmp_path):
    """A clone-like repository with hooks, a term list and a public and a private remote."""
    d = tmp_path / "repo"
    (d / "src").mkdir(parents=True)
    (d / "decks").mkdir()
    shutil.copy(REPO_ROOT / ".gitignore", d / ".gitignore")
    (d / "src" / "a.py").write_text("a = 1\n")
    (d / el.TERMS_FILE).write_text("secretlab  # the group\n")
    sh(d, "init", "-q", "-b", "main")
    for k, v in (("user.name", "t"), ("user.email", "t@example.org"), ("commit.gpgsign", "false")):
        sh(d, "config", k, v)
    for name in ("github", "archive"):
        sh(tmp_path, "init", "-q", "--bare", f"{name}.git")
        sh(d, "remote", "add", name, str(tmp_path / f"{name}.git"))
    sh(d, "config", "--add", el.PRIVATE_REMOTE, str(tmp_path / "archive.git"))
    el.install_hooks(d)
    sh(d, "add", ".")
    sh(d, "commit", "-qm", "Start")
    sh(d, "push", "-q", "github", "main")
    return d


def write(repo, path, text="x\n"):
    p = repo / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def use(repo, monkeypatch):
    for attr, value in (("REPO_ROOT", repo), ("DECKS", repo / "decks"), ("THEMES", repo / "themes")):
        monkeypatch.setattr(workbranch, attr, value)


def deck_md(theme="default"):
    return f"---\ntitle: secretlab talk\ntheme: {theme}\n---\n# A {{layout=bullets}}\n- x\n"


def start_deck(repo, monkeypatch, name="talk", theme="default"):
    use(repo, monkeypatch)
    return workbranch.work_deck(name, lambda n: write(repo, f"decks/{n}/{n}.md", deck_md(theme)))


def test_only_listed_paths_are_public():
    for p in ("src/presentation_vibe/cli.py", "decks/sample/sample.md", "themes/default/theme.yml",
              "README.md", ".claude/skills/animate/SKILL.md", "data/.gitkeep"):
        assert el.is_public(p), p
    for p in ("decks/talk/talk.md", "decks/samples/x.md", "themes/mine/logo.svg", "data/raw.wav",
              "target/x.mp4", "notes.txt", "README.md.bak", el.TERMS_FILE, ".claude/settings.json"):
        assert not el.is_public(p), p


def test_every_file_of_the_framework_is_listed():
    try:
        tracked = el.git("ls-files", "-z", cwd=REPO_ROOT).split("\0")
    except RuntimeError:
        pytest.skip("not a git checkout")
    strays = [f for f in tracked if f and not el.is_public(f)]
    assert not strays or el.current_branch(REPO_ROOT).startswith(el.LOCAL_BRANCHES), strays


def test_private_files_stay_off_main(repo):
    write(repo, "decks/talk/talk.md")
    assert sh(repo, "status", "-s").stdout == ""  # ignored
    sh(repo, "add", "-f", "decks/talk/talk.md")
    r = sh(repo, "commit", "-m", "Deck", ok=False)
    assert r.returncode and "private files on branch 'main'" in r.stderr
    assert "presentation_vibe work" in r.stderr


def test_terms_are_refused_in_framework_files_names_and_messages(repo):
    write(repo, "src/a.py", "a = 'SecretLab'\n")
    r = sh(repo, "commit", "-qam", "Change", ok=False)
    assert r.returncode and "src/a.py: 'SecretLab'" in r.stderr
    write(repo, "src/a.py", "a = 2\n")
    r = sh(repo, "commit", "-qam", "For secretlab", ok=False)
    assert r.returncode and "message: 'secretlab'" in r.stderr
    write(repo, "src/secretlab.py")
    sh(repo, "add", ".")
    assert "file name" in sh(repo, "commit", "-qm", "Add", ok=False).stderr


def test_deck_branch_versions_the_deck_and_separates_framework_work(repo, monkeypatch):
    done = start_deck(repo, monkeypatch)
    assert "created branch deck/talk" in done
    assert el.current_branch(repo) == "deck/talk"
    write(repo, "decks/talk/images/p.svg")  # new files are seen without git add -f
    write(repo, "src/a.py", "a = 2\n")
    sh(repo, "add", ".")
    r = sh(repo, "commit", "-m", "Both", ok=False)
    assert r.returncode and "mixes framework files and private files" in r.stderr
    sh(repo, "restore", "--staged", "src/a.py")
    sh(repo, "commit", "-qm", "Picture from secretlab")  # private: any message
    sh(repo, "commit", "-qam", "a is two")

    verdicts = [el.judge(c, el.load_terms(repo), repo) for c in el.waiting("main", "HEAD", repo)]
    assert [(v.kind, v.eligible) for v in verdicts] == [
        ("private", False), ("private", False), ("framework", True)]

    sh(repo, "switch", "-q", "main")
    assert not (repo / "decks" / "talk" / "talk.md").exists()
    sh(repo, "cherry-pick", verdicts[-1].sha)
    sh(repo, "push", "-q", "github", "main")
    write(repo, "decks/talk/animations/a/__pycache__/x.pyc")  # git leaves ignored files behind
    assert workbranch.work_deck("talk", None) == ["on branch deck/talk"]
    assert (repo / "decks" / "talk" / "images" / "p.svg").exists()
    assert [el.judge(c, None, repo).kind for c in el.waiting("main", "HEAD", repo)] == [
        "private", "private"]  # the copied commit is no longer waiting
    sh(repo, "merge", "-q", "--no-edit", "main")  # framework updates come in


def test_push_refuses_decks_also_under_another_name_or_past_the_hooks(repo, monkeypatch):
    start_deck(repo, monkeypatch)
    r = sh(repo, "push", "github", "deck/talk", ok=False)
    assert r.returncode and "deck and theme branches are private" in r.stderr
    r = sh(repo, "push", "github", "HEAD:refs/heads/main", ok=False)
    assert r.returncode and "private file: decks/talk/talk.md" in r.stderr
    url = sh(repo, "remote", "get-url", "github").stdout.strip()
    assert sh(repo, "push", url, "HEAD:refs/heads/x", ok=False).returncode
    sh(repo, "push", "-q", "archive", "deck/talk")  # marked private

    # removed again in a later commit: the history still has it
    sh(repo, "rm", "-qr", "decks/talk")
    sh(repo, "commit", "-qm", "Remove")
    assert sh(repo, "push", "github", "HEAD:refs/heads/main", ok=False).returncode

    sh(repo, "switch", "-qc", "fix", "main")
    write(repo, "src/a.py", "a = 'secretlab'\n")
    sh(repo, "commit", "-qam", "Sneak", "--no-verify")
    r = sh(repo, "push", "github", "fix", ok=False)
    assert r.returncode and "src/a.py: 'secretlab'" in r.stderr
    assert sh(repo, "ls-remote", "github").stdout.count("refs/heads") == 1


def test_framework_updates_merge_into_a_deck_named_like_a_forbidden_term(repo, monkeypatch):
    start_deck(repo, monkeypatch, "secretlab-talk")
    sh(repo, "switch", "-q", "main")
    write(repo, "src/a.py", "a = 2\n")
    sh(repo, "commit", "-qam", "a is two")
    sh(repo, "switch", "-q", "deck/secretlab-talk")
    assert el.default_base(repo) == "main" and [
        el.judge(c, None, repo).kind for c in el.waiting("main", "HEAD", repo)] == ["private"]
    sh(repo, "merge", "--no-edit", "main")
    assert "secretlab" in sh(repo, "log", "-1", "--format=%s").stdout
    write(repo, "src/a.py", "a = 3\n")  # an ordinary framework commit is still checked
    assert sh(repo, "commit", "-qam", "For secretlab", ok=False).returncode
    sh(repo, "switch", "-q", "main")
    assert el.default_base(repo) == "github/main"
    assert sh(repo, "push", "github", "deck/secretlab-talk:refs/heads/x", ok=False).returncode


def test_a_plain_push_of_a_deck_branch_fails_even_without_hooks(repo, monkeypatch):
    sh(repo, "config", "--unset-all", el.PRIVATE_REMOTE)
    start_deck(repo, monkeypatch)
    sh(repo, "config", "push.default", "current")
    sh(repo, "config", "remote.pushDefault", "github")
    r = sh(repo, "push", "--no-verify", ok=False)
    assert r.returncode and workbranch.NO_REMOTE in r.stderr
    assert "deck" not in sh(repo, "ls-remote", "github").stdout


def test_theme_branch_comes_with_the_deck_and_both_are_backed_up(repo, monkeypatch):
    use(repo, monkeypatch)
    write(repo, "themes/mine/theme.yml", "x: secretlab\n")  # a theme that is already there
    assert "created branch theme/mine" in workbranch.work_theme("mine", None)
    with pytest.raises(workbranch.WorkError, match="git switch main"):
        workbranch.work_deck("talk", None)
    sh(repo, "switch", "-q", "main")
    assert not (repo / "themes" / "mine").exists()
    assert "merged theme/mine" in start_deck(repo, monkeypatch, theme="mine")
    assert (repo / "themes" / "mine" / "theme.yml").exists()
    assert workbranch.work_deck("talk", None) == ["on branch deck/talk"]
    assert sh(repo, "push").returncode == 0  # a plain push goes to the private remote

    assert workbranch.backup() == ("archive", ["main", "deck/talk", "theme/mine"])
    assert sh(repo, "ls-remote", "--heads", "archive").stdout.count("refs/heads/") == 3
    assert sh(repo, "ls-remote", "--heads", "github").stdout.count("refs/heads/") == 1
    assert sh(repo, "push", "github", "theme/mine", ok=False).returncode
    assert sh(repo, "push", "github", "theme/mine:refs/heads/x", ok=False).returncode


def test_private_server_with_a_main_of_its_own(repo, monkeypatch):
    use(repo, monkeypatch)
    sh(repo, "switch", "-q", "--orphan", "old")  # older, unrelated history, as on the server
    write(repo, "old.txt", "secretlab\n")
    sh(repo, "add", "-f", "old.txt")
    sh(repo, "commit", "-qm", "Old", "--no-verify")
    sh(repo, "push", "-q", "archive", "old:main")
    sh(repo, "switch", "-q", "main")
    tree = sh(repo, "rev-parse", "main^{tree}").stdout.strip()
    joined = sh(repo, "commit-tree", tree, "-p", "old", "-p", "main", "-m", "Join").stdout.strip()
    sh(repo, "branch", "main-archive", joined)

    start_deck(repo, monkeypatch)
    sh(repo, "merge", "-q", "--no-edit", "main-archive")
    assert [el.judge(c, None, repo).kind for c in el.waiting("main", "HEAD", repo)] == ["private"]
    workbranch.backup()
    sh(repo, "fetch", "-q", "archive")
    assert sh(repo, "rev-parse", "archive/main^{tree}").stdout.strip() == tree

    sh(repo, "switch", "-q", "main")  # a framework update reaches the server without force
    write(repo, "src/a.py", "a = 2\n")
    sh(repo, "commit", "-qam", "a is two")
    workbranch.backup()
    sh(repo, "fetch", "-q", "archive")
    assert sh(repo, "diff", "main", "archive/main").stdout == ""
    assert len(el.waiting("github/main", "main", repo)) == 1  # on the server, not yet on GitHub
    sh(repo, "push", "-q", "github", "main")
    for ref in ("main-archive:refs/heads/main", "main-archive"):
        assert sh(repo, "push", "github", ref, ok=False).returncode

    sh(repo, "switch", "-q", "--detach", "archive/main")  # a colleague pushes to the server
    write(repo, "src/b.py", "b = 1\n")
    sh(repo, "add", ".")
    sh(repo, "commit", "-qm", "b")
    sh(repo, "push", "-q", "archive", "HEAD:main")
    sh(repo, "switch", "-q", "main")
    workbranch.backup()
    sh(repo, "fetch", "-q", "archive")
    assert "src/b.py" in sh(repo, "ls-tree", "-r", "--name-only", "archive/main").stdout
    sh(repo, "switch", "-q", "main-archive")
    with pytest.raises(workbranch.WorkError, match="checked out"):
        workbranch.backup()


def test_a_loose_theme_is_never_overwritten(repo, monkeypatch):
    use(repo, monkeypatch)
    workbranch.work_theme("mine", lambda n: write(repo, f"themes/{n}/theme.yml", "branch\n"))
    sh(repo, "switch", "-q", "main")
    write(repo, "themes/mine/theme.yml", "loose\n")
    with pytest.raises(workbranch.WorkError, match="themes/mine exists here"):
        start_deck(repo, monkeypatch, theme="mine")
    assert (repo / "themes" / "mine" / "theme.yml").read_text() == "loose\n"


def test_backup_needs_a_private_remote_and_a_renamed_one_is_not_private(repo, monkeypatch):
    start_deck(repo, monkeypatch)
    public = sh(repo, "remote", "get-url", "github").stdout.strip()
    sh(repo, "remote", "set-url", "archive", public)  # the marked name now points to GitHub
    with pytest.raises(workbranch.WorkError, match="no private remote"):
        workbranch.backup()
    assert sh(repo, "push", "archive", "deck/talk", ok=False).returncode


def test_merging_a_deck_branch_into_main_cannot_be_pushed(repo, monkeypatch):
    start_deck(repo, monkeypatch)
    sh(repo, "switch", "-q", "main")
    sh(repo, "merge", "-q", "--no-ff", "--no-edit", "deck/talk", ok=False)
    assert sh(repo, "push", "github", "main", ok=False).returncode


def test_work_keeps_an_existing_deck_and_never_overwrites(repo, monkeypatch):
    write(repo, "decks/talk/talk.md", "mine\n")
    start_deck(repo, monkeypatch)
    assert (repo / "decks" / "talk" / "talk.md").read_text() == "mine\n"
    sh(repo, "switch", "-q", "main")
    write(repo, "decks/talk/talk.md", "a second, loose copy\n")
    with pytest.raises(workbranch.WorkError, match="move the folder away"):
        workbranch.work_deck("talk", None)
    assert (repo / "decks" / "talk" / "talk.md").read_text() == "a second, loose copy\n"
    with pytest.raises(workbranch.WorkError, match="sample deck"):
        workbranch.work_deck("sample", None)


def test_worktree_shares_terms_hooks_and_private_themes(repo, monkeypatch, tmp_path):
    write(repo, "themes/mine/theme.yml")
    wt = tmp_path / "wt"
    sh(repo, "worktree", "add", "-q", "--detach", str(wt), "main")
    (wt / "themes").mkdir(exist_ok=True)
    done = start_deck(wt, monkeypatch, theme="mine")
    assert "linked theme mine (it has no branch)" in done and (wt / "themes" / "mine" / "theme.yml").exists()
    assert sh(wt, "status", "-s").stdout == ""
    write(wt, "src/a.py", "a = 'secretlab'\n")
    assert sh(wt, "commit", "-qam", "x", ok=False).returncode


def test_foreign_hooks_are_not_overwritten(repo):
    p = repo / ".git" / "hooks" / "pre-push"
    p.write_text("#!/bin/sh\necho mine\n")
    with pytest.raises(FileExistsError):
        el.install_hooks(repo)
    assert "mine" in p.read_text()


def test_talks_lists_branches_folders_and_the_server(repo, monkeypatch, tmp_path):
    start_deck(repo, monkeypatch)
    [t] = talks.talks(repo)
    assert (t.name, t.title, t.kind, t.here, t.unsaved) == ("talk", "secretlab talk", "branch", True, 0)
    assert t.not_backed_up == 1
    workbranch.backup()
    write(repo, "decks/talk/images/new.svg")
    assert talks.talks(repo)[0].unsaved == 1 and talks.talks(repo)[0].not_backed_up == 0
    with pytest.raises(workbranch.WorkError, match="uncommitted changes: decks/talk/images"):
        workbranch.work_deck("other", lambda n: write(repo, f"decks/{n}/{n}.md", deck_md()))
    (repo / "decks" / "talk" / "images" / "new.svg").unlink()
    sh(repo, "switch", "-q", "main")
    write(repo, "decks/loose/loose.md", deck_md())
    write(repo, "decks/sample/sample.md", deck_md())  # public, not a talk
    assert [(t.name, t.kind, t.checkout) for t in talks.talks(repo)] == [
        ("talk", "branch", None), ("loose", "folder", str(repo))]

    sh(repo, "worktree", "add", "-q", str(tmp_path / "wt"), "deck/talk")
    t = talks.talks(repo)[0]
    assert t.checkout == str(tmp_path / "wt") and not t.here
    sh(repo, "worktree", "remove", str(tmp_path / "wt"))
    sh(repo, "branch", "-qD", "deck/talk")
    assert ("talk", "server") in [(t.name, t.kind) for t in talks.talks(repo)]


def test_no_switch_while_a_build_is_running(repo, monkeypatch):
    fcntl = pytest.importorskip("fcntl")
    start_deck(repo, monkeypatch)
    sh(repo, "switch", "-q", "main")
    write(repo, "target/talk/.build.lock")
    assert talks.building(repo) == []
    with open(repo / "target" / "talk" / ".build.lock", "a+") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        assert talks.building(repo) == ["talk"]
        with pytest.raises(workbranch.WorkError, match="a build of talk is running"):
            workbranch.work_deck("talk", None)
    assert workbranch.work_deck("talk", None) == ["on branch deck/talk"]


def test_publish_does_everything_at_once_and_can_be_repeated(repo, monkeypatch):
    sh(repo, "config", "branch.main.remote", "github")
    start_deck(repo, monkeypatch)
    sh(repo, "switch", "-q", "main")
    write(repo, "src/a.py", "a = 2\n")
    sh(repo, "commit", "-qam", "a is two")
    workbranch.work_deck("talk", None)  # works from any branch
    assert workbranch.publish() == ["github: main (1 new)", "archive: main, deck/talk"]
    assert workbranch.publish() == ["github: main (0 new)", "archive: main, deck/talk"]
    heads = sh(repo, "ls-remote", "--heads", "github").stdout.split()
    assert heads == [sh(repo, "rev-parse", "main").stdout.strip(), "refs/heads/main"]


def test_publish_pushes_nothing_if_a_commit_is_not_eligible(repo, monkeypatch):
    use(repo, monkeypatch)
    sh(repo, "config", "branch.main.remote", "github")
    write(repo, "src/a.py", "a = 'secretlab'\n")
    sh(repo, "commit", "-qam", "x", "--no-verify")
    with pytest.raises(workbranch.WorkError, match="nothing was pushed"):
        workbranch.publish()
    assert sh(repo, "ls-remote", "--heads", "archive").stdout == ""
