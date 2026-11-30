"""LaTeX: toolchain checks (``doctor``) and compiling single formulas for ``check``.

TeX Live comes from the system (not conda: conda-forge's texlive-core lacks amsmath,
standalone and dvisvgm). manim compiles every formula with ``latex`` + ``dvisvgm`` using a
``standalone``/``preview`` document, so those must exist.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

#: file -> Debian/Ubuntu package that provides it (for install hints)
REQUIRED = {
    "standalone.cls": "texlive-latex-extra",
    "preview.sty": "texlive-latex-extra",
    "amsmath.sty": "texlive-latex-base",
    "amssymb.sty": "texlive-base",
    "bm.sty": "texlive-latex-base",
}
#: common extra packages (front matter `latex_packages`) -> providing Debian package
KNOWN_PACKAGES = {
    "physics": "texlive-science",
    "siunitx": "texlive-science",
    "mathtools": "texlive-latex-recommended",
    "cancel": "texlive-latex-extra",
    "tikz": "texlive-pictures",
    "esdiff": "texlive-science",
    "dsfont": "texlive-fonts-extra",
    "mathrsfs": "texlive-fonts-recommended",
}


@dataclass
class ToolProblem:
    what: str
    hint: str


def kpsewhich(name: str) -> str | None:
    exe = shutil.which("kpsewhich")
    if not exe:
        return None
    r = subprocess.run([exe, name], capture_output=True, text=True)
    return r.stdout.strip() or None


def check_toolchain(packages: tuple[str, ...] = ()) -> list[ToolProblem]:
    """Everything that is missing for compiling formulas, with install hints."""
    problems: list[ToolProblem] = []
    for exe in ("latex", "dvisvgm", "kpsewhich"):
        if not shutil.which(exe):
            problems.append(ToolProblem(f"'{exe}' not found on PATH",
                                        "sudo apt install texlive texlive-latex-extra"))
    if problems:
        return problems
    apt: dict[str, list[str]] = {}
    files = dict(REQUIRED)
    for p in packages:
        files[f"{p}.sty"] = KNOWN_PACKAGES.get(p, "?")
    for f, deb in files.items():
        if not kpsewhich(f):
            apt.setdefault(deb, []).append(f)
    for deb, fs in apt.items():
        hint = f"sudo apt install {deb}" if deb != "?" else "find the providing package: " \
            f"apt-file search {fs[0]} (or tlmgr install)"
        problems.append(ToolProblem("LaTeX file(s) missing: " + ", ".join(fs), hint))
    return problems


_LOG_PATH = re.compile(r"(/\S+\.log)")


def latex_error_from_exception(err: Exception) -> str:
    """Turn manim's 'latex error converting to dvi' into the actual LaTeX error line."""
    msg = str(err)
    m = _LOG_PATH.search(msg)
    if m and Path(m.group(1)).exists():
        lines = Path(m.group(1)).read_text(errors="replace").splitlines()
        for i, line in enumerate(lines):
            if line.startswith("!"):
                detail = line[1:].strip()
                ctx = next((l for l in lines[i + 1 : i + 6] if l.startswith("l.")), "")
                return detail + (f" (at: {ctx.split(' ', 1)[-1].strip()})" if ctx else "")
    return msg.splitlines()[0] if msg else type(err).__name__


def compile_formula(tex: str, template, media_dir: Path) -> str | None:
    """Compile one formula exactly as the renderer will. Returns an error message or None."""
    from manim import MathTex, tempconfig

    with tempconfig({"media_dir": str(media_dir), "verbosity": "CRITICAL"}):
        try:
            MathTex(tex, tex_template=template)
        except Exception as err:  # noqa: BLE001 - manim raises ValueError/OSError variants
            return latex_error_from_exception(err)
    return None
