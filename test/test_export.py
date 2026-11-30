"""PowerPoint and handout export."""

import json
import subprocess
import zipfile

import pytest

from presentation_vibe import slides_native, slides_pptx

BOX = "drawbox=x=8:y=8:w=24:h=12:color=white:t=fill"


def _clip(path, first: bool, last: bool):
    """A 1 s 64x36 black clip; each half shows a white box (content) if its flag is set."""
    def half(i, box):
        return f"[{i}:v]{BOX if box else 'null'}[h{i}]"
    subprocess.run([slides_pptx.ffmpeg(), "-y", "-v", "error",
                    "-f", "lavfi", "-i", "color=c=black:s=64x36:d=0.5:r=10",
                    "-f", "lavfi", "-i", "color=c=black:s=64x36:d=0.5:r=10",
                    "-filter_complex", f"{half(0, first)};{half(1, last)};"
                                       "[h0][h1]concat=n=2:v=1[v]", "-map", "[v]",
                    "-pix_fmt", "yuv420p", str(path)], check=True)


def _built(tmp_path):
    """A fake build: slide 1 starts empty (like a divider), slide 2 has two clicks."""
    files = tmp_path / "slides" / "files"
    files.mkdir(parents=True)
    _clip(files / "a.mp4", first=False, last=True)
    _clip(files / "b.mp4", first=True, last=True)
    _clip(files / "c.mp4", first=True, last=True)
    for name, clips in (("S_a", ["a"]), ("S_b", ["b", "c"])):
        cfg = {"slides": [{"file": f"slides/files/{c}.mp4", "notes": f"note {c}", "loop": False}
                          for c in clips]}
        (tmp_path / "slides" / f"{name}.json").write_text(json.dumps(cfg))
    return tmp_path, ["S_a", "S_b"]


def test_pptx_autoplays_and_never_shows_an_empty_still(tmp_path):
    target, scenes = _built(tmp_path)
    out = slides_pptx.write_pptx(target, scenes, tmp_path / "deck.pptx")
    with zipfile.ZipFile(out) as z:
        slides = sorted(n for n in z.namelist() if n.startswith("ppt/slides/slide"))
        assert len(slides) == 3  # one per click
        for n in slides:
            xml = z.read(n).decode()
            assert 'presetClass="mediacall"' in xml and 'cmd="playFrom(0.0)"' in xml
        images = [n for n in z.namelist() if n.startswith("ppt/media/") and n.endswith(".png")]
        for n in images:  # posters: the empty first frame of a.mp4 was replaced by its last
            z.extract(n, tmp_path / "x")
            assert not slides_pptx.is_blank(tmp_path / "x" / n)
        assert "note c" in "".join(z.read(n).decode() for n in z.namelist()
                                   if n.startswith("ppt/notesSlides/notesSlide"))


def test_handout_has_one_page_per_slide(tmp_path):
    target, scenes = _built(tmp_path)
    out = slides_pptx.write_handout(target, scenes, tmp_path / "deck-handout.pdf")
    assert b"/Count 2" in out.read_bytes()


def _playable(tmp_path):
    """The fake build with everything manim-slides itself wants to see."""
    target, scenes = _built(tmp_path)
    for name in scenes:
        p = target / "slides" / f"{name}.json"
        cfg = json.loads(p.read_text())
        for sl in cfg["slides"]:
            sl["rev_file"] = sl["file"]
        p.write_text(json.dumps({**cfg, "resolution": [64, 36], "background_color": "#000000"}))
    return target, scenes


def test_notes_can_be_left_out_of_pptx(tmp_path):
    target, scenes = _built(tmp_path)
    out = slides_pptx.write_pptx(target, scenes, tmp_path / "deck.pptx", notes=False)
    with zipfile.ZipFile(out) as z:
        assert not any(b"note c" in z.read(n) for n in z.namelist())


def test_manim_export_plays_without_the_framework(tmp_path):
    from manim_slides.config import PresentationConfig

    target, scenes = _playable(tmp_path)
    out = slides_native.write_manim(target, scenes, tmp_path / "t-manim.zip", "t", "A talk")
    zipfile.ZipFile(out).extractall(tmp_path / "there")
    here = tmp_path / "there" / "t"
    cfg = json.loads((here / "slides" / "t.json").read_text())
    assert [s["notes"] for s in cfg["slides"]] == ["note a", "note b", "note c"]
    assert all((here / s[k]).is_file() for s in cfg["slides"] for k in ("file", "rev_file"))
    assert len(PresentationConfig.from_file(here / "slides" / "t.json").slides) == 3
    assert "manim-slides present t" in (here / "README.txt").read_text()


@pytest.mark.render  # the first run downloads reveal.js into manim-slides' cache
def test_website_is_self_contained_and_has_no_notes(tmp_path):
    target, scenes = _playable(tmp_path)
    page = slides_native.write_html(target, scenes, tmp_path / "web", "A talk")
    html = page.read_text()
    assert page.name == "index.html" and "<title>A talk</title>" in html
    assert "note a" not in html and 'src="http' not in html and 'href="http' not in html
    assert len(list((tmp_path / "web" / "assets").glob("*.mp4"))) == 3
    (tmp_path / "web" / "assets" / "old.mp4").write_text("from the last export")
    page = slides_native.write_html(target, scenes, tmp_path / "web", "A talk", notes=True)
    assert "note a" in page.read_text() and not (tmp_path / "web" / "assets" / "old.mp4").exists()

    one = slides_native.write_html(target, scenes, tmp_path / "t.html", "A talk", one_file=True)
    assert "data:video/mp4;base64" in one.read_text() and 'src="http' not in one.read_text()

    (tmp_path / "mine").mkdir()
    (tmp_path / "mine" / "keep.txt").write_text("x")
    with pytest.raises(FileExistsError):
        slides_native.write_html(target, scenes, tmp_path / "mine", "A talk")
