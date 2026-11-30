// VS Code client for the presentation_vibe language server (`presentation_vibe lsp`).
// All intelligence lives in the Python server; this file only starts it for deck files.
const vscode = require("vscode");
const { LanguageClient } = require("vscode-languageclient/node");

let client;

function activate(context) {
  const cfg = vscode.workspace.getConfiguration("presentationVibe");
  const [command, ...args] = cfg.get("serverCommand");
  const serverOptions = { command, args, options: { cwd: workspaceRoot() } };
  const clientOptions = {
    documentSelector: [{ scheme: "file", language: "markdown", pattern: cfg.get("deckGlob") }],
    outputChannelName: "presentation_vibe",
  };
  client = new LanguageClient("presentationVibe", "presentation_vibe", serverOptions, clientOptions);
  client.start();
  context.subscriptions.push({ dispose: () => client && client.stop() });
}

function workspaceRoot() {
  const folders = vscode.workspace.workspaceFolders;
  return folders && folders.length ? folders[0].uri.fsPath : undefined;
}

function deactivate() {
  return client ? client.stop() : undefined;
}

module.exports = { activate, deactivate };
