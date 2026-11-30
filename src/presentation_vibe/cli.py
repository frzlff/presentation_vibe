"""Command line: ``presentation_vibe <command>`` (alias ``vibe``).

A DECK argument is a deck name (``sample`` = ``decks/sample/sample.md``) or a path.
The README's command cheatsheet is generated from this file (``presentation_vibe docs``).
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import click

from .diagnostics import DeckError
from .paths import DECKS, REPO_ROOT, find_deck
from .slides_native import EXPORT_FORMATS, NIGHTLY


def _deck(name: str) -> Path:
    try:
        return find_deck(name)
    except FileNotFoundError as e:
        raise click.UsageError(str(e)) from None


def _report(diags, ok_message: str | None = None) -> int:
    if diags:
        click.echo(diags.format(REPO_ROOT))
    n_err, n_warn = len(diags.errors), len(diags.warnings)
    if n_err or n_warn:
        click.echo(f"\n{n_err} error(s), {n_warn} warning(s)")
    elif ok_message:
        click.echo(ok_message)
    return 1 if n_err else 0


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
def main() -> None:
    """Vibe-coded presentations: Markdown decks rendered with manim-slides."""


@main.command()
@click.argument("deck")
@click.option("--fast", is_flag=True, help="Skip LaTeX compilation and layout fitting.")
@click.option("--draft", is_flag=True, help="Pending described animations are warnings.")
def check(deck: str, fast: bool, draft: bool) -> None:
    """Validate a deck and report every problem with its line and slide."""
    from .validate import check_file

    _, diags = check_file(_deck(deck), full=not fast, draft=draft)
    sys.exit(_report(diags, "no problems"))


@main.command()
@click.argument("deck")
@click.option("-q", "--quality", type=click.Choice(["l", "m", "h", "k"]), default="h",
              show_default=True, help="l=480p15 m=720p30 h=1080p60 k=4K")
@click.option("--draft", is_flag=True, help="Render pending described animations as placeholders.")
@click.option("-j", "--jobs", type=int, default=None, help="Parallel renders (default: cores/2).")
@click.option("--force", is_flag=True, help="Re-render every slide, ignoring the cache.")
def build(deck: str, quality: str, draft: bool, jobs: int | None, force: bool) -> None:
    """Check, then render every changed slide into target/<deck>/."""
    from .progress import make_progress
    from .render import build as do_build

    try:
        r = do_build(_deck(deck), quality=quality, draft=draft, jobs=jobs, force=force,
                     log=click.echo, progress=make_progress(click.echo))
    except DeckError as e:
        sys.exit(_report(e.diagnostics))
    click.echo(f"built {len(r.scenes)} slides ({len(r.rendered)} rendered, {len(r.reused)} cached)"
               f" -> {r.target.relative_to(REPO_ROOT)}")


@main.command(context_settings={"ignore_unknown_options": True})
@click.argument("deck")
@click.argument("player_args", nargs=-1, type=click.UNPROCESSED)
def present(deck: str, player_args: tuple[str, ...]) -> None:
    """Open the manim-slides player; extra arguments go to it (-F: full screen)."""
    from .render import present as do_present

    try:
        sys.exit(do_present(_deck(deck), list(player_args)))
    except FileNotFoundError as e:
        raise click.ClickException(str(e)) from None


@main.command()
@click.argument("deck")
@click.option("--to", "fmt", type=click.Choice(EXPORT_FORMATS),
              default="pptx", show_default=True,
              help="odp = LibreOffice Impress (needs LibreOffice); pdf = one page per click, "
                   "handout = PDF with one page per slide; html (nightly) = a folder for a "
                   "website, html-single (nightly) = one HTML file; manim = zip for plain manim-slides.")
@click.option("-o", "--out", type=click.Path(path_type=Path), default=None,
              help="Output file or folder (default: in target/<deck>/).")
@click.option("--notes/--no-notes", default=None,
              help="Include the speaker notes (default: not in html, else yes).")
def export(deck: str, fmt: str, out: Path | None, notes: bool | None) -> None:
    """Convert the last build to PowerPoint, LibreOffice, PDF, manim-slides or (nightly) a website."""
    import json

    from .render import built_scenes
    from .render import export as do_export

    path = _deck(deck)
    try:
        target, _ = built_scenes(path)
        quality = json.loads((target / "build.json").read_text()).get("quality", "?")
        if quality != "h":
            click.echo(f"note: the last build is -q {quality}; for a talk run `build {deck} -q h` first")
        p = do_export(path, fmt, out, notes)
    except (FileNotFoundError, FileExistsError, RuntimeError) as e:
        raise click.ClickException(str(e)) from None
    click.echo(f"wrote {p}")
    if fmt in NIGHTLY:
        click.echo("note: HTML export is nightly: every click is a video, its text cannot be "
                   "searched or read aloud, and format and options may change", err=True)


@main.command()
@click.argument("deck")
@click.option("-s", "--slide", "slides", type=int, multiple=True,
              help="Only these slide numbers (repeatable).")
def preview(deck: str, slides: tuple[int, ...]) -> None:
    """Save the last frame of every click as PNG (+ sheet.png) from the last build."""
    from .render import preview as do_preview

    try:
        frames = do_preview(_deck(deck), list(slides) or None)
    except FileNotFoundError as e:
        raise click.ClickException(str(e)) from None
    if frames:
        click.echo(f"{len(frames) - 1} frames -> {frames[-1].parent.relative_to(REPO_ROOT)}/ "
                   "(sheet.png = all)")


@main.command()
@click.argument("deck")
@click.option("--json", "as_json", is_flag=True, help="Machine-readable (used by /animate).")
def status(deck: str, as_json: bool) -> None:
    """List described animations: up-to-date, stale, missing or broken."""
    from . import described
    from .structure import load

    d, diags, _ = load(_deck(deck))
    if d is None:
        sys.exit(_report(diags))
    sts = described.status(d)
    if as_json:
        click.echo(json.dumps([s.as_dict() for s in sts], indent=2))
        return
    if not sts:
        click.echo("no ```animate blocks in this deck")
    for s in sts:
        click.echo(f"{s.state:11} {s.id:24} slide {s.slide.number} \"{s.slide.title}\" "
                   f"(line {s.element.line}) {s.message}")


@main.command()
@click.argument("deck")
@click.argument("anim_id")
def stamp(deck: str, anim_id: str) -> None:
    """Record an animation's current description + hash in its spec.yml."""
    from . import described
    from .structure import load

    d, diags, _ = load(_deck(deck))
    if d is None:
        sys.exit(_report(diags))
    try:
        p = described.stamp(d, anim_id)
    except (KeyError, FileNotFoundError) as e:
        raise click.ClickException(str(e)) from None
    click.echo(f"stamped {p.relative_to(REPO_ROOT)}")


@main.command()
@click.argument("deck")
@click.argument("files", nargs=-1)
def derive(deck: str, files: tuple[str, ...]) -> None:
    """(Re-)make derived assets from data/ (all, or the given derived/ files)."""
    from .derived import derive as do_derive

    try:
        done = do_derive(_deck(deck).parent, list(files) or None)
    except (KeyError, ValueError, FileNotFoundError) as e:
        raise click.ClickException(str(e)) from None
    click.echo("derived: " + (", ".join(done) or "nothing"))


@main.command()
def doctor() -> None:
    """Check the toolchain: LaTeX, dvisvgm, ffmpeg, fonts, player, display, node."""
    from .latex import check_toolchain

    ok = True

    def line(good: bool, what: str, hint: str = "") -> None:
        nonlocal ok
        ok &= good
        click.echo(f"  {'ok ' if good else 'NO '} {what}"
                   + (f"\n        → {hint}" if hint and not good else ""))

    click.echo("LaTeX (system TeX Live)")
    problems = check_toolchain()
    line(not problems, "latex, dvisvgm and the packages manim needs")
    for p in problems:
        line(False, p.what, p.hint)
    click.echo("Rendering")
    for exe in ("ffmpeg", "ffprobe"):
        line(bool(shutil.which(exe)), exe, "conda env update -n presentation_vibe -f environment.yml")
    try:
        from .theme import register_fonts

        line(True, "fonts " + ", ".join(register_fonts()) + " (themes/*/fonts)")
    except Exception as e:  # noqa: BLE001
        line(False, f"fonts: {e}")
    import os

    click.echo("Presenting / editor")
    try:  # what manim_slides.present.player imports; fails without qt6-multimedia
        from qtpy.QtMultimedia import QAudioOutput, QMediaPlayer  # noqa: F401

        line(True, "Qt Multimedia for the player (PySide6 + qt6-multimedia)")
    except ImportError as e:
        line(False, f"Qt Multimedia for the player: {e}",
             "mamba env update -y -n presentation_vibe -f environment.yml --prune "
             "(installs qt6-multimedia; nothing system-wide)")
    line(bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")),
         "a display for the manim-slides player", "present needs a graphical session")
    line(bool(shutil.which("node")), "node (to package the VS Code extension)",
         "conda env update -n presentation_vibe -f environment.yml")
    click.echo("Optional")
    has_lo = bool(shutil.which("soffice") or shutil.which("libreoffice"))
    click.echo(f"  {'ok ' if has_lo else '-- '} LibreOffice (system), only for `export --to odp`"
               + ("" if has_lo else "\n        → sudo apt install libreoffice-impress"))
    sys.exit(0 if ok else 1)


@main.command()
@click.argument("name")
@click.option("--title", default=None, help="Title for the front matter.")
def new(name: str, title: str | None) -> None:
    """Create decks/<name>/<name>.md with a minimal skeleton."""
    _create_deck(name, title)
    click.echo(f"created {(DECKS / name / f'{name}.md').relative_to(REPO_ROOT)}"
               f"  → presentation_vibe check {name}")


@main.command()
@click.argument("name")
@click.option("--theme", "is_theme", is_flag=True, help="NAME is a theme: branch theme/NAME.")
def work(name: str, is_theme: bool) -> None:
    """Put a deck on its own branch deck/<name> (or switch to it), where it is versioned."""
    from .workbranch import WorkError, work_deck, work_theme

    try:
        for line in work_theme(name, _create_theme) if is_theme else work_deck(name, _create_deck):
            click.echo(line)
    except (WorkError, RuntimeError) as e:
        raise click.ClickException(str(e)) from None


@main.command()
@click.option("--json", "as_json", is_flag=True, help="Machine-readable (used by /talks).")
def talks(as_json: bool) -> None:
    """List your talks: where each is open, unsaved changes, last commit, backup."""
    from .talks import talks as find

    try:
        found = find()
    except RuntimeError as e:
        raise click.ClickException(str(e)) from None
    if as_json:
        click.echo(json.dumps([t.as_dict() for t in found], indent=2))
        return
    if not found:
        click.echo("no talks yet: presentation_vibe work <name>")
    for t in found:
        state = {"branch": "open here" if t.here else f"open in {t.checkout}" if t.checkout
                 else "put away", "folder": f"folder without a branch in {t.checkout}",
                 "server": f"only on the server ({t.branch})"}[t.kind]
        notes = [f"{t.unsaved} unsaved files"] * bool(t.unsaved) + \
            [f"building {', '.join(t.building or [])}"] * bool(t.building) + \
            [f"{t.not_backed_up} commits not backed up"] * bool(t.not_backed_up)
        click.echo(f"{t.name:20} \"{t.title}\"  {t.last_commit or ''}  {state}"
                   + "".join(f" · {n}" for n in notes))


@main.command()
def backup() -> None:
    """Push main and all deck and theme branches to your private remote."""
    from .workbranch import WorkError
    from .workbranch import backup as do_backup

    try:
        remote, branches = do_backup()
    except (WorkError, RuntimeError) as e:
        raise click.ClickException(str(e)) from None
    click.echo(f"on {remote}: " + ", ".join(branches))


@main.command()
def publish() -> None:
    """Push main to GitHub (if every commit is eligible) and back everything up, in one go."""
    from .workbranch import WorkError
    from .workbranch import publish as do_publish

    try:
        for line in do_publish():
            click.echo(line)
    except (WorkError, RuntimeError) as e:
        raise click.ClickException(str(e)) from None


@main.command()
@click.argument("head", default="HEAD")
@click.option("--base", default=None, help="Compare with this (default: main; on main: github/main).")
def eligible(head: str, base: str | None) -> None:
    """Which commits of this branch may go to GitHub, and why the others may not."""
    from . import eligibility as el

    try:
        base = base or el.default_base()
        terms = el.load_terms()
        verdicts = [el.judge(c, terms) for c in el.waiting(base, head)]
    except RuntimeError as e:
        raise click.ClickException(str(e)) from None
    for v in verdicts:
        mark = "ok     " if v.eligible else "private" if v.kind == "private" else "NO     "
        click.echo(f"{mark} {v.sha[:8]} {v.subject}")
        if mark.startswith("NO"):
            for p in v.problems[:8]:
                click.echo(f"           {p}")
    ok = [v.sha[:8] for v in verdicts if v.eligible]
    if terms is None:
        click.echo(f"note: no {el.TERMS_FILE}, only paths were checked")
    if not verdicts:
        click.echo(f"nothing that {base} does not have")
    elif ok and el.current_branch() != "main":
        click.echo("\ncopy the framework commits to main:\n  git switch main && git cherry-pick "
                   + " ".join(ok))
    sys.exit(1 if any(not v.eligible and v.kind != "private" for v in verdicts) else 0)


@main.command()
def hooks() -> None:
    """Install the git hooks that keep private files off public branches and remotes."""
    from .eligibility import install_hooks

    try:
        for p in install_hooks(REPO_ROOT):
            click.echo(f"installed {p}")
    except (FileExistsError, RuntimeError) as e:
        raise click.ClickException(str(e)) from None


def _create_theme(name: str) -> None:
    from .paths import PUBLIC_THEME, THEMES

    shutil.copytree(THEMES / PUBLIC_THEME, THEMES / name,
                    ignore=shutil.ignore_patterns("__pycache__"))


def _create_deck(name: str, title: str | None = None) -> None:
    d = DECKS / name
    p = d / f"{name}.md"
    if p.exists():
        raise click.ClickException(f"{p.relative_to(REPO_ROOT)} already exists")
    for sub in ("images", "derived", "animations"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    p.write_text(f"""---
title: {title or name.replace('-', ' ').title()}
subtitle: A subtitle
author: Your Name
---

# First part

## First slide {{layout=bullets}}
- One point
- Another point
. . .
- Revealed after a click {{anim=rise}}

> Note: speaker notes go here.
""", encoding="utf-8")


@main.command()
@click.argument("name")
@click.option("--theme", "is_theme", is_flag=True, help="Pack the theme NAME instead of the deck NAME.")
def pack(name: str, is_theme: bool) -> None:
    """Zip a deck (or a theme) for somebody else: they unzip it into decks/ (themes/)."""
    from .pack import PackError, pack_deck, pack_theme
    from .paths import PUBLIC_THEME
    from .structure import load

    try:
        if is_theme:
            p = pack_theme(name)
            click.echo(f"wrote {p.relative_to(REPO_ROOT)}  → unzip into themes/")
            return
        path = _deck(name)
        p = pack_deck(path)
    except PackError as e:
        raise click.ClickException(str(e)) from None
    click.echo(f"wrote {p.relative_to(REPO_ROOT)}  → unzip into decks/")
    theme = load(path)[0].meta.theme
    if theme != PUBLIC_THEME:
        click.echo(f"it needs the theme '{theme}': presentation_vibe pack --theme {theme}")


@main.command()
@click.option("--check", "check_only", is_flag=True, help="Fail if the docs are out of date.")
def docs(check_only: bool) -> None:
    """Regenerate docs/*.md and the generated parts of README.md."""
    from .docs import write_all

    changed = write_all(check_only=check_only)
    for p in changed:
        click.echo(("outdated: " if check_only else "wrote ") + str(p.relative_to(REPO_ROOT)))
    if check_only and changed:
        sys.exit(1)
    if not changed:
        click.echo("docs are up to date")


@main.command()
@click.argument("name", type=click.Choice(["vscode", "neovim", "vim", "pycharm"]))
@click.option("--install", is_flag=True, help="vscode: also install the extension into VS Code.")
def editor(name: str, install: bool) -> None:
    """Editor support: build (and install) the VS Code extension, or show other configs."""
    import subprocess

    editors = REPO_ROOT / "editors"
    if name == "vscode":
        ext = editors / "vscode"
        vsix = REPO_ROOT / "target" / "presentation-vibe.vsix"
        subprocess.run(["npm", "ci", "--no-audit", "--no-fund"], cwd=ext, check=True)
        subprocess.run(["npx", "--yes", "@vscode/vsce@3", "package", "--allow-missing-repository",
                        "--skip-license", "--out", str(vsix)], cwd=ext, check=True)
        click.echo(f"built {vsix.relative_to(REPO_ROOT)}")
        if install:
            subprocess.run(["code", "--install-extension", str(vsix), "--force"], check=True)
            click.echo("installed; reload VS Code and open a deck in decks/")
        else:
            click.echo(f"install with: code --install-extension {vsix}")
        return
    paths = {"neovim": editors / "neovim" / "presentation_vibe.lua",
             "vim": editors / "vim" / "presentation_vibe.vim"}
    if name in paths:
        click.echo(f"config: {paths[name]}\nsee docs/EDITORS.md")
    else:
        click.echo("PyCharm: install the LSP4IJ plugin and add a language server with the command\n"
                   "  conda run --no-capture-output -n presentation_vibe presentation_vibe lsp\n"
                   "mapped to *.md files; details in docs/EDITORS.md")


@main.command()
def lsp() -> None:
    """Start the language server on stdio (used by the editor extensions)."""
    from .lsp.server import serve

    serve()


if __name__ == "__main__":
    main()
