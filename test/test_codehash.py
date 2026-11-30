"""Which code changes re-render slides."""

import shutil

from presentation_vibe.codehash import PACKAGE, code_hash, render_modules


def test_only_code_that_draws_is_covered():
    names = {p.relative_to(PACKAGE).as_posix() for p in render_modules()}
    assert {"builder.py", "elements.py", "typeset.py", "theme.py", "master.py", "canvas.py", "render.py",
            "layouts/bullets.py", "widgets/plot.py", "library/signals.py",
            "animations/entrances.py"} <= names
    assert not names & {"cli.py", "talks.py", "workbranch.py", "eligibility.py", "pack.py", "docs.py",
                        "validate.py", "slides_native.py", "slides_pptx.py", "player.py",
                        "lsp/server.py", "recipes/signals.py"}


def test_hash_follows_code_but_not_comments_docstrings_or_tools(tmp_path):
    pkg = tmp_path / PACKAGE.name
    shutil.copytree(PACKAGE, pkg, ignore=shutil.ignore_patterns("__pycache__"))
    before = code_hash(pkg)

    def edit(name, old, new):
        p = pkg / name
        text = p.read_text()
        assert old in text
        p.write_text(text.replace(old, new, 1))

    edit("cli.py", "def main()", "def other(): pass\n\n\ndef main()")
    edit("typeset.py", '"""Typesetting:', '"""Type setting:')
    edit("elements.py", "from __future__", "# a comment\nfrom __future__")
    assert code_hash(pkg) == before
    edit("elements.py", "MIN_FIGURE_SHARE = 0.3", "MIN_FIGURE_SHARE = 0.4")
    changed = code_hash(pkg)
    assert changed != before
    edit("layouts/bullets.py", "from ..registry", "EXTRA = 1\nfrom ..registry")
    assert code_hash(pkg) != changed
