"""Fast-tier validation: every error points at the right line and slide."""

from presentation_vibe.validate import check_file

from helpers import codes, write_deck


def check(tmp_path, text, **kw):
    return check_file(write_deck(tmp_path, text), **kw)


def test_clean_deck(tmp_path):
    (tmp_path / "deck").mkdir()
    (tmp_path / "deck" / "pic.png").write_bytes(b"x")
    _, diags = check(tmp_path, """
        ---
        title: T
        ---
        # Part {bg=pic.png opacity=0.2}
        ## S {layout=image-right}
        - a {anim=rise}
        ![p](pic.png){anim=fade}
        """)
    assert not diags, diags.format()


def test_vocabulary_errors_point_at_slides(tmp_path):
    _, diags = check(tmp_path, """
        ---
        title: T
        ---
        # Part
        ## First {layout=two-colum}
        - a
        ## Second {layout=two-column}
        - b {anim=wirte}
        ![x](missing.svg)
        |||
        ```plott
        a: 1
        ```
        """)
    by_code = {d.code: d for d in diags}
    assert set(codes(diags)) == {"unknown-layout", "unknown-animation", "missing-image",
                                 "unknown-block"}
    assert "did you mean 'two-column'" in by_code["unknown-layout"].message
    assert by_code["unknown-layout"].slide.title == "First"
    assert by_code["unknown-layout"].slide.trail == ("Part",)
    assert "did you mean 'write'" in by_code["unknown-animation"].message
    assert by_code["unknown-animation"].line == 8 and by_code["unknown-animation"].slide.number == 4
    assert by_code["missing-image"].line == 9
    assert "did you mean 'plot'" in by_code["unknown-block"].message


def test_raster_pictures_cannot_be_drawn(tmp_path):
    (tmp_path / "deck").mkdir()
    (tmp_path / "deck" / "pic.png").write_bytes(b"x")
    _, diags = check(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=full-figure}
        ![p](pic.png){anim=draw}
        """)
    assert codes(diags) == ["bad-attribute-value"]
    assert "SVG" in " ".join(diags[0].hints)


def test_widget_params_point_at_the_yaml_line(tmp_path):
    _, diags = check(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=full-figure}
        ```plot
        functions: ["sin(x)", "foo(x)"]
        x_rang: [0, 1]
        ```
        """)
    msgs = {d.message: d.line for d in diags}
    assert any("unknown parameter 'x_rang'" in m and "did you mean 'x_range'" in m and line == 7
               for m, line in msgs.items()), diags.format()


def test_widget_expression_check(tmp_path):
    _, diags = check(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=full-figure}
        ```plot
        functions: ["sin(x)", "__import__('os')"]
        ```
        """)
    assert codes(diags) == ["widget-params"] and diags[0].line == 6


def test_missing_animation_is_error_but_warning_in_draft(tmp_path):
    text = """
        ---
        title: T
        ---
        ## S {layout=full-figure}
        ```animate {id=a1}
        Something moves.
        ```
        """
    _, diags = check(tmp_path, text)
    assert codes(diags) == ["animate-missing"] and diags[0].severity == "error"
    assert "/animate deck a1" in " ".join(diags[0].hints)
    _, diags = check(tmp_path, text, draft=True)
    assert diags[0].severity == "warning"


def test_layout_rules(tmp_path):
    _, diags = check(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=formula-focus}
        just text
        """)
    assert codes(diags) == ["layout-rule"]
