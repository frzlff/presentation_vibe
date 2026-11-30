# presentation_vibe — notes for Claude

Markdown decks → manim-slides presentations. Claude maintains the framework; other LLMs must be
able to read it. Humans: see README.md.

## Privacy (comes before every other rule)

This repository is public. Logos, house colours, wordmarks, names, talks and data of people or
organisations are not.

- **Published: only `decks/sample/` and `themes/default/`.** Every other deck and theme is
  gitignored and stays local; they are shared by their owner as zips (`pack`, docs/DECKS.md,
  docs/THEMES.md). Never `git add -f`, never weaken `.gitignore`, never copy their content
  (text, pictures, colours, animation code, results) into anything committed.
- **`data/` is never committed and never packed.** Decks use `derived/` files made by recipes;
  a derived file carries the data's content, so it is as private as the deck it is in.
- **Nothing identifying in committed files**: code, docstrings, tests, docs, sample deck, file
  names, CHANGELOG, commit messages. The only exception is README's *Contact* section. Name
  colour roles (accent, second accent), not house colours. Examples are invented ("My Group").
- **An animation that shows an identity** (a logo, ...) is tagged `proprietary=true`; its code
  lives in the private theme. Generic code goes to `library/`; code that draws an identity only
  to that theme's `master.py`. Unsure whether something is proprietary: ask, default to private.
- **Every commit is framework or private, never both** (docs/WORKFLOW.md; list: `PUBLIC` in
  `eligibility.py`, a new public path is added there deliberately). The hooks check it
  (`presentation_vibe hooks`); never `--no-verify`. They do not see pictures and sound: look.
  A leak that is committed but not pushed means rewriting that commit, not a follow-up commit.
- **Publishing or sending anything** to a public place (push, website, upload) only when the user
  asks for it. Speaker notes are left out of HTML exports unless `--notes`.

## Branches (docs/WORKFLOW.md)

- `main` = GitHub's `main`, framework only. Framework work: a branch off `main`.
- `deck/<name>` = one presentation (+ its theme, merged), `theme/<name>` = one private theme. Never
  pushed to a public remote, never merged into `main`. Create / switch with `presentation_vibe work
  [--theme] <name>`; no loose copy in another checkout. Updates come in with `git merge main`.
- Remotes: public unless the URL is marked (`presentation-vibe.privateRemote`). `presentation_vibe
  backup` pushes `main`, `deck/*`, `theme/*` to the private one, never forced. Never mark a remote
  private or force-push unless the user says so.
- Working on a talk and the framework needs a change: separate commit (code + test + CHANGELOG,
  message without the talk), then `presentation_vibe eligible`, cherry-pick onto `main`, test there,
  `git merge main` back. Push to GitHub only when the user asks.
- `main-<remote>` = that private server's `main` (own older history + merges of `main`), kept by
  `backup`; never push it to GitHub, never merge it into `main`.
- `archive/...` = history from before publication. Read only, never pushed, never merged.
- In a worktree use `./vibe <cmd>` and `PYTHONPATH=$PWD/src` for pytest: the conda env's
  `presentation_vibe` is an editable install of the main checkout.

## Finishing work (no loops)

A task is done when its result is committed, tested and, if the user asked for it, published. One
request, one pass:

- "push / publish / back up / reflect" = the whole of `/publish` at once, never half of it with the other
  half as a question. The private backup needs no extra permission once work on a talk is committed;
  the public push does (once per request, not per commit).
- **Normal states are not to-dos**: a talk or theme behind `main`, a build older than the code, an
  archive branch. Do not report them as leftovers, do not offer to fix them, do not merge `main` into
  all talks "to be in sync". Merge when a talk needs something from `main`, or on request.
- **Do not rebuild talks after framework changes.** The cache key covers only code that draws
  (`codehash.py`), so `build` re-renders what really changed, when somebody builds.
- A bug found while finishing is fixed within the same pass, before publishing. Found after: fix, test,
  commit, and say so in one line.
- End with the result. No list of further steps unless something is broken or needs a decision only the
  user can make.

## Run

- Env `presentation_vibe` (conda). Always `conda run -n presentation_vibe <cmd>`.
- Tests: `conda run -n presentation_vibe pytest` (~10 s, includes two real renders marked
  `render`; `-m "not render"` skips them). Lint: `conda run -n presentation_vibe ruff check src test`.
- After changing any docstring, Field description, registry entry, CLI command or
  diagnostic code: `presentation_vibe docs` — `test_docs` fails otherwise.
- TeX Live is **system** (apt: texlive-latex-extra, texlive-science); `presentation_vibe doctor`.
- Dependencies: edit `environment.yml`, then `mamba env update -y -n presentation_vibe -f environment.yml --prune`
  (`-y`, or it waits for a prompt forever). Never ad-hoc `pip/conda install`.

## Pins and why (do not "upgrade" casually)

- `manim=0.20.1`: manim-slides 5.7.0 crashes on manim 0.22 (`config.write_to_movie` gone).
- `pillow<12`: manim 0.20 calls `Image.fromarray(float, mode="RGBA")`.
- `vscode-languageclient` 9.0.1 in `editors/vscode/` (engines ^1.82).

## Architecture decision (agreed with the user, 2026-11-03)

Pipeline: `parser` (positions) → `structure` (heading rule) → `model` (pydantic) →
`validate` (fast tier for LSP / full tier with LaTeX + overflow) → `elements`/`builder`
→ one manim-slides scene per slide, named by content hash (`render`).
- **Heading rule** (user's choice): deepest heading level in a file = slide level,
  shallower = dividers. Layout is mandatory per slide. Guards: skipped level, stray deep heading.
- **Described animations = option B**: builds never call an LLM. `/animate`
  (`.claude/skills/animate/`) writes `animations/<id>/scene.py` + `spec.yml`; the hash in
  spec.yml decides stale/up-to-date. Never regenerate an up-to-date animation unasked.
- Rejected: generating Python per slide from Markdown (drift, no framework); reveal.js
  with manim clips (the theme in two systems, user wanted manim + no CSS); calling the Claude
  API at build time (cost, non-deterministic, discussion belongs in chat).

## Conventions

- `data/` gitignored raw inputs; decks never reference it directly — recipes turn it into
  `<deck>/derived/` files (`derived/manifest.yml`, `presentation_vibe derive`).
- `target/` = all output (renders, previews, .vsix, pptx, zips).
- One file per component in `layouts/`, `animations/`, `widgets/`, `recipes/`; the class
  docstring *is* the documentation. Generic animation code goes to `library/`, not scenes.
- Colours/fonts/sizes/timings only from the theme (`theme.yml`), what surrounds the content only
  from `master.py`. Docstrings name colour roles (accent, second accent), not colours.
- Errors only via documented `CODES`.
- Commits: feature by feature, each with a `CHANGELOG.md` entry (user preference).

## manim gotchas already solved (see the code before re-debugging)

- An exception inside a scene makes manim hang forever (writer thread) → `scene_classes`
  catches, prints and `os._exit(1)`; `render` also has a timeout.
- manim exits 0 when no scene is found → `render` checks `slides/<scene>.json` exists.
  Scene classes need `__module__` = the rendered file (`module=__name__`).
- Parallel renders race on a shared media dir → one `media/<scene>/` per scene; manim
  also writes `<name>_.svg` next to every parsed SVG → `elements._private_copy`.
- `VMobject.scale(scale_stroke=True)` applies the *group's* width to all members;
  SVG strokes are absolute → `elements.Picture` scales each member.
- `ImageMobject.set_opacity` breaks the pixel array → `elements.picture` edits alpha.
- The last rendered frame is never t=T → `wait_time_between_slides` + final `wait`.
- manim-slides drops audio in slide segments → `render.mux_audio` (pads with `apad`;
  `-shortest` once cut slides to the length of their sound).
- manim-slides reverses segments > 4 s with a forked Pool → deadlock; disabled via
  `max_duration_before_split_reverse = None` on the scene classes.
- Two builds of one deck at once deleted each other's scenes → `render.build_lock`
  (flock on `target/<deck>/.build.lock`); prune only scenes of the build's own quality
  (`scenes.idx.json`). Progress/ETA: `progress.py`, timings in `target/<deck>/timings.json`.
- `pkill -f <pattern>` from a shell kills that shell too (pattern is in its command line):
  use a regex that does not match itself, e.g. `pkill -f "S_2b04[0]9"`.

## Looking at results

`presentation_vibe build <deck> -q l` then `presentation_vibe preview <deck> [-s N]` →
`target/<deck>/preview/sheet.png` (read it as an image).
