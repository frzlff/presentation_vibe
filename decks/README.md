# decks/ — one folder per slide deck

```
decks/<name>/
  <name>.md        the slides (docs/SYNTAX.md)
  images/          pictures
  derived/         sounds and data made by recipes, with manifest.yml
  animations/<id>/ code of the described animations
```

**You received a `<name>.deck.zip`?** Unzip it here, so that `decks/<name>/<name>.md` exists.
If it needs a theme, unzip `<theme>.theme.zip` into `../themes/`. Then
`presentation_vibe build <name>`.

**To share a deck:** `presentation_vibe pack <name>` writes `target/<name>.deck.zip`.

Only `sample/` is on GitHub. Everything else you put here stays on your machine: git ignores it,
or `presentation_vibe work <name>` versions it on a private branch
([docs/WORKFLOW.md](../docs/WORKFLOW.md)).
Format: [docs/DECKS.md](../docs/DECKS.md).
