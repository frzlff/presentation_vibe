# presentation_vibe for VS Code

Starts the presentation_vibe language server for decks (`decks/**/*.md`):
diagnostics while typing (LaTeX and layout checks on save), completion of layouts,
animations, widgets and their parameters, hover documentation and highlighting.

Build and install from the repository root:

    conda run -n presentation_vibe presentation_vibe editor vscode --install

The server command is configurable (`presentationVibe.serverCommand`).
