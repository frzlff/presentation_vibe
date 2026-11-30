"""Described animations: status from the cache, stamping, loading."""

from presentation_vibe import described
from presentation_vibe.validate import check_file

from helpers import codes, load_text, write_deck

DECK = """
    ---
    title: T
    ---
    ## S {layout=full-figure}
    ```animate {id=demo}
    Draw a circle, then fade it out.
    ```
    """


def test_status_lifecycle(tmp_path):
    deck, diags = load_text(tmp_path, DECK)
    assert not diags.errors
    [st] = described.status(deck)
    assert st.state == "missing"

    d = described.anim_dir(deck, "demo")
    d.mkdir(parents=True)
    (d / "scene.py").write_text("def animate(canvas):\n    pass\n")
    (d / "spec.yml").write_text("interpretation: [circle, fade]\n")
    assert described.status(deck)[0].state == "stale"  # no hash yet

    described.stamp(deck, "demo")
    assert described.status(deck)[0].state == "up-to-date"
    spec = described.read_spec(d)
    assert spec["interpretation"] == ["circle", "fade"]  # kept
    assert list(spec)[:3] == ["id", "description", "description_sha256"]

    # re-wrapping the text is not a change, editing it is
    rewrapped = DECK.replace("Draw a circle, then fade it out.", "Draw a circle,\n    then fade it out.")
    deck2, _ = load_text(tmp_path, rewrapped)
    assert described.status(deck2)[0].state == "up-to-date"
    deck3, _ = load_text(tmp_path, DECK.replace("circle", "square"))
    assert described.status(deck3)[0].state == "stale"


def test_broken_scene_is_reported(tmp_path):
    deck, _ = load_text(tmp_path, DECK)
    d = described.anim_dir(deck, "demo")
    d.mkdir(parents=True)
    (d / "scene.py").write_text("x = 1\n")
    (d / "spec.yml").write_text("{}\n")
    described.stamp(deck, "demo")
    st = described.status(deck)[0]
    assert st.state == "broken" and "animate(canvas)" in st.message


def test_invalid_spec_is_broken_not_a_crash(tmp_path):
    deck, _ = load_text(tmp_path, DECK)
    d = described.anim_dir(deck, "demo")
    d.mkdir(parents=True)
    (d / "scene.py").write_text("def animate(canvas):\n    pass\n")
    (d / "spec.yml").write_text("a: [unclosed\n")
    st = described.status(deck)[0]
    assert st.state == "broken" and "YAML" in st.message


def test_a_rederived_asset_re_renders_the_animation(tmp_path):
    from presentation_vibe.builder import plan

    deck, _ = load_text(tmp_path, DECK)
    d = described.anim_dir(deck, "demo")
    d.mkdir(parents=True)
    (d / "scene.py").write_text(
        'import numpy as np\n\n\ndef animate(canvas):\n'
        '    np.load(canvas.asset("derived/sig.npy"))\n')
    (deck.deck_dir / "derived").mkdir()
    sig = deck.deck_dir / "derived" / "sig.npy"
    sig.write_bytes(b"one")
    assert described.scene_assets(deck, "demo") == [sig]
    before = [n for n, _ in plan(deck, "l", False)]
    sig.write_bytes(b"two")
    after = [n for n, _ in plan(deck, "l", False)]
    assert [a == b for a, b in zip(before, after)] == [True, False, True]  # title, slide, end


def test_proprietary_tag_puts_the_code_into_the_theme(tmp_path, monkeypatch):
    monkeypatch.setattr(described, "THEMES", tmp_path / "themes")
    themed = DECK.replace("title: T", "title: T\n    theme: mine")
    deck, diags = load_text(tmp_path, themed.replace("{id=demo}", "{id=demo proprietary=true}"))
    assert not diags.errors
    private = tmp_path / "themes" / "mine" / "animations" / "demo"
    st = described.status(deck)[0]
    assert st.state == "missing" and st.directory == private and st.as_dict()["proprietary"]

    private.mkdir(parents=True)
    (private / "scene.py").write_text("def animate(canvas):\n    pass\n")
    assert described.stamp(deck, "demo") == private / "spec.yml"
    assert described.status(deck)[0].state == "up-to-date"
    assert not described.anim_dir(deck, "demo").exists()

    # without the tag the code is not picked up, and the message says what to move
    untagged, _ = load_text(tmp_path, themed)
    st = described.status(untagged)[0]
    assert st.state == "missing" and "move the folder to animations/demo" in st.message


def test_proprietary_tag_needs_a_private_theme(tmp_path):
    p = write_deck(tmp_path, DECK.replace("{id=demo}", "{id=demo proprietary=true}"))
    assert "proprietary-theme" in codes(check_file(p)[1])


def test_proprietary_tag_must_be_true_or_false(tmp_path):
    _, diags = load_text(tmp_path, DECK.replace("{id=demo}", "{id=demo proprietary=maybe}"))
    assert codes(diags) == ["bad-attribute-value"]
