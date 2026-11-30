"""The player wrapper: Escape closes the player only on the last slide."""

from types import SimpleNamespace

import pytest

from presentation_vibe.player import on_last_slide


def test_on_last_slide():
    p = SimpleNamespace(current_presentation_index=2, presentations_count=3,
                        current_slide_index=1, current_slides_count=2)
    assert on_last_slide(p)
    p.current_slide_index = 0
    assert not on_last_slide(p)
    p.current_slide_index, p.current_presentation_index = 1, 1
    assert not on_last_slide(p)  # last click of a scene, but not of the deck


def test_escape_closes_only_on_the_last_slide(monkeypatch):
    pytest.importorskip("qtpy.QtMultimedia")
    from qtpy.QtCore import QEvent, Qt
    from qtpy.QtGui import QKeyEvent

    from presentation_vibe import player as vp

    cls = vp.install()
    assert vp.install() is cls and cls._presentation_vibe  # idempotent
    closed, forwarded = [], []
    monkeypatch.setattr(cls.__mro__[1], "keyPressEvent", lambda self, e: forwarded.append(e.key()))
    fake = SimpleNamespace(current_presentation_index=0, presentations_count=2,
                           current_slide_index=0, current_slides_count=1,
                           close=lambda: closed.append(True))

    def press(key):
        cls.keyPressEvent(fake, QKeyEvent(QEvent.Type.KeyPress, key, Qt.KeyboardModifier.NoModifier))

    press(Qt.Key.Key_Escape)
    assert closed == [] and forwarded == []          # not the last slide: swallowed
    fake.current_presentation_index = 1
    press(Qt.Key.Key_Escape)
    assert closed == [True]                          # last slide: the player closes
    press(Qt.Key.Key_Right)
    assert forwarded == [Qt.Key.Key_Right]           # other keys: manim-slides as before
