"""Safe evaluation of small numpy expressions written in decks (``sin(2*pi*x)``).

Besides numpy's elementary functions: ``rect(x)`` (unit box, width 1), ``tri(x)`` (unit
triangle, width 2) and ``step(x)`` (Heaviside, 1 from 0 on).
"""

from __future__ import annotations

import ast

import numpy as np

_FUNCS = {n: getattr(np, n) for n in (
    "sin", "cos", "tan", "arcsin", "arccos", "arctan", "sinh", "cosh", "tanh", "exp", "log",
    "log10", "sqrt", "abs", "sign", "heaviside", "maximum", "minimum", "where", "sinc")}
_FUNCS |= {
    "rect": lambda x: (np.abs(x) <= 0.5).astype(float),     # unit box, width 1
    "tri": lambda x: np.maximum(1 - np.abs(x), 0.0),        # unit triangle, width 2
    "step": lambda x: np.heaviside(x, 1.0),                  # 0 before 0, 1 from 0 on
}
_CONSTS = {"pi": np.pi, "e": np.e}
_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load,
            ast.Constant, ast.Compare, ast.operator, ast.unaryop, ast.cmpop)


def check_expr(src: str, variables: tuple[str, ...] = ("x",)) -> str | None:
    """Return an error message if ``src`` is not an allowed expression, else None."""
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:
        return f"syntax error in '{src}': {e.msg}"
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            return f"'{src}': {type(node).__name__} is not allowed in expressions"
        if isinstance(node, ast.Name) and node.id not in _FUNCS | _CONSTS and node.id not in variables:
            return (f"'{src}': unknown name '{node.id}' (allowed: {', '.join(variables)}, "
                    f"{', '.join(sorted(_CONSTS))}, {', '.join(sorted(_FUNCS))})")
    return None


def evaluate(src: str, **variables):
    """Evaluate an expression checked by :func:`check_expr` on numpy arrays."""
    err = check_expr(src, tuple(variables))
    if err:
        raise ValueError(err)
    ns = {**_FUNCS, **_CONSTS, **variables}
    return eval(compile(ast.parse(src, mode="eval"), "<expr>", "eval"), {"__builtins__": {}}, ns)
