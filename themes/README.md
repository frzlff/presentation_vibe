# themes/ — one folder per theme (slide master)

```
themes/<name>/
  theme.yml        colours, fonts, sizes, logo, wordmark
  master.py        own drawing of title slide, dividers, footer   (optional)
  logo.svg         the mark                                       (optional)
  fonts/           .ttf / .otf files                              (optional)
  animations/<id>/ animations tagged proprietary=true             (optional)
```

**You received a `<name>.theme.zip`?** Unzip it here, so that `themes/<name>/theme.yml`
exists. A deck uses it with `theme: <name>` in its front matter.

**To share a theme:** `presentation_vibe pack --theme <name>` writes
`target/<name>.theme.zip`.

Only `default/` is on GitHub. Everything else you put here stays on your machine: git ignores it,
or `presentation_vibe work --theme <name>` versions it on a private branch
([docs/WORKFLOW.md](../docs/WORKFLOW.md)).
How to create a theme: [docs/THEMES.md](../docs/THEMES.md).
