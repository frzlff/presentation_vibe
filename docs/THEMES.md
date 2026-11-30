# How to create a theme

A theme is the slide master: everything that identifies a speaker or an organisation
(colours, fonts, logo, wordmark, the composition of title slide, dividers and footer). It is a
self-contained folder `themes/<name>/`, shared as `<name>.theme.zip`. A deck chooses it in its
front matter:

```yaml
theme: mytheme
```

Only `themes/default/` is in git. Every other folder in `themes/` is gitignored, because a
corporate identity is usually not yours to publish.

## 1. Copy the default

```bash
cp -r themes/default themes/mytheme
```

| file | what it is | needed |
|---|---|---|
| `theme.yml` | colours, fonts, sizes, logo, wordmark | yes |
| `logo.svg` | the mark on the title slide and in the footer | no |
| `fonts/` | `.ttf` / `.otf` files, registered automatically | no |
| `master.py` | `class Master(SlideMaster)`: your own composition | no |
| `animations/<id>/` | described animations tagged `proprietary=true` (section 5) | no |

Delete `master.py` if you want the plain composition without the default theme's motif.

## 2. Colours, fonts and wordmark: `theme.yml`

```yaml
format: 1
summary: My group, green on white.

background: "#FFFFFF"
text: "#1A1A1A"
muted: "#6B6B6B"
accent: "#0A7D4F"
accent_alt: "#C2410C"
grid: "#D4D4D4"

font_title: Inter
font_body: Inter
font_label: Inter

logo: logo.svg
wordmark: My Group
```

- Colours are `"#RRGGBB"`, in quotes (`#` starts a comment in YAML). Widgets, the library and
  described animations only use these roles, so every animation follows the theme. Check the
  contrast of `text` and `accent` on `background` (aim for 4.5 : 1 for text).
- Fonts are *family* names, as printed by `fc-scan --format '%{family}\n' fonts/*.ttf`. Put
  the files into `fonts/`, with their licence. A family that is neither there nor installed is
  silently replaced by the system's default font, and the slides look different elsewhere.
- Larger text or a wider font can make content overflow: run `presentation_vibe check`.

All keys (an unknown key is an error):

<!-- generated:theme-keys -->
| key | default | meaning |
|---|---|---|
| `format` | required | version of the theme format: 1 |
| `summary` | required | one line: what the theme looks like |
| `background` | required | slide background |
| `text` | required | text, formulas, third series in plots |
| `muted` | required | secondary text: footer, captions |
| `accent` | required | the one signal colour: focus, first series, slide number |
| `accent_alt` | required | second series; must be distinguishable from `accent` |
| `grid` | required | axes, rules, thin structure |
| `font_title` | required | font family of titles |
| `font_body` | required | font family of text |
| `font_label` | required | font family of footer, axis names, annotations |
| `font_code` | `'DejaVu Sans Mono'` | font family of `code` |
| `label_letter_spacing` | `1800` | letter spacing of labels, 1/1024 pt |
| `label_uppercase` | `True` | labels in capitals |
| `size_display` | `60` | title slide, top-level dividers |
| `size_title` | `38` | slide titles |
| `size_body` | `28` | text |
| `size_small` | `21` | captions, small text |
| `size_label` | `15` | labels |
| `size_formula` | `44` | formulas |
| `margin_x` | `0.9` | left and right margin |
| `margin_top` | `0.6` | top margin |
| `margin_bottom` | `0.55` | height of the footer line above the bottom edge |
| `title_gap` | `0.45` | space between title and content |
| `para_gap` | `0.32` | space between stacked elements |
| `bullet_gap` | `0.2` | space between bullets |
| `stroke_width` | `4` | line width |
| `t_fast` | `0.5` | duration of fades |
| `t_normal` | `1.0` | duration of most animations |
| `t_slow` | `2.0` | duration of drawing curves |
| `logo` | `None` | SVG file in the theme folder: title slide and footer |
| `wordmark` | `''` | organisation, bottom left on title and closing slide |
<!-- /generated:theme-keys -->

## 3. Logo

An SVG made of paths, with the strokes and fills already in the right colours (the theme does
not recolour it). Convert text to outlines, avoid gradients, filters and embedded bitmaps:
manim ignores them. It is drawn stroke by stroke on the title slide at 1.6 units height and
shown at 0.32 units (4 % of the slide height) in the footer, so fine detail disappears there.
Without the key `logo` there is none.

## 4. Composition: `master.py` (only if colours and logo are not enough)

`SlideMaster` (`src/presentation_vibe/master.py`) draws the neutral composition. Subclass it
as `Master` and override only the methods that differ:

| method | returns / does |
|---|---|
| `logo(height)` | the logo mobject, or `None` |
| `wordmark()` | organisation name, bottom left on title and closing slide |
| `motif(title)` | decoration left of a top-level divider's and the closing title |
| `footer(number, total)` | the footer of content slides and dividers |
| `title(scene)` | plays the title slide |
| `end(scene)` | plays the closing slide |
| `divider(scene, d)` | plays a divider (`d.depth`, `d.title`, `d.subtitle`, `d.trail`) |

Example: concentric rings instead of the bar, and a footer without the deck title.

```python
from manim import RIGHT, Circle, VGroup

from presentation_vibe.inline import parse_inline
from presentation_vibe.layouts.base import FRAME_H, FRAME_W
from presentation_vibe.master import SlideMaster
from presentation_vibe.typeset import label_style, typeset


class Master(SlideMaster):
    def motif(self, title):
        th = self.theme
        return VGroup(*[Circle(radius=r, color=th.accent, stroke_width=th.stroke_width)
                        for r in (0.2, 0.4, 0.6)])

    def footer(self, number, total):
        th = self.theme
        num = typeset(parse_inline(f"{number}"), label_style(th, th.accent), 3)
        return VGroup(num.move_to([FRAME_W / 2 - th.margin_x, -FRAME_H / 2 + th.margin_bottom, 0],
                                  aligned_edge=RIGHT))
```

- The frame is 14.22 × 8 manim units, origin in the centre (`FRAME_W`, `FRAME_H`). Keep the
  bottom 0.35 units above `margin_bottom` for the footer; layouts leave that strip free.
- Read colours, sizes and timings from `self.theme`; the deck's front matter is
  `self.deck.meta`.
- The positions of titles and content on normal slides are *layouts* (`layouts/`), shared by
  all themes.

A PowerPoint master cannot be imported. Read its colours (*Design → Variants → Colors*), its
fonts and its logo (the `.pptx` is a zip: `ppt/theme/theme1.xml` and `ppt/media/`) and put them
into steps 2 and 3.

## 5. Animations that belong to the identity

An animation that shows the identity on a content slide (the logo assembling itself, ...) is
tagged in the deck:

````markdown
```animate {id=logo-reveal proprietary=true}
The strokes of themes/mytheme/logo.svg are drawn one after the other ...
```
````

`/animate` writes its code to `themes/mytheme/animations/logo-reveal/` instead of the deck's
folder. It is shared with the theme, every deck in this theme can use it (same id, same
description), and the deck itself stays free of the identity. `check` refuses an untagged
animation that uses files of a private theme, and the tag in a deck that uses `default`.

## 6. Look at it and share it

Set `theme: mytheme` in the front matter of a deck, then

```bash
presentation_vibe check mydeck                  # overflow, mistakes in theme.yml
presentation_vibe build mydeck -q l
presentation_vibe preview mydeck                # target/mydeck/preview/sheet.png
presentation_vibe pack --theme mytheme          # target/mytheme.theme.zip
```

Whoever gets the zip unzips it into `themes/`. Every file of the theme folder is part of the
slides' cache key, so a change re-renders the decks using that theme and no others. Restart
the language server after adding a theme.
