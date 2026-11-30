"""Exports that keep every click as a video: a website (reveal.js) and the manim-slides format.

Both start from the last build's scenes, merged into one manim-slides presentation.

* ``write_html``: a folder to put on any web server (or one self-contained file). Nothing is
  loaded from other sites, and speaker notes are left out unless asked for: a page for an
  audience is public.
* ``write_manim``: a zip that plays with plain manim-slides, without this framework.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

EXPORT_FORMATS = ("pptx", "odp", "pdf", "handout", "html", "html-single", "manim")
NIGHTLY = ("html", "html-single")  # not thought through yet, may change
EXPORT_NAMES = {"handout": "{}-handout.pdf", "html": "{}-web", "html-single": "{}.html",
                "manim": "{}-manim.zip"}  # default: {}.<format>

README = """{title}

Play (needs Python with manim-slides and a Qt binding: pip install "manim-slides[pyside6]"):

    manim-slides present {name} --full-screen

Run it in this folder. Right arrow or space: next, left arrow: back, Q: quit.
Convert it yourself: manim-slides convert {name} {name}.html
"""


def merged(target: Path, scenes: list[str], notes: bool) -> dict:
    """The build's scenes as one manim-slides presentation; files are relative to ``target``."""
    configs = [json.loads((target / "slides" / f"{s}.json").read_text()) for s in scenes]
    slides = [dict(sl) for c in configs for sl in c["slides"]]
    if not notes:
        for sl in slides:
            sl["notes"] = ""
    return {**configs[0], "slides": slides}


def write_html(target: Path, scenes: list[str], out: Path, title: str, notes: bool = False,
               one_file: bool = False) -> Path:
    """``out`` is the folder of the website (``index.html`` + ``assets/``), or the single file."""
    page = out if one_file else out / "index.html"
    if not one_file:
        if out.exists() and any(out.iterdir()) and not (out / "index.html").exists():
            raise FileExistsError(f"{out} is not empty and not an earlier export")
        shutil.rmtree(out / "assets", ignore_errors=True)
    page.parent.mkdir(parents=True, exist_ok=True)
    options = {"title": title, "controls": "true", "progress": "true", "hash": "true",
               "assets_dir": "assets"}
    with tempfile.TemporaryDirectory() as tmp:
        config = merged(target, scenes, notes)
        for sl in config["slides"]:  # relative paths would be relative to the parent of tmp
            sl.update({k: str((target / sl[k]).resolve()) for k in ("file", "rev_file")})
        (Path(tmp) / "deck.json").write_text(json.dumps(config))
        cmd = [sys.executable, "-m", "manim_slides", "convert", "--folder", tmp, "--to", "html",
               "--offline", *(["--one-file"] if one_file else []),
               *(f"-c{k}={v}" for k, v in options.items()), "deck", str(page.resolve())]
        r = subprocess.run(cmd, cwd=target, capture_output=True, text=True)
    if r.returncode != 0 or not page.exists():
        raise RuntimeError(f"manim-slides could not write the HTML (the first export downloads "
                           f"reveal.js once):\n{r.stdout[-2000:]}{r.stderr[-2000:]}")
    return page


def write_manim(target: Path, scenes: list[str], out: Path, name: str, title: str,
                notes: bool = True) -> Path:
    """Zip with ``<name>/slides/<name>.json``, its videos and a README."""
    config = merged(target, scenes, notes)
    files: dict[str, Path] = {}
    for k, sl in enumerate(config["slides"], start=1):
        for key, suffix in (("file", ""), ("rev_file", "_reversed")):
            src = target / sl[key]
            arc = f"slides/files/{k:03d}{suffix}{src.suffix}"
            files[arc] = src
            sl[key] = arc
    out.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:  # videos are compressed already
        z.writestr(f"{name}/README.txt", README.format(title=title, name=name))
        z.writestr(f"{name}/slides/{name}.json", json.dumps(config, indent=2))
        for arc, src in files.items():
            z.write(src, f"{name}/{arc}")
    return out
