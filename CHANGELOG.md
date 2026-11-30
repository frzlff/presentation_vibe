# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versioning: [SemVer](https://semver.org/).

## [Unreleased]

### Added
- Themes are self-contained folders `themes/<name>/`: `theme.yml` (format 1, validated, unknown
  keys are errors), optional `master.py`, logo, `fonts/`. `SlideMaster` (`master.py`) draws title
  slide, closing slide, dividers and footer; a theme overrides only what differs. The theme
  folder is part of the slides' cache key. How to make one: `docs/THEMES.md`.
- Deck format (`docs/DECKS.md`): a deck folder is self-contained. `presentation_vibe pack` writes
  `<deck>.deck.zip`, `pack --theme` `<theme>.theme.zip`; they are unzipped into `decks/` and
  `themes/`. A deck that uses files from elsewhere is refused.
- Animation tag ```` ```animate {id=... proprietary=true} ````: the generated code goes to the
  theme (`themes/<theme>/animations/<id>/`), not to the deck. `check` reports an untagged
  animation that uses a private theme's files (`proprietary-reference`), the tag in a deck with
  the public theme (`proprietary-theme`), and the folder to move when the tag changes.
- `export --to html` writes a website folder (`<deck>-web/index.html` + `assets/`): nothing is
  loaded from other sites, the deck's title, controls, a link per click. `--to html-single`: the
  same as one file. `--to manim`: a zip that plays with plain manim-slides. `--notes/--no-notes`;
  HTML leaves the speaker notes out by default (they were published before). HTML is flagged
  **nightly**.
- `test_identity`: searches every publishable file for the terms in `forbidden_terms.txt`.
- `presentation_vibe talks` lists the talks (open, put away, unversioned, on the server) with unsaved
  files, running builds and backup state; project skill `/talks` lets you choose one and switches
  there. `work` refuses to switch during a build or with uncommitted deck or theme files.
- `presentation_vibe publish` (skill `/publish`): `main` to the public server, if every commit is
  eligible, and the backup, in one repeatable step.
- MIT license.
- Presentations on private branches (`docs/WORKFLOW.md`): `presentation_vibe work <deck>` versions a
  deck on `deck/<name>`, `work --theme` a theme on `theme/<name>` (merged into the decks that use it),
  `backup` pushes them to a remote marked as private
  (also one whose `main` has its own history, kept in `main-<remote>`), `hooks` installs git hooks that keep framework and private files in
  separate commits and refuse to push private ones to a public remote, `eligible` lists which
  commits may be published. `./vibe` runs the framework of the folder it is in (worktrees).

### Fixed
- Changes to commands, checks, exports, git tools, comments or docstrings no longer re-render every
  slide of every deck: the cache key covers only code that draws (`codehash.py`).
- `opacity=` on an SVG background no longer fills shapes that only have an outline.

### Changed
- Layout of the repository: `decks/` and `themes/` at the top level (were in `assets/`),
  `editors/` (was `src/editors/`). Decks refer to theme files as `themes/<name>/...`.
- The default theme is generic: mint and violet on a dark field, Space Grotesk, Inter and
  JetBrains Mono, a stack of frames as motif. Inline code uses the theme's `font_code` (a bundled
  font, so decks look the same on every machine).
  Docstrings and the `/animate` skill name colour roles (accent, second accent), not colours.
- The sample deck has its own pictures (`images/`).

### Fixed
- Title slide: a title long enough to wrap to three lines pushed the author · date line into
  the wordmark. Logo and text block are now lifted until the byline clears it
  (`SlideMaster.title_layout`).

### Added
- Slide heading `{anim=NAME}`: default entrance for the slide's elements without their own
  `anim=`. `{layout=image-right anim=none}` shows the text from the first frame while the
  animation or widget plays (elements an entrance does not apply to still fade in).

### Changed
- `export --to pptx` no longer uses manim-slides' converter (`slides_pptx.py`): videos start
  by themselves the way PowerPoint writes "Start: Automatically", which DeckCraft follows
  too, and a clip whose first frame is empty (title, divider, end slide) shows its last
  frame as the still image, so no slide looks black in the editor or in thumbnails.

### Added
- `export --to handout`: `<deck>-handout.pdf`, one page per slide (its final frame).
  `--to pdf` still gives one page per click.

### Fixed
- Slide heading `anim=none`: text written *after* an animation or widget (e.g. the caption of
  a `full-figure` slide) is now also on screen from the first frame; such elements enter at
  the start of their click. Pictures now take the slide's default entrance too.
- `plot`: the series legend sits in a row above the axes (the axes shrink to make room)
  instead of inside the plot's top-right corner, where rising curves ran through it.
- Described animations re-render when a file their `scene.py` names changes (e.g. after
  `presentation_vibe derive`): the slide's cache key now covers those files, not only the
  animation's own folder. Before, a re-derived `rir.npy` kept the old render.

## [0.2.0] - 2026-11-09

### Changed
- `full-figure`: 0.5 units of air between the figure and its caption (was 0.15).
- Dynamic layouts: `full-figure`, `image-right` and `formula-focus` enlarge their text region
  (caption 14 % up to 30 % of the height, text column 45 % up to 60 % of the width, caption
  below a formula) and shrink the figure until the text fits, before reporting `overflow`.
  Slides that already fit are laid out exactly as before.
- Only the `sample` deck is distributed with the framework: all other decks under
  `assets/decks/` are gitignored.
- Slide master: the footer shows the deck title · subtitle on every slide and divider and the
  slide number as `N / total` (replaces the divider breadcrumb on content slides). Adding or
  moving a slide changes `total`, so all slides re-render.

### Added
- `vignette=` on pictures: raster edges fade into the background; in `image-right` such a
  picture is larger and reaches 7 % of the width under the text column (behind the text).
- Chain widget: `annotate` also takes a list (`[a]`) to label only some of m, K, a.
- Picture credit: `![alt](pic.png){credit="..."}` shows the owner / licence in small muted
  text centred under the picture (any layout; it fades in with the picture).
- README: VS Code install and usage instructions for the language server.
- Repository layout (`data/`, `target/`, `src/`, `test/`, `assets/`), conda
  environment `presentation_vibe` and packaging (`pyproject.toml`, CLI entry points
  `presentation_vibe` and `vibe`).
- Deck parser (`parser.py`, `inline.py`): strict line-based Markdown subset with exact
  line/column positions, `{key=value}` attributes, `. . .` pauses, `|||` column breaks,
  `$$` formulas, fenced blocks, `> Note:` speaker notes.
- Heading rule (`structure.py`): the deepest heading level is the slide level, shallower
  headings become dividers (subtitle, `bg=`/`opacity=`); guards against skipped levels and
  stray deep headings; strict front matter (`model.DeckMeta`).
- Diagnostics (`diagnostics.py`): every problem carries file, line, slide and a documented
  code; all problems are collected, with "did you mean" suggestions.
- Vocabulary registries (`registry.py`) discovered from `layouts/`, `animations/`,
  `widgets/`: layouts `title`, `bullets`, `two-column`, `image-right`, `formula-focus`,
  `full-figure`; entrances `none`, `fade`, `rise`, `write`, `draw`, `grow`; widget `plot`.
- Theme (`theme.py`), a typesetter with line wrapping and inline math on a
  common baseline (`typeset.py`) and the `Canvas` API for widgets / described animations.
- Derived assets (`derived.py`, `recipes/`): `derived/manifest.yml` records recipe,
  `data/` inputs and hashes; missing assets explain which recipe re-renders them from
  which data (and whether that data is on this machine); stale assets warn. Recipes
  `chirp`, `waveform`, `trim_audio`.
- Described animations (`described.py`): ```animate {id=...}` blocks implemented by
  `animations/<id>/scene.py` with `spec.yml` (description hash, interpretation, decisions);
  status up-to-date / stale / missing / broken; `stamp` records the description hash.
- Validation (`validate.py`, `latex.py`): fast tier (vocabulary, layout rules, widget
  parameters with YAML line numbers, files, derived assets, animation status) and full tier
  (every formula compiled with LaTeX, errors mapped to the formula's line; layout overflow).
  System TeX Live is checked with install hints.
- Rendering (`elements.py`, `builder.py`, `render.py`): one manim-slides scene per slide,
  named by a content hash so unchanged slides are never re-rendered; parallel renders;
  title slide and dividers (logo, motif, breadcrumbs);
  document-order playback with grouped default fades, `. . .` clicks and derivation steps.
- Audio in slides: segments get the scene's audio muxed back in (manim-slides drops it).
- CLI (`cli.py`, `presentation_vibe` / `vibe`): `check`, `build`, `present`, `export`
  (pptx / html / pdf), `status`, `stamp`, `derive`, `doctor`, `new`, `docs`, `lsp`.
- Animation library (`library/`): `equation.explain_term` / `mark_term` / `dismiss` to colour,
  circle and caption equation terms; `signals.waveform` / `stems` / `convolve`; recipes
  `synthetic_voice` and `room_impulse`.
- Language server (`lsp/`, `presentation_vibe lsp`): diagnostics (fast tier while typing,
  full tier on save), completion of layouts / animations / attribute keys / block names /
  widget parameters / file paths, hover docs (incl. "is this heading a slide or a
  divider?"), semantic tokens for highlighting.
- Editor support (`src/editors/`, `presentation_vibe editor`): VS Code extension (built with
  `vsce`, attaches to `assets/decks/**/*.md`), Neovim and Vim configs, PyCharm via LSP4IJ;
  see `docs/EDITORS.md`.
- Recipes `convolve` and `to_wav`; derived files may be made from other derived files
  (`derive` runs them in dependency order).
- Generated documentation (`docs.py`, `presentation_vibe docs`): `docs/VOCABULARY.md`,
  `docs/ERRORS.md`, `docs/LIBRARY.md` from docstrings and schemas, plus generated regions in
  README.md and `docs/SYNTAX.md`; a test fails when they are out of date.
- `docs/SYNTAX.md`: the deck language reference.
- `presentation_vibe preview`: last frame of every click as PNG plus a contact sheet.
- Project skill `/animate` (`.claude/skills/animate/`): turns stale / missing described
  animations into `scene.py` + `spec.yml` on top of the library, asking only when the
  description is ambiguous, then stamps, renders and inspects the result.
- Sample deck `assets/decks/sample/` touring every concept, with derived assets and the
  generated described animation `conv-room` (x(t) * r(t) = s(t), one term per click).
- README (concepts, cheatsheet) and CLAUDE.md.
- `library.convolution`: `SlidingConvolution` (f(τ) fixed, g(t − τ) sliding on one
  `ValueTracker`, the integrand shaded, (f * g)(t) traced on a second axis with the same
  horizontal scale) and `convolution_integral`; curves are drawn only over their support.
- Sample deck slide "Two boxes make a triangle" with the described animation `conv-rect`:
  rect * rect = Λ, g slides over f in two beats while the shaded overlap traces the triangle.
- `library.convolution`: `SlidingConvolution` can show the flip itself (`unflip()`, then
  `flip()` mirrors g(τ) into g(−τ)) and takes signed functions; new `DiscreteConvolution`
  (number cells: the kernel row slides one cell per step, the sum of products is written
  out, y[n] is added; zero padding). Expressions gain `rect`, `tri` and `step`.
- Widget `convolution`: a kernel is flipped and slides over a signal, the output grows one
  click at a time. Continuous for two expressions (integrand shaded, (f * g)(t) traced),
  discrete for two lists of numbers (cells). Non-symmetric kernels are mirrored on their
  own click; `stops`, `start`, `flip`, `names`, `formula`, `result`. Two sample slides and
  `test/test_widgets.py`.
- `library.wavelet`: Morlet `cwt` (FFT per scale, 1/s normalisation so rows compare),
  `freq_to_scale` and `WaveletScan` (signal below, scalogram above on the same time axis,
  a wavelet that stretches to a row, slides and fills it). Widget `wavelet`: the signal,
  the wavelet over its start, one click per scanned row, then the full scalogram; from an
  expression or a `.npy` file. Sample slide on `derived/chirp.npy`.
- Build progress (`progress.py`): a live bar on a terminal (slides done, time left, one row
  per running slide filling against its estimate), one line per slide elsewhere
  (`[done/total, ~left]`). Estimates come from each slide's last render time per quality
  (`target/<deck>/timings.json`); the time left simulates the worker pool. Slides render
  longest first. `rich` is now a declared dependency.
- Closing slide after the last slide (`build_end`): "Thank you" is written, with the deck
  title, author · date and `contact`.
  Front matter: `end_slide`, `end_title`, `end_subtitle`, `contact`.
- `present` runs manim-slides through `presentation_vibe.player`: Escape on the last slide
  closes the player (main and presenter window); elsewhere Escape is ignored, Q still quits.
- `library.network` (`Network`, `forward_pass`, `random_parameters`) and widget `nn`: a
  feed-forward network, one click per layer of a computed forward pass (edges by weight
  sign, size and contribution; neurons filled by activation, values inside), optional named
  outputs with the winner marked. Given or seeded weights; sigmoid, tanh, relu, linear.
- `export --to odp` (LibreOffice Impress): the pptx converted by a headless LibreOffice
  with a throw-away profile; videos stay embedded and auto-play. `export` notes when the
  last build was not `-q h`; `doctor` lists LibreOffice as optional (system).
- `library.lattice`: spring-mass lattices solved exactly by their normal modes and scaled
  to wave speed 1 (`Chain` with fixed / free ends, per-bead masses and per-spring
  stiffnesses, viscous damping; `String`, the wave-equation limit it converges to; `Grid`,
  a 2D scalar drumhead lattice with `tap()`), drawn by `ChainPicture` (zigzag springs,
  walls, beads glowing with their displacement) and `GridPicture` (oblique view), plus
  `time_trace` for a live sensor signal.
- Widget `chain`: a 1D spring-mass chain in motion - pulses released or launched,
  reflections at fixed / free ends, an `interface` to a heavier medium (echo), normal
  `modes` one click each, `refine` to more beads closing in on the `continuum`
  wave-equation curve, a `sensor` bead recorded as a signal, optional `sound`.
- Recipe `chain_tone`: the sound of a struck or plucked chain at one bead (modal synthesis,
  lowest mode at `f0`, dispersive partials), for `to_wav`.
- `library.spectral`: Fourier series terms (`series_terms`, periodic cosines or the sine
  modes of a fixed string; `partial_sum`), `spectrum`, `stft_columns`, `hann`,
  `alias_frequency`, and `SpectrogramScan` (a window slides along the signal and fills the
  spectrogram above it, column by column; `refill` for another window length).
- Widget `fourier`: a signal rebuilt term by term - each click shows the next sinusoid,
  raises its stem in the spectrum and morphs the partial sum; `basis: sine` for a plucked
  string as a sum of standing waves; `final` jumps to many terms.
- Widget `sampling`: a sine, its samples and the slowest sine through them; each click
  glides the frequency on, and above fs / 2 the samples lock onto an alias.
- Widget `spectrogram`: the STFT built before the audience's eyes, one window sliding
  along the signal; further `windows` re-fill it to show the time-frequency trade-off.
- Widget `placeholder`: a dashed TO DO frame for drafts - a figure or a part someone else
  supplies (`title`, `text`, `owner`, `items`), rendered like any figure.
- `library.signals`: `Box` (data coordinates in a box of the region), `curve` and
  `fill_to_zero` (shaded area above / below zero), for described animations.

### Changed
- `spectrogram` / `SpectrogramScan`: brightness is the magnitude in dB (`db_range`,
  default 40 dB), so weak partials show; frequency ticks print plainly (1600, not 1.6e+03).
- `chain`: the sensor trace is scaled to its own peak, so a weak response still fills its strip.
- `GridPicture` fills its box (the plane was drawn small and flat).

### Fixed
- `presentation_vibe docs` crashed on a `-> None` annotation (e.g. a dataclass in the
  library): annotations are now named by `_type_name`.
- Two builds of one deck at once (e.g. `-q h` while a `-q l` preview runs) broke each
  other: each rewrote `scenes.py` and pruned the scenes the other was still rendering
  (manim: `InvalidDataError ... partial_movie_file_list.txt`). A build now holds
  `target/<deck>/.build.lock`; a second build says who holds it and waits.
- A build pruned every scene it did not render itself, so switching between `-q l` and
  `-q h` threw the other quality's cache away. `scenes.idx.json` records each scene's
  quality; a build only prunes stale scenes of its own quality.
- `present` failed with `libQt6Multimedia.so.6: cannot open shared object file`: on
  conda-forge Qt Multimedia is a separate package that `pyside6` does not pull in.
  `qt6-multimedia` is now in `environment.yml`, and `doctor` checks the player's imports.
- Editing the code while a build ran failed every slide that started afterwards (manim
  asked "Choose number corresponding to desired scene"): scene names contain the code hash
  and each manim process recomputed it. The build now pins the hash in `scenes.py`; a deck
  edited mid-build gets a clear "changed while building, build again" instead.

### Notes
- manim is pinned to 0.20.1: manim-slides 5.7.0 fails on manim 0.22 (`config.write_to_movie`
  was removed).
- Pillow is pinned below 12: manim 0.20 calls `Image.fromarray(float, mode="RGBA")`.
- Fixed: slides with sound were cut to the sound's length (`-shortest`); parallel renders
  deleted each other's temporary SVG copies; manim-slides' forked video reversal deadlocked;
  a malformed spec.yml crashed `status`; manim wrote `./media` outside `target/`.
- Fixed while building: SVG stroke widths now scale with the picture; the frame a slide
  stops on is the animation's final state; a scene that raises no longer hangs manim.
- TeX Live comes from the system, not conda: conda-forge `texlive-core` lacks
  `amsmath`/`standalone`/`dvisvgm` and its `tlmgr` is broken.
