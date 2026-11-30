"""Language server: the analysis functions, and the real server over stdio."""

import json
import subprocess
import sys
import textwrap

from presentation_vibe.lsp import analysis

from helpers import write_deck

DECK = textwrap.dedent("""\
    ---
    title: T
    ---
    # Part
    ## Slide {layout=bullets}
    - item {anim=fade}
    . . .
    ```plot
    functions: ["sin(x)"]
    ```
    > Note: hello
    """)


def labels(items):
    return {i.label for i in items}


def test_completion_contexts(tmp_path):
    assert {"bullets", "two-column"} <= labels(analysis.completions("## A {layout=", 0, 13))
    assert labels(analysis.completions("## A {layout=two", 0, 16)) == {"two-column"}
    assert "rise" in labels(analysis.completions("- x {anim=", 0, 10))
    assert "layout" in labels(analysis.completions("## A {", 0, 6))
    assert "anim" in labels(analysis.completions("- x {", 0, 5))
    fences = labels(analysis.completions("```", 0, 3))
    assert {"math", "animate", "plot"} <= fences
    text = "```plot\nfunctions: [x]\n\n```"
    params = labels(analysis.completions(text, 2, 0))
    assert "x_range" in params and "functions" not in params  # already used
    (tmp_path / "images").mkdir()
    (tmp_path / "images" / "a.png").write_bytes(b"")
    assert labels(analysis.completions("![x](", 0, 5, tmp_path)) == {"images/a.png"}


def test_hover():
    lines = DECK.splitlines()
    assert "Title and one column" in analysis.hover(DECK, 4, lines[4].index("bullets") + 2)
    assert "Divider" in analysis.hover(DECK, 3, 0)
    assert "Slide" in analysis.hover(DECK, 4, 0)
    assert "Beats" in analysis.hover(DECK, 7, 4)
    assert "numpy expressions" in analysis.hover(DECK, 8, 2)


def test_semantic_tokens_decode():
    data = analysis.semantic_tokens(DECK)
    assert len(data) % 5 == 0
    line = col = 0
    decoded = []
    for k in range(0, len(data), 5):
        dl, dc, length, typ, _ = data[k:k + 5]
        line += dl
        col = col + dc if dl == 0 else dc
        decoded.append((line, DECK.splitlines()[line][col:col + length],
                        analysis.TOKEN_TYPES[typ]))
    assert (4, "layout", "property") in decoded and (4, "bullets", "enumMember") in decoded
    assert (6, ". . .", "macro") in decoded and (7, "plot", "keyword") in decoded
    assert (8, "functions", "property") in decoded and decoded[-1][2] == "comment"


def _frame(msg: dict) -> bytes:
    body = json.dumps(msg).encode()
    return f"Content-Length: {len(body)}\r\n\r\n".encode() + body


def _read(stream) -> dict:
    length = 0
    while True:
        line = stream.readline().decode().strip()
        if not line:
            break
        if line.lower().startswith("content-length"):
            length = int(line.split(":")[1])
    return json.loads(stream.read(length))


def test_server_publishes_diagnostics_over_stdio(tmp_path):
    path = write_deck(tmp_path, "---\ntitle: T\n---\n## A {layout=bulets}\n- x\n")
    uri = path.as_uri()
    proc = subprocess.Popen([sys.executable, "-m", "presentation_vibe.cli", "lsp"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        proc.stdin.write(_frame({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                                 "params": {"processId": None, "rootUri": None, "capabilities": {}}}))
        proc.stdin.flush()
        init = _read(proc.stdout)
        caps = init["result"]["capabilities"]
        assert caps["completionProvider"] and caps["hoverProvider"] and caps["semanticTokensProvider"]
        proc.stdin.write(_frame({"jsonrpc": "2.0", "method": "initialized", "params": {}}))
        proc.stdin.write(_frame({"jsonrpc": "2.0", "method": "textDocument/didOpen", "params": {
            "textDocument": {"uri": uri, "languageId": "markdown", "version": 1,
                             "text": path.read_text()}}}))
        proc.stdin.flush()
        while True:
            msg = _read(proc.stdout)
            if msg.get("method") == "textDocument/publishDiagnostics":
                break
        [d] = msg["params"]["diagnostics"]
        assert d["code"] == "unknown-layout" and d["range"]["start"]["line"] == 3
        assert "did you mean 'bullets'" in d["message"]
        proc.stdin.write(_frame({"jsonrpc": "2.0", "id": 2, "method": "shutdown"}))
        proc.stdin.write(_frame({"jsonrpc": "2.0", "method": "exit"}))
        proc.stdin.flush()
        proc.wait(timeout=20)
    finally:
        proc.kill()
