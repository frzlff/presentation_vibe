"""Builder: layout fitting without rendering, stable cache keys, and one real render."""

import json
import shutil

import pytest

from presentation_vibe.builder import entry_order, measure_deck, plan
from presentation_vibe.paths import deck_target
from presentation_vibe.structure import load

from helpers import load_text, write_deck

DECK = """
    ---
    title: Smoke
    ---
    # Part
    ## Text {layout=bullets}
    A paragraph with $x^2$ inline.
    - one
    . . .
    - two {anim=rise}
    ## Formula {layout=formula-focus}
    ```math
    a = b + c
    a - b = c
    ```
    """


def test_overflow_is_reported_at_the_slide(tmp_path):
    text = "---\ntitle: T\n---\n## Crowded {layout=bullets}\n" + "".join(
        f"- item number {i} with some words to make it long enough\n" for i in range(30))
    deck, _, _ = load(write_deck(tmp_path, text, "crowded"))
    diags = measure_deck(deck)
    assert [d.code for d in diags] == ["overflow"]
    assert "taller than its region" in diags[0].message and diags[0].line == 5


def test_scene_names_are_stable_and_content_addressed(tmp_path):
    deck, _, _ = load(write_deck(tmp_path, DECK, "stable"))
    a = [n for n, _ in plan(deck, "l", False)]
    assert a == [n for n, _ in plan(deck, "l", False)]
    assert len(set(a)) == len(a) == 5  # title, divider, two slides, end
    deck2, _, _ = load(write_deck(tmp_path, DECK.replace("- one", "- uno"), "stable"))
    b = [n for n, _ in plan(deck2, "l", False)]
    assert a[0] == b[0] and a[1] == b[1] and a[3] == b[3] and a[4] == b[4] and a[2] != b[2]


def test_end_slide_comes_last_and_follows_the_front_matter(tmp_path):
    from presentation_vibe.builder import END_KEY, TITLE_KEY, describe

    deck, _, _ = load(write_deck(tmp_path, DECK, "ends"))
    items = [item for _, item in plan(deck, "l", False)]
    assert items[0] == TITLE_KEY and items[-1] == END_KEY and describe(END_KEY) == "end slide"
    def variant(extra, name):
        return load(write_deck(tmp_path, DECK.replace("title: Smoke", f"title: Smoke\n    {extra}"),
                               name))[0]

    off = variant("end_slide: false", "ends_off")
    assert END_KEY not in [item for _, item in plan(off, "l", False)]
    text = variant("end_title: Fragen?", "ends_text")
    assert plan(text, "l", False)[-1][0] != plan(deck, "l", False)[-1][0]  # text change = new scene


@pytest.mark.render
def test_render_smoke(tmp_path):
    from presentation_vibe.render import build

    path = write_deck(tmp_path, DECK, "pv_smoke_test")
    target = deck_target(path)
    shutil.rmtree(target, ignore_errors=True)
    try:
        result = build(path, quality="l", log=lambda *a: None)
        assert len(result.rendered) == 5  # incl. the end slide
        slides = json.loads((target / "slides" / f"{result.scenes[2]}.json").read_text())["slides"]
        assert len(slides) == 2  # the pause splits the bullets slide in two
        again = build(path, quality="l", log=lambda *a: None)
        assert again.rendered == [] and len(again.reused) == 5
        # a stale scene of another quality survives a build; a stale one of this quality goes
        index = json.loads((target / "scenes.idx.json").read_text())
        assert set(index.values()) == {"l"} and set(index) == set(result.scenes)
        for stale, kind in (("S_otherquality", "h"), ("S_samequality", "l")):
            (target / "slides" / f"{stale}.json").write_text("{}")
            index[stale] = kind
        (target / "scenes.idx.json").write_text(json.dumps(index))
        build(path, quality="l", log=lambda *a: None)
        assert (target / "slides" / "S_otherquality.json").exists()
        assert not (target / "slides" / "S_samequality.json").exists()
    finally:
        shutil.rmtree(target, ignore_errors=True)


@pytest.mark.render
def test_audio_reaches_the_slide_segments(tmp_path):
    """manim-slides drops audio from segments; render.mux_audio must put it back."""
    import numpy as np

    from presentation_vibe.recipes.signals import write_wav
    from presentation_vibe.render import _ffprobe, build

    path = write_deck(tmp_path, """
        ---
        title: Audio
        title_slide: false
        ---
        ## Listen {layout=bullets}
        ![tone](tone.wav)
        - a short tone plays
        - while this slide keeps animating {anim=write}
        - longer than the sound lasts {anim=write}
        . . .
        - and continues {anim=rise}
        """, "pv_audio_test")
    # 0.3 s of sound, shorter than the first segment: the video must not be cut to it
    write_wav(path.parent / "tone.wav", 22050, 0.3 * np.sin(np.linspace(0, 300, int(22050 * 0.3))))
    target = deck_target(path)
    shutil.rmtree(target, ignore_errors=True)
    try:
        result = build(path, quality="l", log=lambda *a: None)
        cfg = json.loads((target / "slides" / f"{result.scenes[0]}.json").read_text())
        first = target / cfg["slides"][0]["file"]
        assert "audio" in _ffprobe(["-show_entries", "stream=codec_type", "-of", "csv=p=0",
                                    str(first)])
        video_s = float(_ffprobe(["-select_streams", "v", "-show_entries", "stream=duration",
                                  "-of", "csv=p=0", str(first)]))
        name = result.scenes[0]  # the slide with the sound (the end slide follows it)
        full = next((target / "media" / name).glob(f"videos/scenes/*/{name}.mp4"))
        total = float(_ffprobe(["-show_entries", "format=duration", "-of", "csv=p=0", str(full)]))
        assert video_s > 1.5, "segment was cut to the length of the sound"
        assert video_s < total
    finally:
        shutil.rmtree(target, ignore_errors=True)


def test_second_build_of_a_deck_waits_for_the_first(tmp_path):
    import threading

    from presentation_vibe.render import build_lock

    events, logs = [], []
    first_in = threading.Event()
    release = threading.Event()

    def first():
        with build_lock(tmp_path, "quality h"):
            events.append("first in")
            first_in.set()
            release.wait(5)
            events.append("first out")

    t = threading.Thread(target=first)
    t.start()
    first_in.wait(5)

    def second():
        with build_lock(tmp_path, "quality l", log=logs.append):
            events.append("second in")

    t2 = threading.Thread(target=second)
    t2.start()
    t2.join(0.3)
    assert events == ["first in"] and logs and "quality h" in logs[0]
    release.set()
    t.join(5)
    t2.join(5)
    assert events == ["first in", "first out", "second in"]


def test_odp_export_without_libreoffice_says_what_to_install(tmp_path, monkeypatch):
    from presentation_vibe import render

    monkeypatch.setattr(render, "built_scenes", lambda deck: (tmp_path, ["S_x"]))
    monkeypatch.setattr(render, "soffice", lambda: None)
    with pytest.raises(FileNotFoundError, match="LibreOffice"):
        render.export(tmp_path / "deck.md", "odp")


def test_scene_names_follow_the_pinned_code_hash(tmp_path):
    """A build pins the code hash in scenes.py: editing code mid-build must not rename scenes."""
    from presentation_vibe.builder import scene_classes

    path = write_deck(tmp_path, DECK, "pinned")
    deck, _, _ = load(path)
    pinned = [n for n, _ in plan(deck, "l", False, pkg="abc")]
    assert pinned != [n for n, _ in plan(deck, "l", False)]
    assert list(scene_classes(str(path), "l", False, module="m", pkg="abc")) == pinned


def test_picture_credit_sits_centred_under_the_picture(tmp_path):
    from presentation_vibe.elements import BuildCtx, place_slide
    from presentation_vibe.registry import LAYOUTS
    from presentation_vibe.theme import get_theme

    path = write_deck(tmp_path, """
        ---
        title: T
        ---
        ## Pic {layout=full-figure}
        ![x](p.svg){credit="Photo: J. Doe, CC BY 4.0"}
        """, "pic")
    (path.parent / "p.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" '
                                       'height="20"><rect width="40" height="20"/></svg>')
    deck, diags, _ = load(path)
    assert not diags.errors
    assert deck.slides()[0].elements[0].credit == "Photo: J. Doe, CC BY 4.0"
    s = deck.slides()[0]
    placement = place_slide(s, LAYOUTS[s.layout](), BuildCtx(deck, get_theme(deck.meta.theme)))
    assert not placement.problems
    p = placement.by_element[id(s.elements[0])]
    assert p.credit is not None
    assert p.credit.get_top()[1] <= p.mob.get_bottom()[1]
    assert abs(p.credit.get_center()[0] - p.mob.get_center()[0]) < 1e-6


def _figure_deck(tmp_path, caption, name):
    path = write_deck(tmp_path, f"""
        ---
        title: T
        ---
        ## Pic {{layout=full-figure}}
        ![x](p.svg)

        {caption}
        """, name)
    (path.parent / "p.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="40" '
                                       'height="20"><rect width="40" height="20"/></svg>')
    return load(path)[0]


def test_dynamic_layout_gives_a_long_caption_room_from_the_figure(tmp_path):
    from presentation_vibe.elements import BuildCtx, _place, place_slide
    from presentation_vibe.registry import LAYOUTS
    from presentation_vibe.theme import get_theme

    deck = _figure_deck(tmp_path, "A caption with many words in it. " * 6, "dyn")
    s = deck.slides()[0]
    layout, ctx = LAYOUTS[s.layout](), BuildCtx(deck, get_theme(deck.meta.theme))
    assert _place(s, layout, ctx, 0.0).problems  # does not fit the default 14 % caption region
    grown = place_slide(s, layout, ctx)
    assert not grown.problems
    default_fig = _place(deck.slides()[0], layout, ctx, 0.0).by_element[id(s.elements[0])].mob
    assert grown.by_element[id(s.elements[0])].mob.height < default_fig.height  # figure gave way


def test_dynamic_layout_still_reports_hopeless_overflow(tmp_path):
    from presentation_vibe.elements import BuildCtx, place_slide
    from presentation_vibe.registry import LAYOUTS
    from presentation_vibe.theme import get_theme

    deck = _figure_deck(tmp_path, "A caption with many words in it. " * 40, "hopeless")
    s = deck.slides()[0]
    placement = place_slide(s, LAYOUTS[s.layout](), BuildCtx(deck, get_theme(deck.meta.theme)))
    assert placement.problems and "taller than its region" in placement.problems[0][0]


def test_vignette_mask_fades_the_edges_and_keeps_the_centre():
    from presentation_vibe.elements import vignette_mask

    m = vignette_mask(100, 200, 0.25)
    assert m.shape == (100, 200)
    assert m[50, 100] == 1.0 and m[0, 100] < 0.05 and m[50, 0] < 0.05
    assert (m >= 0).all() and (m <= 1).all()


def test_vignetted_picture_reaches_under_the_text_in_image_right(tmp_path):
    from PIL import Image

    from presentation_vibe.elements import BuildCtx, place_slide
    from presentation_vibe.registry import LAYOUTS
    from presentation_vibe.theme import get_theme

    def figure_left(attrs, name):
        path = write_deck(tmp_path, f"""
            ---
            title: T
            ---
            ## Ear {{layout=image-right}}
            - some text

            ![x](p.png){{{attrs}}}
            """, name)
        Image.new("RGB", (40, 30), "white").save(path.parent / "p.png")
        deck, diags, _ = load(path)
        assert not diags.errors
        s = deck.slides()[0]
        p = place_slide(s, LAYOUTS[s.layout](), BuildCtx(deck, get_theme(deck.meta.theme)))
        assert not p.problems
        return p.by_element[id(s.elements[-1])].mob.get_left()[0]

    assert figure_left("vignette=0.25", "vig") < figure_left("anim=none", "plain")


def test_anim_none_puts_text_before_the_animation_of_its_click(tmp_path):
    deck, _ = load_text(tmp_path, """
        # S {layout=full-figure anim=none}
        ```plot
        functions: [x]
        ```
        Caption under the plot.
        . . .
        Second click. {anim=rise}

        Plain after the click.
        """)
    kinds = [(e.kind, getattr(e, "anim", None)) for e in entry_order(deck.items[0])]
    assert kinds == [("text", None), ("widget", None), ("pause", None),
                     ("text", None), ("text", "rise")]


@pytest.mark.parametrize("title", ["Short", "A Rather Long Title That Wraps to Several Lines on the Slide"])
def test_title_slide_byline_clears_the_wordmark(tmp_path, title):
    from presentation_vibe.master import SlideMaster
    from presentation_vibe.theme import get_theme

    text = (f"---\ntitle: {title}\nsubtitle: A subtitle of ordinary length\n"
            "author: A. Author et al.\ndate: 2027\n---\n## One {layout=bullets}\n- x\n")
    deck, _, _ = load(write_deck(tmp_path, text, "titled"))
    mark, group, wordmark = SlideMaster(
        deck, get_theme().model_copy(update={"wordmark": "Example University"})).title_layout()
    assert group.get_bottom()[1] > wordmark.get_top()[1] + 0.3
    if title == "Short":  # a short title keeps its place next to the mark
        assert abs(mark.get_center()[1] - 0.9) < 1e-6


def test_svg_opacity_does_not_fill_outlines(tmp_path):
    from presentation_vibe.elements import picture

    p = tmp_path / "o.svg"
    p.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" fill="none" stroke="#fff">'
                 '<path d="M0 0 L5 9 L10 0"/></svg>')
    m = picture(p, 0.2).family_members_with_points()[0]
    assert m.get_fill_opacity() == 0 and abs(m.get_stroke_opacity() - 0.2) < 1e-6
