"""Language server for deck files (stdio). Start with ``presentation_vibe lsp``.

* diagnostics: the fast tier of ``check`` on every change, the full tier (LaTeX, layout
  overflow) after every save;
* completion: layouts, animations, attribute keys, block names (widgets with their
  required parameters), widget parameters, file paths;
* hover: documentation of layouts, animations, widgets and parameters, and whether a
  heading is a slide or a divider;
* semantic tokens: highlighting for attributes, block names, pauses and notes.
"""

from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from lsprotocol import types as t
from pygls.lsp.server import LanguageServer
from pygls.uris import to_fs_path

from .. import __version__
from ..diagnostics import Diagnostic
from . import analysis

log = logging.getLogger(__name__)
server = LanguageServer("presentation_vibe", __version__)

_SEVERITY = {"error": t.DiagnosticSeverity.Error, "warning": t.DiagnosticSeverity.Warning,
             "info": t.DiagnosticSeverity.Information}
_KIND = {"value": t.CompletionItemKind.Value, "keyword": t.CompletionItemKind.Keyword,
         "property": t.CompletionItemKind.Property, "file": t.CompletionItemKind.File,
         "snippet": t.CompletionItemKind.Snippet}


def to_lsp(d: Diagnostic, lines: list[str]) -> t.Diagnostic:
    line = max(d.line - 1, 0)
    text = lines[line] if line < len(lines) else ""
    start = max(d.col - 1, 0) if d.col > 1 else len(text) - len(text.lstrip())
    message = d.message + "".join(f"\n{h}" for h in d.hints)
    if d.slide:
        message += f"\n({d.slide})"
    return t.Diagnostic(range=t.Range(t.Position(line, start), t.Position(line, max(len(text), start + 1))),
                        message=message, severity=_SEVERITY[d.severity], code=d.code,
                        source="presentation_vibe")


def _publish(ls: LanguageServer, uri: str, full: bool) -> None:
    doc = ls.workspace.get_text_document(uri)
    path = Path(to_fs_path(uri))
    try:
        diags = analysis.diagnostics(path, doc.source, full=full)
    except Exception as err:  # noqa: BLE001 - never crash the editor session
        log.exception("analysis failed")
        diags = [Diagnostic("render", f"presentation_vibe internal error: {err}", path, 1)]
    lines = doc.source.splitlines()
    ls.text_document_publish_diagnostics(t.PublishDiagnosticsParams(
        uri=uri, version=doc.version, diagnostics=[to_lsp(d, lines) for d in diags]))


@server.feature(t.TEXT_DOCUMENT_DID_OPEN)
def did_open(ls: LanguageServer, params: t.DidOpenTextDocumentParams) -> None:
    _publish(ls, params.text_document.uri, full=False)


@server.feature(t.TEXT_DOCUMENT_DID_CHANGE)
def did_change(ls: LanguageServer, params: t.DidChangeTextDocumentParams) -> None:
    _publish(ls, params.text_document.uri, full=False)


@server.feature(t.TEXT_DOCUMENT_DID_SAVE)
async def did_save(ls: LanguageServer, params: t.DidSaveTextDocumentParams) -> None:
    await asyncio.get_running_loop().run_in_executor(None, _publish, ls,
                                                     params.text_document.uri, True)


@server.feature(t.TEXT_DOCUMENT_COMPLETION,
                t.CompletionOptions(trigger_characters=["=", "{", " ", "`", "(", "/"]))
def completion(ls: LanguageServer, params: t.CompletionParams) -> t.CompletionList:
    doc = ls.workspace.get_text_document(params.text_document.uri)
    deck_dir = Path(to_fs_path(params.text_document.uri)).parent
    items = analysis.completions(doc.source, params.position.line, params.position.character,
                                 deck_dir)
    return t.CompletionList(is_incomplete=False, items=[
        t.CompletionItem(label=i.label, detail=i.detail, kind=_KIND[i.kind],
                         insert_text=i.insert or i.label,
                         documentation=t.MarkupContent(t.MarkupKind.Markdown, i.documentation)
                         if i.documentation else None)
        for i in items])


@server.feature(t.TEXT_DOCUMENT_HOVER)
def hover(ls: LanguageServer, params: t.HoverParams) -> t.Hover | None:
    doc = ls.workspace.get_text_document(params.text_document.uri)
    md = analysis.hover(doc.source, params.position.line, params.position.character)
    return t.Hover(contents=t.MarkupContent(t.MarkupKind.Markdown, md)) if md else None


@server.feature(t.TEXT_DOCUMENT_SEMANTIC_TOKENS_FULL,
                t.SemanticTokensLegend(token_types=analysis.TOKEN_TYPES, token_modifiers=[]))
def semantic_tokens(ls: LanguageServer, params: t.SemanticTokensParams) -> t.SemanticTokens:
    doc = ls.workspace.get_text_document(params.text_document.uri)
    return t.SemanticTokens(data=analysis.semantic_tokens(doc.source))


def serve() -> None:
    logging.basicConfig(level=logging.WARNING)
    server.start_io()
