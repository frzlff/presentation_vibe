"""Entrance animations: how an element appears (``{anim=...}``).

An entrance is a class with ``name``, a docstring, the element kinds it applies to and
``make(mobject, theme) -> manim Animation | None`` (None = appear without animation).
Explaining animations (highlighting terms, morphing, etc.) live in ``library/`` and are
used by widgets and described animations, not by ``anim=``.
"""
