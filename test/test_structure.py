from helpers import codes, load_text


def test_deepest_level_is_slide_level(tmp_path):
    deck, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        # Part {bg=x.png opacity=0.3}
        The subtitle
        ## Chapter
        ### One {layout=bullets}
        - a
        ### Two {layout=bullets}
        - b
        ## Chapter 2
        ### Three {layout=bullets}
        - c
        """)
    assert not diags.errors, diags.format()
    assert deck.slide_level == 3
    kinds = [(i.kind, i.title, i.number) for i in deck.items]
    assert kinds == [("divider", "Part", 2), ("divider", "Chapter", 3), ("slide", "One", 4),
                     ("slide", "Two", 5), ("divider", "Chapter 2", 6), ("slide", "Three", 7)]
    part = deck.items[0]
    assert part.depth == 0 and part.subtitle == "The subtitle"
    assert part.background.src == "x.png" and part.background.opacity == 0.3
    assert deck.items[1].depth == 1 and deck.items[1].trail == ["Part"]
    assert deck.items[5].trail == ["Part", "Chapter 2"]


def test_single_level_deck_has_only_slides(tmp_path):
    deck, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        ## A {layout=bullets}
        - x
        ## B {layout=bullets}
        - y
        """)
    assert not diags.errors
    assert [i.kind for i in deck.items] == ["slide", "slide"]


def test_skipped_level(tmp_path):
    _, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        # Part
        ### Slide {layout=bullets}
        - x
        """)
    assert codes(diags) == ["skipped-level"]
    assert diags[0].line == 5


def test_stray_deep_heading_reports_the_culprit_not_a_flood(tmp_path):
    _, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        # Part
        ## A {layout=bullets}
        - x
        ## B {layout=bullets}
        - y
        ### oops
        - z
        """)
    assert "stray-deep-heading" in codes(diags)
    assert "content-under-divider" not in codes(diags)
    stray = [d for d in diags if d.code == "stray-deep-heading"][0]
    assert stray.line == 9


def test_content_under_divider(tmp_path):
    _, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        # Part
        Subtitle is fine.
        - but a list is not
        ## S1 {layout=bullets}
        - a
        ## S2 {layout=bullets}
        - b
        """)
    assert codes(diags) == ["content-under-divider"]
    assert diags[0].line == 6


def test_missing_layout_and_unknown_attribute(tmp_path):
    _, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        ## A
        - x {anm=fade}
        """)
    assert sorted(codes(diags)) == ["missing-layout", "unknown-attribute"]
    unknown = [d for d in diags if d.code == "unknown-attribute"][0]
    assert "did you mean 'anim'" in unknown.message and unknown.line == 5


def test_front_matter_errors(tmp_path):
    _, diags = load_text(tmp_path, """
        ---
        titel: T
        ---
        ## A {layout=bullets}
        - x
        """)
    msgs = [d.message for d in diags if d.code == "front-matter"]
    assert any("did you mean 'title'" in m for m in msgs)
    assert any("needs 'title:'" in m for m in msgs)


def test_horizontal_rule_and_animate_id(tmp_path):
    _, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        ## A {layout=bullets}
        ---
        ```animate
        something
        ```
        """)
    assert sorted(codes(diags)) == ["animate-id", "horizontal-rule"]


def test_slide_heading_anim_is_the_default_entrance(tmp_path):
    from presentation_vibe.validate import validate

    deck, diags = load_text(tmp_path, """
        ---
        title: T
        ---
        # S {layout=bullets anim=none}
        - a
        # R {layout=bullets anim=nope}
        - b
        """)
    assert not diags.errors, diags.format()
    assert deck.items[0].anim == "none" and deck.items[1].anim == "nope"
    assert "unknown-animation" in codes(validate(deck))
