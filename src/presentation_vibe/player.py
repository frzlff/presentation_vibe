"""The manim-slides player with presentation_vibe's additions.

``presentation_vibe present`` starts manim-slides through this module
(``python -m presentation_vibe.player present ...``), which swaps the player window for
a subclass before manim-slides creates it:

* **Escape on the last slide closes the player** (in the main and the presenter window).
  Elsewhere Escape does nothing, so a stray key press cannot end a talk; Q still quits.

Everything else is manim-slides unchanged (Right/Left, Space, R, V, F, H, Q).
"""

from __future__ import annotations

import sys


def on_last_slide(player) -> bool:
    """True when the player shows the last slide of the last scene (the end of the deck)."""
    return (player.current_presentation_index == player.presentations_count - 1
            and player.current_slide_index == player.current_slides_count - 1)


def install() -> type:
    """Replace manim-slides' Player class (idempotent); returns the class now in use."""
    from manim_slides.present import player as mod
    from qtpy.QtCore import Qt

    if getattr(mod.Player, "_presentation_vibe", False):
        return mod.Player
    base = mod.Player

    class Player(base):  # noqa: D401 - same name, so manim-slides' messages read the same
        _presentation_vibe = True

        def keyPressEvent(self, event) -> None:  # noqa: N802 (Qt API)
            if event.key() == Qt.Key.Key_Escape:
                event.accept()
                if on_last_slide(self):
                    self.close()
                return
            base.keyPressEvent(self, event)

    mod.Player = Player
    return Player


def main(argv: list[str] | None = None) -> None:
    install()
    from manim_slides.__main__ import cli

    cli.main(args=list(sys.argv[1:] if argv is None else argv), prog_name="manim-slides")


if __name__ == "__main__":
    main()
