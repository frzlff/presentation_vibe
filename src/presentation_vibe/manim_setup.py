"""Point manim's in-process caches at target/ (never ./media in the working directory).

Imported by every module that creates manim objects. Renders started by
:mod:`presentation_vibe.render` pass their own ``--media_dir`` and are not affected.
"""

from manim import config

from .paths import TARGET

if config.media_dir in ("./media", "media"):
    config.media_dir = str(TARGET / "media")
