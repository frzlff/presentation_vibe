from pathlib import Path

from presentation_vibe.inline import parse_inline
from presentation_vibe.parser import parse, split_attrs


def blocks(text: str):
    return parse(text, Path("x.md")).blocks


def test_split_attrs_keeps_latex_braces():
    text, attrs = split_attrs(r"\frac{a}{b}", 1)
    assert text == r"\frac{a}{b}" and not attrs
    text, attrs = split_attrs('Title {layout=bullets bg="a b.png"}', 3, 5)
    assert text == "Title"
    assert attrs.values == {"layout": "bullets", "bg": "a b.png"}
    assert (attrs.line, attrs.col) == (3, 11)


def test_front_matter_and_block_kinds():
    src = """---
title: T
---
# H {bg=x.png}
para line one
line two {anim=fade}

- a
  - b {anim=write}
. . .
|||
$$ x^2 $$ {anim=write}
$$
a = b
$$
```wave {}
c: 1
```
![alt](pic.svg){width=0.5}
> Note: hello
> world
> just a quote
---
| a | b |
"""
    p = parse(src, Path("x.md"))
    assert p.meta == {"title": "T"}
    kinds = [b.kind for b in p.blocks]
    assert kinds == ["heading", "paragraph", "list", "pause", "column_break", "math", "math",
                     "fence", "image", "notes", "hr", "table"]
    para = p.blocks[1]
    assert para.text == "para line one line two" and para.attrs.values == {"anim": "fade"}
    lst = p.blocks[2]
    assert [(i.text, i.level, i.line) for i in lst.items] == [("a", 0, 8), ("b", 1, 9)]
    assert lst.items[1].attrs.values == {"anim": "write"}
    assert p.blocks[5].text == "x^2" and p.blocks[5].attrs.values == {"anim": "write"}
    assert p.blocks[6].text == "a = b" and (p.blocks[6].line, p.blocks[6].end_line) == (13, 15)
    fence = p.blocks[7]
    assert fence.name == "wave" and fence.body == ["c: 1"] and fence.body_line == 17
    img = p.blocks[8]
    assert (img.src, img.alt, img.attrs.values) == ("pic.svg", "alt", {"width": "0.5"})
    # a blockquote starting with "Note:" is notes; the whole quote is merged
    assert p.blocks[9].text == "hello world just a quote"


def test_unclosed_fence_is_reported():
    p = parse("# A\n```math\nx\n", Path("x.md"))
    assert [d.code for d in p.diagnostics] == ["unclosed-block"]


def test_html_comments_are_skipped():
    assert [b.kind for b in blocks("<!-- hidden\nstill -->\n# A\n")] == ["heading"]


def test_inline_runs():
    runs = parse_inline("plain **bold** *it* `code` $x^2$")
    assert [(r.text, r.bold, r.italic, r.code, r.math) for r in runs] == [
        ("plain ", False, False, False, False),
        ("bold", True, False, False, False),
        (" ", False, False, False, False),
        ("it", False, True, False, False),
        (" ", False, False, False, False),
        ("code", False, False, True, False),
        (" ", False, False, False, False),
        ("x^2", False, False, False, True),
    ]
