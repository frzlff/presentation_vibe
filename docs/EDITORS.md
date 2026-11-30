# Editor support

All editors talk to the same language server, `presentation_vibe lsp` (stdio). It gives:

* **diagnostics** — the fast tier of `check` while typing (structure, vocabulary, files,
  derived assets, animation status); LaTeX and layout overflow after every save;
* **completion** — `layout=` / `anim=` / `mode=` values, attribute keys, block names after
  ```` ``` ```` (widgets insert their required parameters), widget parameters, file paths
  after `](` and `bg=`;
* **hover** — documentation of layouts, animations, widgets and parameters; on a heading:
  whether it is a slide or a divider in this file;
* **highlighting** — semantic tokens for attribute keys/values, block names, `. . .`, `|||`
  and `> Note:` lines.

The server command everywhere is

    conda run --no-capture-output -n presentation_vibe presentation_vibe lsp

## VS Code (built and tested)

    presentation_vibe editor vscode --install      # builds target/presentation-vibe.vsix

The extension (`editors/vscode/`) attaches to `**/decks/**/*.md`. Settings:
`presentationVibe.serverCommand`, `presentationVibe.deckGlob`. It enables semantic
highlighting for Markdown and maps the token types to common TextMate scopes, so any
theme colours them.

## Neovim ≥ 0.11 (config provided, untested)

Copy `editors/neovim/presentation_vibe.lua` to `~/.config/nvim/plugin/`. It attaches
only to files under `decks/`. Highlighting comes from semantic tokens (built in).

## Vim 9 (highlighting tested headless; LSP registration untested)

Install [yegappan/lsp](https://github.com/yegappan/lsp) (or vim-lsp, see the comment in
the file) and `source editors/vim/presentation_vibe.vim` from `~/.vimrc`. Vim LSP
plugins rarely apply semantic tokens, so the file also adds syntax highlighting for decks.

## PyCharm / other JetBrains IDEs (instructions, untested)

1. Install the free **LSP4IJ** plugin (Red Hat) from the marketplace.
2. *Settings → Languages & Frameworks → Language Servers → +*:
   * Name: `presentation_vibe`
   * Command: `conda run --no-capture-output -n presentation_vibe presentation_vibe lsp`
   * Mappings → File name patterns: `*.md` (language: Markdown)
3. Open a deck in `decks/`.

A native JetBrains plugin (Kotlin + Gradle) would only be needed for features LSP4IJ does
not forward; nothing in the server requires it.
