"""PowerPoint and handout export of a built deck.

manim-slides' own pptx converter is not used: it marks videos for autoplay in a way that
only PowerPoint follows (DeckCraft shows the still image instead), and it always takes a
clip's first frame as that still image, which is empty on title and divider slides.

Here every click becomes one slide with one full-size video that

* starts by itself, written the way PowerPoint writes "Start: Automatically" (a media
  "play" effect after the previous one), which PowerPoint and DeckCraft both follow;
* shows its first frame while it is not playing, so starting it does not jump, unless that
  frame is empty (only background): then the last frame, so title and divider slides do
  not appear black in the editor, in thumbnails or in a viewer that plays no video.

The handout is a PDF with one page per presentation slide: the final frame of its last click.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from lxml import etree

SLIDE_W, SLIDE_H = 12192000, 6858000  # EMU, 16:9 (13.33 x 7.5 in)
BLANK_TOLERANCE = 24  # grey levels a pixel may differ from the background and still count as empty
BLANK_SHARE = 0.001   # share of differing pixels below which a frame counts as empty


def ffmpeg() -> str:
    return shutil.which("ffmpeg") or str(Path(sys.executable).parent / "ffmpeg")


def frame(video: Path, last: bool, out: Path) -> Path:
    """Save the first or the last frame of ``video`` as PNG."""
    # last: decode the final quarter second and keep overwriting the picture (-update 1)
    pick = (["-sseof", "-0.25", "-i", str(video), "-update", "1"] if last
            else ["-i", str(video), "-frames:v", "1"])
    subprocess.run([ffmpeg(), "-y", "-v", "error", *pick, str(out)], check=True)
    return out


def is_blank(png: Path) -> bool:
    """True if the picture is (almost) only background: compared with its corner pixel."""
    from PIL import Image

    a = np.asarray(Image.open(png).convert("L"), dtype=np.int16)
    return float((np.abs(a - a[0, 0]) > BLANK_TOLERANCE).mean()) < BLANK_SHARE


def clips(target: Path, scenes: list[str]) -> list[list[dict]]:
    """Per presentation slide: its clicks as manim-slides configs (``file``, ``notes``, ``loop``)."""
    return [json.loads((target / "slides" / f"{name}.json").read_text())["slides"]
            for name in scenes]


P = "http://schemas.openxmlformats.org/presentationml/2006/main"


def autoplay_timing(spid: int, loop: bool) -> etree._Element:
    """The ``<p:timing>`` PowerPoint writes for a video set to "Start: Automatically"."""
    repeat = ' repeatCount="indefinite"' if loop else ""
    xml = f"""<p:timing xmlns:p="{P}"><p:tnLst><p:par>
<p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>
 <p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>
  <p:par><p:cTn id="3" fill="hold"><p:stCondLst><p:cond delay="indefinite"/>
    <p:cond evt="onBegin" delay="0"><p:tn val="2"/></p:cond></p:stCondLst><p:childTnLst>
   <p:par><p:cTn id="4" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
    <p:par><p:cTn id="5" presetID="1" presetClass="mediacall" presetSubtype="0" fill="hold"
         nodeType="afterEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>
     <p:cmd type="call" cmd="playFrom(0.0)"><p:cBhvr><p:cTn id="6" dur="1" fill="hold"/>
      <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cBhvr></p:cmd>
    </p:childTnLst></p:cTn></p:par>
   </p:childTnLst></p:cTn></p:par>
  </p:childTnLst></p:cTn></p:par>
 </p:childTnLst></p:cTn>
 <p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>
 <p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst>
 </p:seq>
 <p:video><p:cMediaNode vol="80000"><p:cTn id="7"{repeat} fill="hold" display="0">
  <p:stCondLst><p:cond delay="indefinite"/></p:stCondLst></p:cTn>
  <p:tgtEl><p:spTgt spid="{spid}"/></p:tgtEl></p:cMediaNode></p:video>
</p:childTnLst></p:cTn></p:par></p:tnLst></p:timing>"""
    return etree.fromstring(xml, etree.XMLParser(remove_blank_text=True))


def write_pptx(target: Path, scenes: list[str], out: Path, notes: bool = True) -> Path:
    """One slide per click: an autoplaying full-size video, its still image and its notes."""
    import pptx

    prs = pptx.Presentation()
    prs.slide_width, prs.slide_height = SLIDE_W, SLIDE_H
    blank_layout = prs.slide_layouts[6]
    with tempfile.TemporaryDirectory() as tmp:
        for i, slide_clicks in enumerate(clips(target, scenes)):
            for j, sl in enumerate(slide_clicks):
                video = target / sl["file"]
                poster = frame(video, last=False, out=Path(tmp) / f"{i}-{j}.png")
                if is_blank(poster):
                    poster = frame(video, last=True, out=poster)
                slide = prs.slides.add_slide(blank_layout)
                movie = slide.shapes.add_movie(str(video), 0, 0, SLIDE_W, SLIDE_H,
                                               poster_frame_image=str(poster),
                                               mime_type="video/mp4")
                old = slide.element.find(f"{{{P}}}timing")
                if old is not None:
                    slide.element.remove(old)
                timing = autoplay_timing(movie.shape_id, bool(sl.get("loop")))
                slide.element.insert(slide.element.index(slide.element.find(f"{{{P}}}clrMapOvr")) + 1,
                                     timing)
                if notes and sl.get("notes"):
                    slide.notes_slide.notes_text_frame.text = sl["notes"]
        out.parent.mkdir(parents=True, exist_ok=True)
        prs.save(str(out))
    return out


def write_handout(target: Path, scenes: list[str], out: Path) -> Path:
    """A PDF, one page per presentation slide: the final frame of its last click."""
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        pages = [Image.open(frame(target / slide_clicks[-1]["file"], last=True,
                                  out=Path(tmp) / f"{i}.png")).convert("RGB")
                 for i, slide_clicks in enumerate(clips(target, scenes))]
        out.parent.mkdir(parents=True, exist_ok=True)
        pages[0].save(out, save_all=True, append_images=pages[1:], resolution=144, quality=92)
    return out
