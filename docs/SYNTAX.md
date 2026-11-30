# Deck syntax

A deck is one Markdown file, `decks/<name>/<name>.md`. The language is a strict
subset of Markdown plus `{key=value}` attributes. Anything it does not understand is an
error that names the line and the slide — nothing is silently ignored.

The worked example is [`decks/sample/sample.md`](../decks/sample/sample.md):
it uses every construct below and explains it on its slides.

## Front matter

```yaml
---
title: How Strings Vibrate          # required
subtitle: Waves and their modes     # optional, all below too
author: Your Name
date: 2026-11-03
theme: default                      # see THEMES.md
latex_packages: [physics, siunitx]  # extra LaTeX packages for formulas
title_slide: true                   # generate a title slide from this block
end_slide: true                     # generate a closing slide after the last slide
end_title: Thank you                # its large line (default)
end_subtitle: Questions?            # the line under it (default: the title)
contact: you@example.org            # shown on the closing slide
---
```

In the player, Escape on the closing slide (the last slide) ends the presentation;
elsewhere Escape does nothing, Q quits at any point.

Unknown keys are errors (`titel:` → *did you mean 'title'*).

## Headings: slides and dividers

**The deepest heading level used in the file is the slide level.** Every shallower
heading is a *divider*: a slide announcing the next part, styled by its depth (the top
level gets the theme's motif). The footer of every slide and divider shows the deck
title · subtitle and the slide number as `N / total`; a divider shows the trail of
dividers it sits in above its title.

```markdown
# Mathematics                     ← divider, depth 0
Subtitle line (optional)          ← the only content a divider may carry
## The wave equation              ← divider, depth 1
### d'Alembert {layout=formula-focus}   ← slide (### is the deepest level)
```

* Content slides **must** declare a layout: `{layout=...}` at the end of the heading.
* Dividers may carry one paragraph (subtitle), speaker notes and `{bg=picture opacity=0.2}`.
* Levels may not be skipped (`#` followed by `###` is an error).
* *Stray deep heading* guard: if a few headings sit one level deeper than the rest, they
  would silently turn every other heading into a divider. `check` names those few lines
  instead of reporting dozens of "content under divider" errors.
* A file with a single heading level has only slides.

## Inside a slide

Elements appear in document order.

| Markdown | Element |
|---|---|
| a paragraph | text (`**bold**`, `*italic*`, `` `code` ``, `$inline math$`) |
| `- item` / `1. item` (two levels) | bullets; each item may have its own `{anim=}` |
| `$$ ... $$ {anim=write}` (one or more lines) | a formula |
| ```` ```math ```` one formula per line | a derivation: one click per step, morphing |
| `![alt](picture.svg){anim=draw width=0.5}` | a picture (`.svg` can be drawn; `.png/.jpg`) |
| `![alt](picture.png){credit="Photo: J. Doe, CC BY 4.0"}` | the same, with the owner/licence in small text centred under the picture |
| `![label](sound.wav)` | audio: starts playing at this point |
| `> quoted text` | a quote |
| `> Note: ...` | speaker notes (shown in the presenter, not on the slide) |
| ```` ```<widget> ```` + YAML | a widget (see VOCABULARY.md) |
| ```` ```animate {id=...} ```` + prose | a described animation (see below) |
| `. . .` alone on a line | a click |
| `\|\|\|` alone on a line | column break (`two-column` only) |
| `<!-- ... -->` | an author comment, ignored |

Not supported (errors with a hint): `---` as a slide separator, tables.

### Timing

* Elements **without** `anim=` fade in together, as one group, until the next animated
  element or click.
* An element **with** `anim=` plays its entrance on its own, in order.
* `. . .` waits for a click. A ```` ```math ```` derivation clicks between its steps.
* Widgets and described animations decide their own clicks ("beats").

### Paths

Paths are relative to the deck file. Paths starting with `themes/` or `data/`
are relative to the repository root. There is no fallback search. A missing file is an error at its line.

* `images/` — pictures of this deck (shared with the deck);
* `derived/` — files made by recipes, usually from `data/` (shared with the deck, see below);
* `themes/<theme>/` — files of the deck's theme (its logo, ...);
* `data/` — raw data, **never committed**; decks should not reference it directly.

## Attributes

`{key=value key2="value with spaces"}` at the end of a heading, paragraph, list item,
picture or formula, or after the name of a fenced block. Only these keys exist:

<!-- generated:attributes -->
| where | key | meaning |
|---|---|---|
| slide heading | `layout` | required: the layout of this slide (see VOCABULARY.md) |
| slide heading | `anim` | default entrance of this slide's elements without their own anim=; 'none' = present from the first frame (e.g. text next to an animation) |
| slide heading | `bg` | background picture (path) |
| slide heading | `opacity` | background opacity, 0..1 (default 1) |
| divider heading | `bg` | background picture (path) |
| divider heading | `opacity` | background opacity, 0..1 (default 1) |
| paragraph | `anim` | entrance animation |
| list item | `anim` | entrance animation of this item |
| quote | `anim` | entrance animation |
| image | `anim` | entrance animation |
| image | `width` | fraction of the region width, 0..1 |
| image | `credit` | owner / licence of the picture, small and centred under it |
| image | `vignette` | fade the edges into the background, 0..1 = width of the fade (e.g. 0.25); in 'image-right' the picture may then reach under the text. Raster pictures only |
| audio | — | no attributes |
| formula | `anim` | entrance animation |
| math block | `mode` | transform (default: each step morphs into the next) | stack |
| animate block | `id` | required: unique id, the key of the generated code's cache |
| animate block | `proprietary` | true: shows something of the theme's identity (its logo, ...); its code goes to themes/<theme>/animations/, so it is shared with the theme, not with the deck (default false) |
| widget block | — | no attributes |
<!-- /generated:attributes -->

## Derived assets

`<deck>/derived/manifest.yml` lists every derived file with its recipe, its inputs
(usually in `data/`, or other derived files) and parameters:

```yaml
voice.wav:
  recipe: trim_audio
  inputs: {audio: data/recordings/singer.wav}
  params: {start: 12.5, duration: 4}
```

`presentation_vibe derive <deck> [file]` (re)makes them and records the inputs' hashes.
`check` then reports a missing derived file with the recipe and data needed to re-render
it, and whether that data is present on this machine; changed data marks it *stale*.

## Described animations

````markdown
```animate {id=conv-room}
Show x(t) * r(t) = s(t). Circle x(t) in the accent colour, caption "dry voice", draw the voice
below it. Next click: r(t) ... Next click: s(t) ...
```
````

Describe *what* should happen, beat by beat. The build never interprets prose: it renders
`animations/<id>/scene.py`, generated by Claude with the `/animate` skill and cached with
the description's hash in `animations/<id>/spec.yml`. Changing the description makes the
animation *stale*. `build` refuses it until it is regenerated; `build --draft` shows a
placeholder. Unchanged descriptions are never regenerated.

**Proprietary animations.** An animation that shows something of the theme's identity (a logo,
...) is tagged:

````markdown
```animate {id=logo-reveal proprietary=true}
The strokes of themes/mytheme/logo.svg are drawn one after the other ...
```
````

Its code goes to `themes/<theme>/animations/<id>/` and is shared with the theme; the
description stays in the deck. Adding or removing the tag later: `check` names the folder to
move. See [THEMES.md](THEMES.md#5-animations-that-belong-to-the-identity).
