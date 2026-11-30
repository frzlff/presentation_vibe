"""Themes: discovery, theme.yml, the neutral master, a theme's own master.py, packing."""

import zipfile

import pytest

from presentation_vibe import master as master_mod
from presentation_vibe import pack as pack_mod
from presentation_vibe import theme as theme_mod
from presentation_vibe.builder import plan
from presentation_vibe.master import SlideMaster, get_master
from presentation_vibe.structure import load
from presentation_vibe.theme import get_theme, theme_names
from presentation_vibe.validate import check_file

from helpers import codes, load_text, write_deck

DECK = "---\ntitle: T\ntheme: mine\n---\n## S {layout=bullets}\n- a\n"
THEME = """format: 1
summary: x
background: "#FFFFFF"
text: "#000000"
muted: "#777777"
accent: "#008800"
accent_alt: "#CC4400"
grid: "#DDDDDD"
font_title: Inter
font_body: Inter
font_label: Inter
"""


def _private(tmp_path, monkeypatch, extra=""):
    for mod in (theme_mod, pack_mod):
        monkeypatch.setattr(mod, "THEMES", tmp_path / "themes")
    for f in (theme_mod.get_theme, master_mod.master_class):
        f.cache_clear()
    d = tmp_path / "themes" / "mine"
    d.mkdir(parents=True)
    (d / "theme.yml").write_text(THEME + extra)
    return d


@pytest.fixture(autouse=True)
def _clear_caches():
    yield
    for f in (theme_mod.get_theme, master_mod.master_class):
        f.cache_clear()


def test_private_theme_without_logo_uses_the_neutral_master(tmp_path, monkeypatch):
    d = _private(tmp_path, monkeypatch, "wordmark: Example University\n")
    assert theme_names() == ["mine"]
    assert get_theme("mine").directory == d
    deck, diags = load_text(tmp_path, DECK)
    m = get_master(deck)
    assert type(m) is SlideMaster and m.logo(1) is None and len(m.wordmark())
    mark, group, _ = m.title_layout()
    assert mark is None and len(group) == 1
    assert len(m.footer(1, 2)) == 2  # number and title, no logo


def test_master_py_overrides_and_is_in_the_cache_key(tmp_path, monkeypatch):
    d = _private(tmp_path, monkeypatch)
    deck, _ = load_text(tmp_path, DECK)
    before = [n for n, _ in plan(deck, "l", False, pkg="p")]
    (d / "master.py").write_text("from manim import VGroup\n"
                                 "from presentation_vibe.master import SlideMaster\n"
                                 "class Master(SlideMaster):\n"
                                 "    def footer(self, number, total):\n        return VGroup()\n")
    assert len(get_master(deck).footer(1, 2)) == 0
    after = [n for n, _ in plan(deck, "l", False, pkg="p")]
    assert not set(before) & set(after)  # title, slide and end all re-render


def test_unknown_and_broken_themes_are_reported(tmp_path, monkeypatch):
    d = _private(tmp_path, monkeypatch)
    p = write_deck(tmp_path, DECK.replace("mine", "mien"), "a")
    assert "did you mean 'mine'" in check_file(p)[1].errors[0].message
    p = write_deck(tmp_path, DECK, "b")
    for text, what in [(THEME + "acent: x\n", "did you mean 'accent'"),
                       (THEME.replace("#008800", "green"), "accent:"),
                       (THEME.replace("format: 1", "format: 2"), "format:"),
                       (THEME + "logo: no.svg\n", "logo 'no.svg' does not exist"),
                       (THEME + "name: other\n", "unknown key 'name'"), ("- a\n", "YAML mapping")]:
        (d / "theme.yml").write_text(text)
        theme_mod.get_theme.cache_clear()
        diags = check_file(p)[1]
        assert codes(diags.errors) == ["front-matter"] and what in diags.errors[0].message


def test_default_theme_is_complete():
    th = get_theme()
    assert th.logo_path.is_file()
    families = {th.font_title, th.font_body, th.font_label, th.font_code}
    bundled = " ".join(p.name for p in (th.directory / "fonts").glob("*.ttf"))
    assert all(f.replace(" ", "") in bundled for f in families)


def test_pack_theme_and_deck_give_the_same_slides_elsewhere(tmp_path, monkeypatch):
    d = _private(tmp_path, monkeypatch)
    (d / "__pycache__").mkdir()
    (d / "__pycache__" / "x.pyc").write_text("x")
    z = pack_mod.pack_theme("mine", tmp_path / "out")
    assert z.name == "mine.theme.zip" and zipfile.ZipFile(z).namelist() == ["mine/theme.yml"]

    p = write_deck(tmp_path / "decks", DECK + "\n![x](images/p.svg)\n", "talk")
    (p.parent / "images").mkdir()
    (p.parent / "images" / "p.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    z = pack_mod.pack_deck(p, tmp_path / "out")
    assert zipfile.ZipFile(z).namelist() == ["talk/images/p.svg", "talk/talk.md", "talk/pack.yml"]
    assert "theme: mine" in zipfile.ZipFile(z).read("talk/pack.yml").decode()
    zipfile.ZipFile(z).extractall(tmp_path / "there")
    here, there = (load(q)[0] for q in (p, tmp_path / "there" / "talk" / "talk.md"))
    assert [n for n, _ in plan(here, "l", False)] == [n for n, _ in plan(there, "l", False)]


def test_pack_refuses_what_would_not_build_elsewhere(tmp_path, monkeypatch):
    _private(tmp_path, monkeypatch)
    (tmp_path / "decks").mkdir()
    (tmp_path / "decks" / "p.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"/>')
    p = write_deck(tmp_path / "decks", DECK + "\n![x](../p.svg)\n", "talk")
    with pytest.raises(pack_mod.PackError, match="outside its folder"):
        pack_mod.pack_deck(p, tmp_path)
    p = write_deck(tmp_path / "decks", DECK.replace("bullets", "bulets"), "bad")
    with pytest.raises(pack_mod.PackError, match="has errors"):
        pack_mod.pack_deck(p, tmp_path)
