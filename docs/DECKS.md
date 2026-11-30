# The deck format

A deck is a self-contained folder `decks/<name>/`, shared as `<name>.deck.zip`. With the same
version of this repository and the same theme it renders to the same slides anywhere.

```
decks/<name>/
  <name>.md                 the slides; the front matter names the theme (required)
  images/                   pictures
  derived/                  files made by recipes
    manifest.yml            recipe, inputs and parameters of each of them
  animations/<id>/          one folder per described animation
    scene.py                its code
    spec.yml                the description it implements, interpretation, decisions
  pack.yml                  written by `pack`: format, theme, presentation_vibe version
```

Rules, checked by `presentation_vibe pack`:

- the folder and the Markdown file have the same name;
- everything the slides use is inside the folder, or in the deck's theme (`themes/<theme>/...`);
- `data/` (raw inputs) is never shared; what the slides need of it is a file in `derived/`;
- `presentation_vibe check` reports no errors.

## Share a deck

```bash
presentation_vibe pack mytalk              # target/mytalk.deck.zip
presentation_vibe pack --theme mytheme     # target/mytheme.theme.zip, if the deck has its own theme
```

The zip contains the single folder `<name>/`. Rendered videos are not in it. `pack` does not
remove names or speaker notes: whatever is in the Markdown file is in the zip.

## Use a deck you received

```bash
unzip mytheme.theme.zip -d themes/
unzip mytalk.deck.zip -d decks/
presentation_vibe check mytalk             # names a missing theme
presentation_vibe build mytalk
```

`pack.yml` says which theme and which version of presentation_vibe the deck was made with.
Decks and themes contain Python code (`scene.py`, `master.py`) that runs when you check or
build: unzip only what comes from somebody you trust.
