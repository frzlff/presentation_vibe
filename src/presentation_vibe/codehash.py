"""Hash of the code that decides what a slide looks like.

Part of every slide's cache key: if it changes, all slides of all decks render again. It
therefore covers only the modules that the builder, layouts, entrances, widgets and the library
import (directly or through each other), and of those only the code: comments, docstrings and
formatting do not count. Commands, checks, exports, packing and git tools never re-render a slide.
"""

from __future__ import annotations

import ast
import hashlib
from pathlib import Path

PACKAGE = Path(__file__).parent
#: components are found by name, and scenes import the library: start from all of them
START_FOLDERS = ("layouts", "animations", "widgets", "library")
#: hashed, but not followed: it also imports checks, progress and exports
ALSO = ("render.py",)


def _imports(path: Path, package: Path) -> set[Path]:
    """Files of the package that ``path`` imports, anywhere in the file."""
    found = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names = [a.name for a in node.names] if isinstance(node, (ast.Import, ast.ImportFrom)) else []
        if isinstance(node, ast.ImportFrom) and node.level:
            base = path.parents[node.level - 1].joinpath(*(node.module or "").split("."))
            targets = [base, *(base / n for n in names)]
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == package.name:
            base = package.parent.joinpath(*node.module.split("."))
            targets = [base, *(base / n for n in names)]
        elif isinstance(node, ast.Import):
            targets = [package.parent.joinpath(*n.split(".")) for n in names
                       if n.split(".")[0] == package.name]
        else:
            continue
        for t in targets:
            found |= {p for p in (t.with_suffix(".py"), t / "__init__.py") if p.is_file()}
    return found


def render_modules(package: Path = PACKAGE) -> list[Path]:
    """The files whose code affects rendered slides."""
    seen: set[Path] = set()
    todo = [package / "builder.py", *(p for d in START_FOLDERS for p in (package / d).rglob("*.py"))]
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo += _imports(p, package)
    return sorted(seen | {package / a for a in ALSO})


def _code(path: Path) -> str:
    """The file's syntax tree without docstrings."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) \
                and ast.get_docstring(node, clean=False) is not None:
            node.body = node.body[1:]
    return ast.dump(tree)


def code_hash(package: Path = PACKAGE) -> str:
    h = hashlib.sha256()
    for p in render_modules(package):
        h.update(f"{p.relative_to(package).as_posix()}\n{_code(p)}\n".encode())
    return h.hexdigest()
