"""Validation: everything ``presentation_vibe check`` reports, in two tiers.

* **fast** (also run by the language server on every keystroke): heading rule, front
  matter, attribute keys, vocabulary names, layout rules, widget parameters, files on disk,
  derived assets, described-animation status.
* **full** (``check`` / ``build``): additionally compiles every formula with LaTeX and
  lays out every slide to find content that overflows its region.

Every diagnostic is attached to the slide it belongs to.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import ValidationError

from . import described
from .derived import check_ref, is_derived, load_manifest
from .diagnostics import Diagnostic, Diagnostics, SlideRef, did_you_mean
from .model import Deck, Divider, Slide
from .paths import PUBLIC_THEME, REPO_ROOT, THEMES, resolve_asset
from .registry import ANIMATIONS, LAYOUTS, WIDGETS
from .structure import load
from .theme import get_theme, theme_names
from .widgets.base import asset_fields

SVG = (".svg",)
RASTER = (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")


def check_file(path: Path, text: str | None = None, full: bool = False,
               draft: bool = False) -> tuple[Deck | None, Diagnostics]:
    """Load and validate a deck. ``text`` overrides the file content (language server)."""
    deck, diags, parsed = load(path, text)
    if deck is not None:
        diags.extend(validate(deck, full=full, draft=draft, lines=parsed.lines))
        attach_slides(deck, diags)
    return deck, diags.sorted()


def attach_slides(deck: Deck, diags: Diagnostics) -> None:
    """Set ``diagnostic.slide`` from line numbers."""
    spans: list[tuple[int, Slide | Divider]] = [(i.line, i) for i in deck.items]
    for d in diags:
        if d.slide is not None or d.file != deck.path:
            continue
        owner = None
        for line, item in spans:
            if line <= d.line:
                owner = item
            else:
                break
        if owner is not None:
            d.slide = SlideRef(owner.number, owner.title, tuple(owner.trail))


def validate(deck: Deck, full: bool = False, draft: bool = False,
             lines: list[str] | None = None) -> Diagnostics:
    """``lines``: the deck's source lines (default: read from disk)."""
    if lines is None:
        lines = deck.path.read_text(encoding="utf-8").splitlines() if deck.path.exists() else []
    v = _Validator(deck, draft, lines)
    v.run()
    if full:
        v.run_full()
    return v.diags


class _Validator:
    def __init__(self, deck: Deck, draft: bool, lines: list[str]):
        self.deck = deck
        self.draft = draft
        self.lines = lines
        self.diags = Diagnostics()
        self.manifest = load_manifest(deck.deck_dir)

    def err(self, code: str, msg: str, line: int, hints: list[str] | None = None,
            severity: str = "error", col: int = 1) -> None:
        self.diags.append(Diagnostic(code, msg, self.deck.path, line, col, hints=hints or [],
                                     severity=severity))  # type: ignore[arg-type]

    # ---- fast tier -------------------------------------------------------------------
    def run(self) -> None:
        deck = self.deck
        names = theme_names()
        if deck.meta.theme not in names:
            self.err("front-matter", f"unknown theme '{deck.meta.theme}'"
                     + did_you_mean(deck.meta.theme, names), 1,
                     ["themes: " + ", ".join(names), "a theme is a folder themes/<name>/ with a "
                      "theme.yml; if the deck came from somebody, ask them for "
                      f"{deck.meta.theme}.theme.zip and unzip it into themes/ (docs/THEMES.md)"])
        else:
            try:
                get_theme(deck.meta.theme)
            except Exception as e:  # noqa: BLE001 - theme.py is user code: any error is reported
                self.err("front-matter", f"theme '{deck.meta.theme}' cannot be loaded: {e}", 1,
                         ["see docs/THEMES.md"])
        seen_ids: dict[str, int] = {}
        for item in deck.items:
            if item.background:
                self.file(item.background.src, item.line, "image")
            if isinstance(item, Slide):
                self.slide(item, seen_ids)

    def slide(self, s: Slide, seen_ids: dict[str, int]) -> None:
        layout_cls = LAYOUTS.get(s.layout) if s.layout else None
        if s.layout and layout_cls is None:
            self.err("unknown-layout", f"unknown layout '{s.layout}'"
                     + did_you_mean(s.layout, LAYOUTS.names()), s.line,
                     ["layouts: " + ", ".join(LAYOUTS.names())])
        if layout_cls is not None:
            for p in layout_cls().check(s):
                self.err("layout-rule", p.message, p.line, p.hints)
        self.anim_name(s.anim, "slide", s.line)
        for e in s.elements:
            self.anim(e)
            if e.kind == "bullets":
                for it in e.items:
                    self.anim_name(it.anim, "bullets", it.line)
            elif e.kind == "image":
                self.file(e.src, e.line, "image")
            elif e.kind == "audio":
                self.file(e.src, e.line, "audio")
            elif e.kind == "widget":
                self.widget(e)
            elif e.kind == "animate":
                if e.id in seen_ids:
                    self.err("animate-id", f"animation id '{e.id}' is already used at line "
                             f"{seen_ids[e.id]}", e.line, ["ids must be unique within a deck"])
                seen_ids[e.id] = e.line
                st = described.status_of(self.deck, s, e)
                if st.state != "up-to-date":
                    code = {"missing": "animate-missing", "stale": "animate-stale",
                            "broken": "animate-broken"}[st.state]
                    hints = [f"code lives in {described.shown_dir(st.directory, self.deck.deck_dir)}/",
                             "ask Claude: /animate " + self.deck.path.stem + " " + e.id]
                    if st.state == "broken":
                        hints.insert(0, st.message)
                    sev = "warning" if self.draft and st.state != "broken" else "error"
                    self.err(code, f"animation '{e.id}' is {st.state}: {st.message}", e.line,
                             hints, sev)
                if not e.proprietary:
                    for p in described.scene_assets(self.deck, e.id):
                        if p.is_relative_to(THEMES) and not p.is_relative_to(THEMES / PUBLIC_THEME):
                            self.err("proprietary-reference", f"animation '{e.id}' uses "
                                     f"{p.relative_to(REPO_ROOT)} but is not tagged", e.line,
                                     [f"tag it: ```animate {{id={e.id} proprietary=true}}"])
                elif self.deck.meta.theme == PUBLIC_THEME:
                    self.err("proprietary-theme", f"animation '{e.id}' is tagged proprietary, but "
                             f"the deck uses the public theme '{PUBLIC_THEME}'", e.line,
                             ["choose a theme of your own in the front matter (theme: ...)"])

    def anim(self, e) -> None:
        kind = e.kind
        if kind == "image":
            kind = "image:svg" if e.src.lower().endswith(SVG) else "image:raster"
        self.anim_name(e.anim, kind, e.line)

    def anim_name(self, name: str | None, kind: str, line: int) -> None:
        if not name:
            return
        cls = ANIMATIONS.get(name)
        if cls is None:
            self.err("unknown-animation", f"unknown animation '{name}'"
                     + did_you_mean(name, ANIMATIONS.names()), line,
                     ["animations: " + ", ".join(ANIMATIONS.names())])
        elif kind != "slide" and kind not in cls.applies_to:
            what = "a raster picture" if kind == "image:raster" else f"a {kind}"
            ok = [n for n, c in ANIMATIONS.items() if kind in c.applies_to]
            self.err("bad-attribute-value", f"anim={name} does not work on {what}", line,
                     [f"use one of: {', '.join(ok)}"] + (["convert the picture to SVG to draw it"]
                                                         if kind == "image:raster" else []))

    def file(self, ref: str, line: int, what: str) -> None:
        deck_dir = self.deck.deck_dir
        if is_derived(ref, deck_dir):
            self.diags.extend(check_ref(ref, deck_dir, self.deck.path, line, self.deck.path.stem,
                                        self.manifest))
            return
        p = resolve_asset(ref, deck_dir)
        if not p.exists():
            code = {"audio": "missing-audio", "image": "missing-image"}.get(what, "missing-file")
            hints = [f"resolved to {p}"]
            if not ref.startswith(("themes/", "data/")):
                hints.append("paths are relative to the deck file; use themes/... for files of the "
                             "pictures")
            self.err(code, f"{what} not found: {ref}", line, hints)
        elif what == "image" and p.suffix.lower() not in SVG + RASTER:
            self.err("missing-image", f"unsupported picture format '{p.suffix}'", line,
                     ["use .svg (can be drawn) or .png / .jpg"])

    def widget(self, e) -> None:
        cls = WIDGETS.get(e.name)
        if cls is None:
            self.err("unknown-block", f"unknown block '```{e.name}'"
                     + did_you_mean(e.name, ["math", "animate", *WIDGETS.names()]), e.line,
                     ["blocks: math, animate, " + ", ".join(WIDGETS.names())])
            return
        try:
            params = cls.Params.model_validate(e.params)
        except ValidationError as err:
            for er in err.errors():
                key = str(er["loc"][0]) if er["loc"] else ""
                line = self._param_line(e, key)
                msg = er["msg"]
                if er["type"] == "extra_forbidden":
                    msg = f"unknown parameter '{key}'" + did_you_mean(key, cls.Params.model_fields)
                elif key:
                    msg = f"'{key}': {msg}"
                self.err("widget-params", f"```{e.name}: {msg}", line,
                         ["parameters: " + ", ".join(cls.Params.model_fields)])
            return
        for key, msg in cls(params).extra_checks():
            self.err("widget-params", f"```{e.name}: {msg}", self._param_line(e, key))
        for key, ref in asset_fields(params):
            what = ("image" if ref.lower().endswith(SVG + RASTER) else
                    "audio" if ref.lower().endswith((".wav", ".mp3", ".ogg", ".flac")) else "file")
            self.file(ref, self._param_line(e, key), what)

    def _param_line(self, e, key: str) -> int:
        lines = self.lines
        for k in range(e.body_line, min(e.end_line, len(lines) + 1)):
            if lines[k - 1].lstrip().startswith(f"{key}:"):
                return k
        return e.line

    # ---- full tier -------------------------------------------------------------------
    def run_full(self) -> None:
        from .latex import check_toolchain, compile_formula
        from .paths import deck_target
        from .typeset import make_tex_template

        formulas = [(f, line) for f, line in self._formulas()]
        if formulas:
            problems = check_toolchain(tuple(self.deck.meta.latex_packages))
            if problems:
                for p in problems:
                    self.err("latex-missing", p.what, formulas[0][1],
                             [p.hint, "run: presentation_vibe doctor"])
                return
            template = make_tex_template(tuple(self.deck.meta.latex_packages))
            media = deck_target(self.deck.path) / "media"
            for tex, line in formulas:
                msg = compile_formula(tex, template, media)
                if msg:
                    hints = []
                    if "Undefined control sequence" in msg:
                        hints.append("a command needs a package? add it to the front matter: "
                                     "latex_packages: [physics]")
                    self.err("latex", f"LaTeX: {msg} in ${tex}$", line, hints)
        if not self.diags.errors:
            from .builder import measure_deck

            self.diags.extend(measure_deck(self.deck))

    def _formulas(self):
        for s in self.deck.slides():
            for e in s.elements:
                if e.kind == "formula":
                    yield e.tex, e.line
                elif e.kind == "derivation":
                    yield from zip(e.steps, e.step_lines)
                elif e.kind in ("text", "quote"):
                    for r in e.runs:
                        if r.math:
                            yield r.text, e.line
                elif e.kind == "bullets":
                    for it in e.items:
                        for r in it.runs:
                            if r.math:
                                yield r.text, it.line
