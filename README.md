# presentation_vibe

Vibe-coded presentations: write a deck in Markdown, get animated slides rendered with
[manim](https://www.manim.community/) and presented with
[manim-slides](https://github.com/jeertmans/manim-slides), or exported to PowerPoint,
LibreOffice, PDF or (nightly) a website.

```markdown
# Mathematics
## The wave equation
### d'Alembert {layout=formula-focus}
$$ \frac{\partial^2 u}{\partial t^2} = c^2 \, \frac{\partial^2 u}{\partial x^2} $$ {anim=write}
. . .
Every solution is a sum of two travelling waves.
```

**Contents:** [Quick start](#quick-start) · [Where things are](#where-things-are) ·
[Use a deck or theme you received](#use-a-deck-or-theme-you-received) ·
[How to create a deck](#how-to-create-a-deck) · [How to create a theme](#how-to-create-a-theme) ·
[Present, export, publish](#present-export-publish) ·
[Your talks and the framework](#your-talks-and-the-framework) · [Concepts](#concepts) ·
[Editors](#editors) · [Commands](#commands) · [Development](#development) · [Contact](#contact)

## Quick start

```bash
git clone https://github.com/frzlff/presentation_vibe.git && cd presentation_vibe
conda env create -f environment.yml                    # or: mamba env create -f environment.yml
sudo apt install texlive-latex-extra texlive-science   # LaTeX for formulas (system, not conda)
conda activate presentation_vibe
presentation_vibe doctor                               # is everything there?

presentation_vibe build sample -q l                    # render the tour deck (a minute or so)
presentation_vibe present sample                       # → / space: next, ←: back, Q: quit
```

The tour deck [`decks/sample/sample.md`](decks/sample/sample.md) uses every feature and explains
it on its slides. Read it side by side with the result.

TeX Live is the only required system-wide dependency; everything else, including the
player's Qt Multimedia (`qt6-multimedia`), comes from `environment.yml`. Optional, also
system-wide: LibreOffice, only for `export --to odp` (`sudo apt install libreoffice-impress`). If an existing environment
fails with `libQt6Multimedia.so.6: cannot open shared object file` (or `doctor` reports a
missing package), update it: `mamba env update -y -n presentation_vibe -f environment.yml --prune`.

## Where things are

| place | what | in git |
|---|---|---|
| [`decks/`](decks/README.md) | **slide decks**, one folder each | only `sample/` |
| [`themes/`](themes/README.md) | **themes** (slide masters), one folder each | only `default/` |
| `data/` | raw inputs (recordings, measurements), never shared | no |
| `target/` | everything rendered, exported or packed | no |
| [`docs/`](docs/) | the reference: deck language, themes, vocabulary, errors | yes |
| `src/presentation_vibe/` | the framework | yes |
| `editors/` | VS Code extension, Neovim and Vim configs | yes |
| `.claude/skills/` | Claude skills: `/animate` turns described animations into code, `/talks` lists your talks and switches to one, `/publish` pushes and backs up in one pass | yes |
| `test/` | tests | yes |
| `vibe` | runs the framework of this folder (for worktrees) | yes |

Your own decks and themes stay on your machine: git ignores them, or versions a deck on a
[local branch](#your-talks-and-the-framework).

## Use a deck or theme you received

Decks and themes are zip files that contain one folder. Unzip them into `decks/` and `themes/`:

```bash
unzip mytheme.theme.zip -d themes/     # → themes/mytheme/theme.yml
unzip mytalk.deck.zip -d decks/        # → decks/mytalk/mytalk.md
presentation_vibe build mytalk
presentation_vibe present mytalk -F
```

With the theme the deck was made with, you get the same slides as its author. If the theme is
missing, `check` and `build` name the zip to ask for. Decks and themes contain Python code that
runs when you build: unzip only what comes from somebody you trust.

## How to create a deck

```bash
presentation_vibe new mytalk           # decks/mytalk/mytalk.md, a minimal skeleton
presentation_vibe check mytalk         # every problem, with line and slide
presentation_vibe build mytalk -q l    # quick render; -q h for the talk
presentation_vibe pack mytalk          # target/mytalk.deck.zip, to share it
```

```
decks/mytalk/
  mytalk.md          the slides; the front matter names the theme
  images/            pictures
  derived/           sounds and data made by recipes (manifest.yml)
  animations/<id>/   code of the described animations
```

The deck language: [docs/SYNTAX.md](docs/SYNTAX.md). The format, and what makes a deck
shareable: [docs/DECKS.md](docs/DECKS.md).

## How to create a theme

A theme is your slide master: colours, fonts, logo and, if needed, the drawing of title slide,
dividers and footer.

1. Copy the default: `cp -r themes/default themes/mytheme`
2. Edit `themes/mytheme/theme.yml`:

   ```yaml
   format: 1
   summary: My group, green on white.
   background: "#FFFFFF"
   text: "#1A1A1A"
   muted: "#6B6B6B"
   accent: "#0A7D4F"        # the one signal colour
   accent_alt: "#C2410C"    # second series in plots
   grid: "#D4D4D4"
   font_title: Inter        # font files go into fonts/
   font_body: Inter
   font_label: Inter
   logo: logo.svg
   wordmark: My Group       # bottom left on title and closing slide
   ```

3. Replace `logo.svg`, put your fonts into `fonts/`.
4. Only if colours and logo are not enough: change the composition in `master.py` (or delete it
   for the plain one).
5. Use it: `theme: mytheme` in the front matter of a deck, then `build` and `preview`.
6. Share it: `presentation_vibe pack --theme mytheme` → `target/mytheme.theme.zip`.

All keys, the logo's requirements, `master.py` with an example, and animations that belong to the
identity (```` ```animate {id=logo proprietary=true} ````): [docs/THEMES.md](docs/THEMES.md).

## Present, export, publish

Build once (`presentation_vibe build mytalk -q h`), then:

| for | command | result in `target/mytalk/` | speaker notes |
|---|---|---|---|
| the talk, native player | `present mytalk -F` | — | presenter view |
| PowerPoint | `export mytalk --to pptx` | `mytalk.pptx`, one autoplaying video per click | yes |
| LibreOffice Impress | `export mytalk --to odp` | `mytalk.odp` | yes |
| PDF | `export mytalk --to pdf` | `mytalk.pdf`, one page per click | no |
| PDF handout | `export mytalk --to handout` | `mytalk-handout.pdf`, one page per slide | no |
| a website (**nightly**) | `export mytalk --to html` | `mytalk-web/`, open `index.html` | no |
| one HTML file (**nightly**) | `export mytalk --to html-single` | `mytalk.html` | no |
| manim-slides elsewhere | `export mytalk --to manim` | `mytalk-manim.zip`, plays without this repository | yes |

`--notes` / `--no-notes` changes whether speaker notes are included.

> **HTML export is nightly**: usable, but not thought through yet; format and options may change.
> manim draws pixels, so every click is a video: text cannot be searched, selected or read by a
> screen reader, and does not adapt to a phone. Offer the PDF handout next to it.

To put a deck online, copy the whole folder `mytalk-web/` to a web server. It loads nothing from
other sites; arrow keys, taps or the on-screen arrows move through the clicks, and every click has
its own address (`.../#/12`).

## Your talks and the framework

Presentations are private, the framework is public; branches keep them apart.

```bash
presentation_vibe hooks            # once per clone: git checks the rules below
presentation_vibe work mytalk      # branch deck/mytalk, where the talk is versioned
presentation_vibe backup           # copy all talks and themes to your private server, if you have one
presentation_vibe publish          # main to GitHub (if eligible) and backup, in one go
presentation_vibe talks            # which talks you have and where they are open
presentation_vibe eligible         # which commits of this branch may go to GitHub
```

- `main` is the framework, as on GitHub. A talk lives on its branch `deck/<name>`,
  a private theme on `theme/<name>`; they never go to GitHub.
- A commit is either framework or private. Framework commits made during a talk are copied to
  `main` with `git cherry-pick` and can be contributed.
- A commit or push that would publish something private is refused.

The whole concept, with an example: [docs/WORKFLOW.md](docs/WORKFLOW.md).

## Concepts

**Headings are the structure.** The deepest heading level in the file is the slide level;
every shallower heading becomes a divider slide that announces the next part (subtitle
and background picture allowed). Every slide declares its layout:
`### Title {layout=bullets}`. Skipped levels and stray deep headings are errors.

**A closed vocabulary.** Layouts, entrance animations (`{anim=rise}`), widgets and recipes
are fixed names. Anything unknown is an error with a *did you mean* suggestion. No CSS:
the look comes from the theme.

<!-- generated:vocabulary-summary -->
| kind | names |
|---|---|
| layouts | `bullets`, `formula-focus`, `full-figure`, `image-right`, `title`, `two-column` |
| entrances (`anim=`) | `draw`, `fade`, `grow`, `none`, `rise`, `write` |
| blocks | `math`, `animate`, `chain`, `convolution`, `fourier`, `nn`, `placeholder`, `plot`, `sampling`, `spectrogram`, `wavelet` (widgets) |
| recipes | `chain_tone`, `chirp`, `convolve`, `room_impulse`, `synthetic_voice`, `to_wav`, `trim_audio`, `waveform` |

Details: [docs/VOCABULARY.md](docs/VOCABULARY.md).
<!-- /generated:vocabulary-summary -->

**Time.** Elements appear in document order: without `anim=` they fade in together, with
`anim=` each plays its entrance. `. . .` is a click. A ```` ```math ```` block is a derivation
with one click per step. Speaker notes: `> Note: ...`.

**Widgets** are reusable animations of concepts with parameters, played beat by beat
(one click per beat):

````markdown
```plot
functions: ["sin(2*pi*x)", "exp(-x) * sin(6*pi*x)"]
x_range: [0, 2]
```
````

**Described animations** cover everything else. You describe the animation in prose,
for example explaining an equation term by term, and Claude turns it into code with the
project skill `/animate`:

````markdown
```animate {id=conv-room}
Show x(t) * r(t) = s(t). 1. Circle x(t), caption "dry voice", draw the voice below ...
```
````

The build never interprets prose. It renders the cached `animations/<id>/scene.py`, and
`spec.yml` records which description it implements, the interpretation beat by beat and
any decisions. Change the text and the animation becomes *stale*. Leave it alone and its
code is never touched. Clear descriptions are implemented with the theme's defaults;
ambiguous ones lead to questions first. Reusable parts go into the library
(`src/presentation_vibe/library/`, [docs/LIBRARY.md](docs/LIBRARY.md)), so similar
animations get cheaper over time.

**Raw data stays private.** Raw inputs live in `data/` (gitignored). Recipes turn them into
files in `<deck>/derived/` (`derived/manifest.yml`), which are shared with the deck. A missing
derived file is reported with the recipe and the data needed to make it again.

**Errors point at slides.** Every problem is reported with file, line, slide number,
title and trail, and a documented code ([docs/ERRORS.md](docs/ERRORS.md)):

```
decks/talk/talk.md:42  slide 7 "Discretising"  (Foundations › The wave equation)
  error[unknown-layout]: unknown layout 'two-colum' — did you mean 'two-column'?
         layouts: bullets, formula-focus, full-figure, image-right, title, two-column
```

**Rendering is cached per slide.** Every slide is its own scene named by a hash of its
content, assets and the renderer's code, so only changed slides re-render, in parallel.

## Editors

A language server gives diagnostics while you type, completion, hover
documentation and highlighting. There is a VS Code extension, plus configs for Neovim,
Vim and PyCharm ([docs/EDITORS.md](docs/EDITORS.md)).

### VS Code

```bash
conda run -n presentation_vibe presentation_vibe editor vscode --install   # builds target/presentation-vibe.vsix and installs it
```

Then run *Developer: Reload Window*. Without `--install` only the `.vsix` is built
(install it with `code --install-extension target/presentation-vibe.vsix`). Needs VS Code
≥ 1.82 and the conda env; the extension starts the server with
`conda run --no-capture-output -n presentation_vibe presentation_vibe lsp`, so `conda`
must be on the PATH VS Code sees (start it with `code .` from a shell, or set
`presentationVibe.serverCommand` to the absolute path of the env's `presentation_vibe lsp`).

Open any `decks/**/*.md` (setting `presentationVibe.deckGlob`) and you get:

- **Diagnostics** as you type (squiggles + Problems panel, Ctrl+Shift+M); LaTeX and
  overflow checks after each save.
- **Completion** (Ctrl+Space) of `layout=`/`anim=`/`mode=` values, attribute keys, block
  names after a code fence (widgets insert their required parameters), widget parameters
  and file paths after `](` and `bg=`.
- **Hover** documentation of layouts, animations, widgets and parameters; on a heading,
  whether it is a slide or a divider.
- **Highlighting** of attribute keys/values, block names, `. . .`, `|||` and `> Note:`.

Nothing happening? Check *View → Output* (language server channel), try the server command
in a terminal, and run `presentation_vibe doctor`. Reload the window after changing server code.

## Commands

```bash
vibe new mytalk                 # create decks/mytalk/mytalk.md
vibe check mytalk               # every problem, with line and slide
vibe build mytalk -q l          # quick low-quality render; -q h for the talk
vibe present mytalk -F          # full-screen player (→/space: next, ←: back, Esc on the last slide: end)
vibe export mytalk --to pptx    # target/mytalk/mytalk.pptx
vibe export mytalk --to odp     # LibreOffice Impress (+ the pptx); needs LibreOffice
vibe export mytalk --to html    # nightly: target/mytalk/mytalk-web/, a website
vibe status mytalk              # described animations: up to date / stale / missing
vibe derive mytalk              # re-make derived assets from data/
vibe preview mytalk -s 7        # PNG of every click of slide 7 → target/mytalk/preview/
vibe pack mytalk                # target/mytalk.deck.zip, to share the deck
vibe pack --theme mytheme       # target/mytheme.theme.zip, to share the theme
```

(prefix with `conda run -n presentation_vibe` unless the env is active)

`build` shows a live progress bar on a terminal: slides done, the time left (from how long
each slide took last time, per quality, in `target/<deck>/timings.json`) and the slides
being rendered. `conda run` holds the output back until the end, so build in the activated
env (`conda activate presentation_vibe`) or with `conda run --no-capture-output -n
presentation_vibe vibe build mytalk`. In logs it prints one line per slide instead.
Only one build of a deck runs at a time; a second one waits for the first.

<!-- generated:cli -->
| command | what it does | options |
|---|---|---|
| `presentation_vibe backup` | Push main and all deck and theme branches to your private remote. |  |
| `presentation_vibe build DECK` | Check, then render every changed slide into target/<deck>/. | `-q` `--draft` `-j` `--force` |
| `presentation_vibe check DECK` | Validate a deck and report every problem with its line and slide. | `--fast` `--draft` |
| `presentation_vibe derive DECK FILES` | (Re-)make derived assets from data/ (all, or the given derived/ files). |  |
| `presentation_vibe docs` | Regenerate docs/*.md and the generated parts of README.md. | `--check` |
| `presentation_vibe doctor` | Check the toolchain: LaTeX, dvisvgm, ffmpeg, fonts, player, display, node. |  |
| `presentation_vibe editor NAME` | Editor support: build (and install) the VS Code extension, or show other configs. | `--install` |
| `presentation_vibe eligible HEAD` | Which commits of this branch may go to GitHub, and why the others may not. | `--base` |
| `presentation_vibe export DECK` | Convert the last build to PowerPoint, LibreOffice, PDF, manim-slides or (nightly) a website. | `--to` `-o` `--notes` |
| `presentation_vibe hooks` | Install the git hooks that keep private files off public branches and remotes. |  |
| `presentation_vibe lsp` | Start the language server on stdio (used by the editor extensions). |  |
| `presentation_vibe new NAME` | Create decks/<name>/<name>.md with a minimal skeleton. | `--title` |
| `presentation_vibe pack NAME` | Zip a deck (or a theme) for somebody else: they unzip it into decks/ (themes/). | `--theme` |
| `presentation_vibe present DECK PLAYER_ARGS` | Open the manim-slides player; extra arguments go to it (-F: full screen). |  |
| `presentation_vibe preview DECK` | Save the last frame of every click as PNG (+ sheet.png) from the last build. | `-s` |
| `presentation_vibe publish` | Push main to GitHub (if every commit is eligible) and back everything up, in one go. |  |
| `presentation_vibe stamp DECK ANIM_ID` | Record an animation's current description + hash in its spec.yml. |  |
| `presentation_vibe status DECK` | List described animations: up-to-date, stale, missing or broken. | `--json` |
| `presentation_vibe talks` | List your talks: where each is open, unsaved changes, last commit, backup. | `--json` |
| `presentation_vibe work NAME` | Put a deck on its own branch deck/<name> (or switch to it), where it is versioned. | `--theme` |

`vibe` is a short alias for `presentation_vibe`. DECK is a deck name (`sample`) or a path.
<!-- /generated:cli -->

## Development

```bash
conda run -n presentation_vibe pytest              # tests (incl. two real renders)
conda run -n presentation_vibe ruff check src test # lint
conda run -n presentation_vibe presentation_vibe docs   # regenerate docs/ and README parts
```

Generated documentation: [VOCABULARY](docs/VOCABULARY.md) · [ERRORS](docs/ERRORS.md) ·
[LIBRARY](docs/LIBRARY.md); hand-written: [SYNTAX](docs/SYNTAX.md) · [DECKS](docs/DECKS.md) · [THEMES](docs/THEMES.md) ·
[WORKFLOW](docs/WORKFLOW.md) · [EDITORS](docs/EDITORS.md).
To add a layout, animation, widget or recipe, add one file to its package (template in
the package's `base.py`) and a test. History: [CHANGELOG.md](CHANGELOG.md).

## Contact

First: [hannes.firzlaff@tum.de](mailto:hannes.firzlaff@tum.de), second (private, long-term):
[hannes.firzlaff@outlook.de](mailto:hannes.firzlaff@outlook.de). Also if you would like a deck or
a theme that is not in this repository.

## License

[MIT](LICENSE). The fonts in `themes/default/fonts/` are under the SIL Open Font License (their
licences are next to them).
