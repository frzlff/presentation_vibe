"""Recipes: how a derived asset (``<deck>/derived/<file>``) is made, usually from ``data/``.

``data/`` never reaches the remote, so decks reference the *derived* files, which are
committed. ``derived/manifest.yml`` records for each file its recipe, parameters, ``data/``
inputs and their hashes, so a missing or stale asset can be explained and re-made with
``presentation_vibe derive <deck> [file ...]``.
"""
