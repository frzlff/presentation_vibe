"""Builder: deck items -> manim-slides scenes. One scene per presentation slide.

Each item (title slide, divider, content slide) becomes its own ``Slide`` scene named
``S_<hash>``; the hash covers everything that affects its pixels, so unchanged slides are
never re-rendered (see :mod:`presentation_vibe.render`).

Inside a content slide, elements play in document order:

* elements without ``anim=`` fade in together (grouped until the next animated element);
* an element with ``anim=`` plays its entrance on its own;
* ``. . .`` is a click; a ```math derivation clicks between steps;
* widgets and described animations get a :class:`~presentation_vibe.canvas.Canvas` on their
  region and decide their own beats.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

from manim import (
    DOWN,
    LEFT,
    Create,
    DashedVMobject,
    FadeIn,
    ManimColor,
    Rectangle,
    TransformMatchingShapes,
    VGroup,
    Write,
)
from manim_slides import Slide as ManimSlide

from . import (
    described,
    manim_setup,  # noqa: F401  (before any manim object is created)
)
from .canvas import Canvas
from .diagnostics import DeckError, Diagnostic, Diagnostics
from .elements import BuildCtx, picture, place_slide
from .layouts.base import FRAME_H, FRAME_W
from .master import get_master
from .model import Deck, Divider, Slide
from .paths import resolve_asset
from .registry import ANIMATIONS, LAYOUTS, WIDGETS
from .structure import load
from .theme import get_theme, register_fonts

PACKAGE_DIR = Path(__file__).parent


# ---- cache keys -------------------------------------------------------------------------

def _file_hash(path: Path) -> str:
    if path.is_dir():
        return "".join(_file_hash(p) for p in sorted(path.rglob("*")) if p.is_file()
                       and "__pycache__" not in p.parts)
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else "missing"


def package_hash() -> str:
    """Hash of the renderer's own code: code changes re-render."""
    h = hashlib.sha256()
    for p in sorted(PACKAGE_DIR.rglob("*.py")):
        if "lsp" not in p.relative_to(PACKAGE_DIR).parts:
            h.update(p.read_bytes())
    return h.hexdigest()


def referenced_files(deck: Deck, item) -> list[Path]:
    refs = []
    if item.background:
        refs.append(item.background.src)
    files = [resolve_asset(r, deck.deck_dir) for r in refs]
    if isinstance(item, Slide):
        for e in item.elements:
            if e.kind in ("image", "audio"):
                files.append(resolve_asset(e.src, deck.deck_dir))
            elif e.kind == "widget" and e.name in WIDGETS:
                from .widgets.base import asset_fields

                try:
                    params = WIDGETS[e.name].Params.model_validate(e.params)
                    files += [resolve_asset(r, deck.deck_dir) for _, r in asset_fields(params)]
                except Exception:  # noqa: BLE001 - invalid params are reported by check
                    pass
            elif e.kind == "animate":
                files.append(described.anim_dir(deck, e.id, e.proprietary))
                files += described.scene_assets(deck, e.id, e.proprietary)
    return files


def theme_hash(deck: Deck) -> str:
    """Hash of the deck's theme folder (theme.py, master.py, logo, fonts)."""
    return _file_hash(get_theme(deck.meta.theme).directory)


def item_key(deck: Deck, item, quality: str, draft: bool, pkg: str | None = None) -> str:
    h = hashlib.sha256()
    h.update(item.model_dump_json().encode())  # incl. number: the footer shows "N / total"
    h.update(str(deck.total).encode())
    h.update(deck.meta.model_dump_json().encode())  # theme, LaTeX packages
    h.update(f"{quality}|{draft}|{pkg or package_hash()}|{theme_hash(deck)}".encode())
    for f in referenced_files(deck, item):
        h.update(_file_hash(f).encode())
    return h.hexdigest()


TITLE_KEY = "__title__"
END_KEY = "__end__"


def describe(item) -> str:
    """How progress and error messages name a scene's item."""
    if item == TITLE_KEY:
        return "title slide"
    if item == END_KEY:
        return "end slide"
    return f"slide {item.number} \"{item.title}\""


# ---- scenes -----------------------------------------------------------------------------

def _background(scene, bg, deck: Deck, theme) -> None:
    path = resolve_asset(bg.src, deck.deck_dir)
    mob = picture(path, bg.opacity)
    if path.suffix.lower() == ".svg":
        s = min(FRAME_W / mob.width, FRAME_H / mob.height) * 0.9  # vector art: contain
    else:
        s = max(FRAME_W / mob.width, FRAME_H / mob.height)  # photos: cover the frame
    mob.scale(s).move_to([0, 0, 0])
    scene.add(mob)


def build_divider(scene, deck: Deck, d: Divider, theme, master) -> None:
    if d.background:
        _background(scene, d.background, deck, theme)
    master.divider(scene, d)
    scene.add(master.footer(d.number, deck.total))


def _placeholder(canvas: Canvas, anim_id: str, description: str) -> None:
    r = canvas.region
    box = DashedVMobject(Rectangle(width=r.width, height=r.height, color=canvas.theme.muted,
                                   stroke_width=2), num_dashes=60).move_to(canvas.center)
    head = canvas.label(f"animation pending: {anim_id}", color=canvas.theme.accent)
    body = canvas.text(description, small=True, color=canvas.theme.muted, width=r.width * 0.8)
    VGroup(head, body).arrange(DOWN, buff=0.3, aligned_edge=LEFT).move_to(canvas.center)
    if body.height > r.height * 0.8:
        body.scale_to_fit_height(r.height * 0.8)
    canvas.play(Create(box), FadeIn(head), FadeIn(body), run_time=canvas.theme.t_fast)


def entrance_kind(e) -> str:
    """The element kind entrances are checked against (pictures split into svg / raster)."""
    if e.kind == "image":
        return "image:svg" if e.src.lower().endswith(".svg") else "image:raster"
    return e.kind


def _takes_slide_default(s: Slide, e) -> bool:
    if e.anim is not None or e.kind not in ("text", "quote", "formula", "image", "bullets"):
        return False
    if e.kind == "bullets" and any(item.anim for item in e.items):
        return False
    return entrance_kind(e) in ANIMATIONS[s.anim].applies_to


def entry_order(s: Slide) -> list:
    """The slide's elements in the order they enter.

    Document order, except with the slide default ``anim=none``: elements that take it come
    first within their click (between ``. . .``), so text written after an animation or
    widget is on screen while it plays. Derivations, audio and elements with their own
    ``anim=`` keep their place.
    """
    if s.anim != "none":
        return list(s.elements)
    out, first, rest = [], [], []
    for e in s.elements:
        if e.kind == "pause":
            out += first + rest + [e]
            first, rest = [], []
        else:
            (first if _takes_slide_default(s, e) else rest).append(e)
    return out + first + rest


def build_slide(scene, deck: Deck, s: Slide, theme, draft: bool = False) -> None:
    ctx = BuildCtx(deck, theme)
    layout = LAYOUTS[s.layout]()
    placement = place_slide(s, layout, ctx)
    if placement.problems:
        raise DeckError([Diagnostic("overflow", m, deck.path, line, hints=h)
                         for m, line, h in placement.problems])
    if s.background:
        _background(scene, s.background, deck, theme)
    if s.notes:
        scene.next_slide(notes=s.notes)
    scene.add(get_master(deck).footer(s.number, deck.total))
    if placement.title is not None:
        if layout.title_region:
            scene.play(Write(placement.title), run_time=theme.t_normal)
        else:
            scene.add(placement.title)

    pending = []
    played = {"n": 0}

    def play(*anims, **kw):
        scene.play(*anims, **kw)
        played["n"] += 1

    def flush():
        if pending:
            play(*[FadeIn(m) for m in pending], run_time=theme.t_fast)
            pending.clear()

    def enter(mob, anim_name, kind=None):
        # the slide's default applies only where that entrance works on the element
        if anim_name is None and s.anim and (
                kind is None or kind in ANIMATIONS[s.anim].applies_to):
            anim_name = s.anim
        if anim_name is None:
            pending.append(mob)
            return
        flush()
        anim = ANIMATIONS[anim_name]().make(mob, theme)
        if anim is None:
            scene.add(mob)
        else:
            play(anim)

    for e in entry_order(s):
        if e.kind == "pause":
            flush()
            scene.next_slide()
            continue
        if e.kind == "column_break":
            continue
        if e.kind == "audio":
            flush()
            scene.add_sound(str(resolve_asset(e.src, deck.deck_dir)))
            continue
        p = placement.by_element[id(e)]
        if e.kind == "bullets":
            for item, mob in p.parts:
                enter(mob, item.anim or e.anim, "bullets")
        elif e.kind == "derivation":
            enter(p.steps[0], e.anim, "derivation")
            for prev, nxt in zip(p.steps, p.steps[1:]):
                flush()
                scene.next_slide()
                if e.mode == "transform":
                    play(TransformMatchingShapes(prev, nxt), run_time=theme.t_normal)
                else:
                    play(Write(nxt), run_time=theme.t_normal)
        elif e.kind in ("widget", "animate"):
            flush()
            canvas = Canvas(scene, theme, p.rect, deck.deck_dir, ctx.tex_template)
            if e.kind == "widget":
                cls = WIDGETS[e.name]
                cls(cls.Params.model_validate(e.params)).animate(canvas)
            else:
                st = described.status_of(deck, s, e)
                if st.state == "up-to-date":
                    described.load_scene(st.directory)(canvas)
                elif draft:
                    _placeholder(canvas, e.id, e.description)
                else:
                    raise DeckError([Diagnostic(f"animate-{st.state}" if st.state != "up-to-date"
                                                else "render", f"animation '{e.id}' is {st.state}",
                                                deck.path, e.line)])
            played["n"] += 1
        else:
            enter(p.mob, e.anim, entrance_kind(e))
            if p.credit is not None:
                enter(p.credit, None)  # fades in with the picture's next flush
    flush()
    if not played["n"]:
        scene.wait(0.1)


def build_item(scene, deck: Deck, item, draft: bool = False) -> None:
    theme = get_theme(deck.meta.theme)
    register_fonts()
    master = get_master(deck)
    scene.camera.background_color = ManimColor(theme.background)
    if item == TITLE_KEY:
        master.title(scene)
    elif item == END_KEY:
        master.end(scene)
    elif isinstance(item, Divider):
        build_divider(scene, deck, item, theme, master)
    else:
        build_slide(scene, deck, item, theme, draft)
    scene.wait(0.1)  # the final frame must show the end state (manim renders t in [0, T))


def plan(deck: Deck, quality: str, draft: bool, pkg: str | None = None) -> list[tuple[str, object]]:
    """(scene name, item) in presentation order. Names are content hashes.

    ``pkg`` pins the code hash (default: the code as it is now). A build pins it for its
    manim subprocesses, so editing the code during a build cannot rename its scenes.
    """
    pkg = pkg or package_hash()
    out = []
    items: list = (([TITLE_KEY] if deck.meta.title_slide else []) + list(deck.items)
                   + ([END_KEY] if deck.meta.end_slide else []))
    for item in items:
        if item in (TITLE_KEY, END_KEY):
            h = hashlib.sha256(f"{item}|{deck.meta.model_dump_json()}|{quality}|{pkg}"
                               f"|{theme_hash(deck)}".encode())
            key = h.hexdigest()
        else:
            key = item_key(deck, item, quality, draft, pkg)
        out.append((f"S_{key[:16]}", item))
    return out


def scene_classes(deck_path: str, quality: str = "h", draft: bool = False,
                  module: str = __name__, pkg: str | None = None) -> dict[str, type]:
    """Scene classes for ``manim render`` (used by the generated target/<deck>/scenes.py).

    ``module`` must be the caller's ``__name__``: manim only collects scene classes defined
    in the file it renders. ``pkg``: the code hash the build planned with (see :func:`plan`).
    """
    deck, diags, _ = load(Path(deck_path))
    if deck is None or diags.errors:
        raise DeckError(diags)
    classes = {}
    for name, item in plan(deck, quality, draft, pkg):
        def construct(self, _item=item):
            try:
                build_item(self, deck, _item, draft)
            except BaseException:  # manim hangs on exceptions (its writer thread never stops)
                import os
                import sys
                import traceback

                traceback.print_exc()
                sys.stderr.flush()
                sys.stdout.flush()
                os._exit(1)
        # wait_time_between_slides: manim renders t in [0, T), so without a short wait the
        # frame a slide stops on is never the animation's final state
        # max_duration_before_split_reverse=None: manim-slides otherwise reverses segments
        # longer than 4 s with a forked multiprocessing Pool, which deadlocks next to
        # manim's threads
        classes[name] = type(name, (ManimSlide,), {"construct": construct, "__module__": module,
                                                   "wait_time_between_slides": 0.1,
                                                   "max_duration_before_split_reverse": None})
    return classes


def measure_deck(deck: Deck) -> Diagnostics:
    """Lay out every content slide without rendering; report overflow (used by check)."""
    from manim import tempconfig

    from .paths import deck_target

    theme = get_theme(deck.meta.theme)
    register_fonts()
    diags = Diagnostics()
    ctx = BuildCtx(deck, theme)
    with tempconfig({"media_dir": str(deck_target(deck.path) / "media"), "verbosity": "CRITICAL"}):
        for s in deck.slides():
            if s.layout not in LAYOUTS:
                continue
            try:
                placement = place_slide(s, LAYOUTS[s.layout](), ctx)
            except Exception as err:  # noqa: BLE001 - surface any build error at its slide
                diags.append(Diagnostic("render", f"cannot lay out this slide: {err}", deck.path,
                                        s.line))
                continue
            for msg, line, hints in placement.problems:
                diags.append(Diagnostic("overflow", msg, deck.path, line, hints=hints))
    return diags

