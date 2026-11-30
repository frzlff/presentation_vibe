"""Registries, layouts and entrance animations (no rendering)."""

from presentation_vibe.layouts.base import content_rect
from presentation_vibe.registry import ANIMATIONS, LAYOUTS, WIDGETS, summary
from presentation_vibe.theme import get_theme

from helpers import load_text


def test_registries_are_discovered_and_documented():
    assert {"bullets", "title", "two-column", "image-right", "formula-focus",
            "full-figure"} <= set(LAYOUTS.names())
    assert {"none", "fade", "rise", "write", "draw", "grow"} <= set(ANIMATIONS.names())
    assert "plot" in WIDGETS.names()
    for reg in (LAYOUTS, ANIMATIONS, WIDGETS):
        for name, cls in reg.items():
            assert summary(cls), f"{reg.kind} {name} has no docstring summary"


def test_every_layout_assigns_and_fits_in_content_area(tmp_path):
    deck, _ = load_text(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=bullets}
        Some text
        - a
        $$ x $$
        """)
    slide = deck.slides()[0]
    theme = get_theme("default")
    content = content_rect(theme)
    for name, cls in LAYOUTS.items():
        layout = cls()
        regions = layout.geometry(content, theme)
        assert set(regions) == set(layout.regions), name
        for r in regions.values():
            assert r.width > 0 and r.height > 0, name
            assert content.left - 1e-9 <= r.left and r.right <= content.right + 1e-9, name
            assert content.bottom - 1e-9 <= r.bottom and r.top <= content.top + 1e-9, name
        assigned = layout.assign(slide)
        assert set(assigned) <= set(layout.regions), name


def test_two_column_split_and_rule(tmp_path):
    deck, _ = load_text(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=two-column}
        left text
        |||
        right text
        """)
    layout = LAYOUTS["two-column"]()
    slide = deck.slides()[0]
    a = layout.assign(slide)
    assert [e.runs[0].text for e in a["left"]] == ["left text"]
    assert [e.runs[0].text for e in a["right"]] == ["right text"]
    assert layout.check(slide) == []
    slide.elements = [e for e in slide.elements if e.kind != "column_break"]
    assert "exactly one '|||'" in layout.check(slide)[0].message


def test_full_figure_needs_exactly_one_figure(tmp_path):
    deck, _ = load_text(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=full-figure}
        only text
        """)
    problems = LAYOUTS["full-figure"]().check(deck.slides()[0])
    assert "exactly one figure" in problems[0].message
