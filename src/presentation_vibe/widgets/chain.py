"""chain: a 1D spring-mass chain in motion - pulses, reflections, modes, the continuum limit."""

from __future__ import annotations

from typing import Literal

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Create,
    DashedLine,
    FadeIn,
    FadeOut,
    Line,
    ReplacementTransform,
    VGroup,
    always_redraw,
    linear,
)
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..library.expr import check_expr, evaluate
from ..library.lattice import Chain as ChainModel
from ..library.lattice import ChainPicture, String, time_trace
from ..registry import WIDGETS
from .base import AssetPath, Widget, WidgetParams

End = Literal["fixed", "free"]


def _labels(annotate) -> tuple[str, ...]:
    return ("m", "K", "a") if annotate is True else tuple(annotate)


class Interface(BaseModel):
    model_config = ConfigDict(extra="forbid")
    at: float = Field(0.5, description="where the second medium starts (0..1)", gt=0, lt=1)
    mass: float = Field(4.0, description="mass of each bead there, relative to the first medium", gt=0)
    stiffness: float = Field(1.0, description="stiffness of each spring there, relative", gt=0)


class ChainParams(WidgetParams):
    masses: int = Field(12, description="number of beads", ge=2, le=200)
    refine: list[int] = Field(default_factory=list, description="further bead counts, one click "
                              "each: the chain is rebuilt finer (beads lighter, springs stiffer, same "
                              "wave speed) and played again; with continuum, it closes in on the curve")
    motion: Literal["transverse", "longitudinal"] = Field(
        "transverse", description="beads move across the chain (a string) or along it (sound)")
    ends: End | tuple[End, End] = Field("fixed", description="fixed (tied to a wall) or free, "
                                        "for both ends or [left, right]")
    initial: str = Field("exp(-((x - 0.3) / 0.08)**2)", description="initial displacement, a "
                         "numpy expression of x in [0, 1] (peak about 1)")
    direction: Literal["both", "right", "left"] = Field(
        "both", description="released from rest (splits into two halves) or launched as one "
        "pulse travelling right / left")
    modes: list[int] = Field(default_factory=list, description="instead of initial: one click "
                             "per normal mode (1 = lowest), the chain swings in that mode")
    run: list[float] = Field([2.0], description="one click each: how long time runs, in crossing "
                             "times (1 = a wave travels the whole chain); for modes, in periods "
                             "of mode 1")
    seconds: float = Field(3.0, description="seconds on screen per crossing time", gt=0)
    continuum: bool = Field(False, description="draw the wave-equation solution with the same "
                            "start as a second-accent curve over the beads (transverse only)")
    interface: Interface | None = Field(None, description="a second medium from 'at' to the right "
                                        "(heavier beads / stiffer springs): part of a pulse is "
                                        "reflected there, an echo")
    sensor: int | None = Field(None, description="bead (1 = leftmost) whose motion is recorded "
                               "as a signal below the chain, like a microphone")
    sound: AssetPath | None = Field(None, description="audio played when the chain first moves "
                                    "(e.g. a derived chain_tone .wav)")
    annotate: bool | list[Literal["m", "K", "a"]] = Field(
        False, description="label bead mass m, spring K and spacing a first: true = all three, "
        "or a list such as [a] for only some of them")
    damping: float = Field(0.0, description="decay rate of the lowest mode; higher modes decay "
                           "faster (w^2)", ge=0)

    @model_validator(mode="after")
    def _consistent(self):
        if self.continuum and self.motion != "transverse":
            raise ValueError("continuum needs motion: transverse")
        if self.continuum and self.interface is not None:
            raise ValueError("continuum and interface cannot be combined (no single wave speed)")
        if self.modes and self.refine:
            raise ValueError("modes and refine cannot be combined")
        return self


@WIDGETS.register
class Chain(Widget):
    """A spring-mass chain: beads joined by springs, moving exactly as the lattice equations say.

    The chain is solved by its normal modes and scaled so a wave crosses it in one time
    unit whatever the number of beads; beads glow in the accent colour with their displacement. Released
    from ``initial`` it shows travelling pulses and their reflections (inverted at a fixed
    end, upright at a free one); with ``interface`` a second, heavier medium echoes part of
    the pulse; with ``modes`` it swings in its normal modes. ``refine`` rebuilds it with more,
    lighter beads and stiffer springs, and ``continuum`` draws the wave-equation solution it
    converges to. ``sensor`` records one bead's motion as a signal, the sound the lattice
    makes there.
    """

    name = "chain"
    Params = ChainParams
    beats = ["the chain appears at rest (with annotate: m, K, a or the chosen ones labelled)",
             "the beads take the initial shape (with continuum: the wave-equation curve too); "
             "with modes: the first mode's shape",
             "each run entry is one click: time runs (the sensor trace grows)",
             "each refine entry: one click rebuilds the chain finer in its initial shape, then "
             "its run clicks follow",
             "with modes: each further mode is one click (shape, then it swings)"]

    def extra_checks(self):
        p, out = self.params, []
        err = check_expr(p.initial)
        if err:
            out.append(("initial", err))
        counts = [p.masses, *p.refine]
        if any(n < 2 or n > 200 for n in p.refine):
            out.append(("refine", "bead counts between 2 and 200"))
        if p.modes and max(p.modes) > p.masses:
            out.append(("modes", f"a chain of {p.masses} beads has modes 1..{p.masses}"))
        if p.sensor is not None and not 1 <= p.sensor <= min(counts):
            out.append(("sensor", f"a bead between 1 and {min(counts)}"))
        if any(r <= 0 for r in p.run):
            out.append(("run", "durations must be positive"))
        return out

    # ---- models -------------------------------------------------------------------------
    @property
    def end_pair(self) -> tuple[str, str]:
        e = self.params.ends
        return (e, e) if isinstance(e, str) else tuple(e)

    def model(self, n: int) -> ChainModel:
        p = self.params
        mass = stiffness = None
        if p.interface is not None:
            x = np.arange(1, n + 1) / (n + 1)
            mass = np.where(x >= p.interface.at, p.interface.mass, 1.0)
            xs = (np.arange(n + 1) + 0.5) / (n + 1)  # spring midpoints
            stiffness = np.where(xs >= p.interface.at, p.interface.stiffness, 1.0)
        chain = ChainModel(n, self.end_pair, mass=mass, stiffness=stiffness, damping=p.damping)
        if not p.modes:
            u0, v0 = self.start(chain.x)
            chain.set_initial(u0, v0)
        return chain

    def start(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        p = self.params
        u0 = np.broadcast_to(evaluate(p.initial, x=x), x.shape).astype(float)
        if p.direction == "both":
            return u0, np.zeros_like(u0)
        fine = np.linspace(0, 1, 2001)
        f = np.broadcast_to(evaluate(p.initial, x=fine), fine.shape)
        slope = np.interp(x, fine, np.gradient(f, fine))
        return u0, (-slope if p.direction == "right" else slope)

    def string(self) -> String | None:
        if not self.params.continuum:
            return None
        s = String(self.end_pair, damping=self.params.damping)
        s.set_initial(*self.start(s.x))
        return s

    # ---- animation ----------------------------------------------------------------------
    def animate(self, canvas):
        p, th = self.params, canvas.theme
        sensor_box = None
        chain_box = (0.5, 0.55, 0.92, 0.6)
        if p.sensor is not None:
            chain_box = (0.5, 0.7, 0.92, 0.42)
            sensor_box = (0.5, 0.2, 0.86, 0.22)
        if p.modes:
            self.animate_modes(canvas, chain_box, sensor_box)
            return
        string = self.string()
        amp = max(1e-6, float(np.abs(evaluate(p.initial, x=np.linspace(0, 1, 801))).max()))
        counts = [p.masses, *p.refine]
        t_total = sum(p.run)
        pic = ChainPicture(canvas, self.model(counts[0]), p.motion, chain_box, amp, string)
        trace, record = self.sensor(canvas, pic, sensor_box, t_total, amp)

        # beat 1: at rest
        rest_t = _Rest(pic)
        extras = [FadeIn(pic.rest)]
        if p.interface is not None:
            extras.append(FadeIn(self.interface_mark(canvas, pic)))
        if p.refine:
            label = canvas.label(f"{counts[0]} beads", color=th.muted)
            label.move_to(canvas.point(1, 1), aligned_edge=UP + RIGHT)
            extras.append(FadeIn(label))
        canvas.play(FadeIn(pic.walls), FadeIn(rest_t.body), *extras, run_time=th.t_normal)
        if record is not None:
            canvas.play(FadeIn(record), run_time=th.t_fast)
        if p.annotate:
            notes = pic.annotations(_labels(p.annotate))
            canvas.play(FadeIn(notes), run_time=th.t_normal)
        canvas.beat()
        if p.annotate:
            canvas.play(FadeOut(notes), run_time=th.t_fast)

        # beat 2: initial shape
        canvas.play(ReplacementTransform(rest_t.body, pic.body), run_time=th.t_normal)
        if string is not None:
            canvas.play(Create(pic.curve), run_time=th.t_normal)
        sounded = False
        for k, n in enumerate(counts):
            if k:
                canvas.beat()
                finer = ChainPicture(canvas, self.model(n), p.motion, chain_box, amp, string)
                finer.highlight = pic.highlight
                new_label = canvas.label(f"{n} beads", color=th.muted)
                new_label.move_to(canvas.point(1, 1), aligned_edge=UP + RIGHT)
                old_body = pic.body
                pic.body.clear_updaters()
                canvas.play(ReplacementTransform(old_body, finer.body),
                            ReplacementTransform(label, new_label), run_time=th.t_normal)
                label = new_label
                if string is not None:
                    canvas.remove(pic.curve)
                    canvas.add(finer.curve)
                pic = finer
                if trace is not None:
                    canvas.remove(trace)
                    trace, _ = self.sensor(canvas, pic, sensor_box, t_total, amp, axis=False)
            t = 0.0
            for dur in p.run:
                canvas.beat()
                if trace is not None:
                    canvas.add(trace)
                if p.sound and not sounded:
                    canvas.sound(p.sound)
                    sounded = True
                t += dur
                canvas.play(pic.t.animate(rate_func=linear).set_value(t), run_time=dur * p.seconds)

    def animate_modes(self, canvas, chain_box, sensor_box):
        p, th = self.params, canvas.theme
        chain = self.model(p.masses)
        pic = ChainPicture(canvas, chain, p.motion, chain_box, 1.0)
        rest = _Rest(pic)
        canvas.play(FadeIn(pic.walls), FadeIn(pic.rest), FadeIn(rest.body), run_time=th.t_normal)
        if p.annotate:
            notes = pic.annotations(_labels(p.annotate))
            canvas.play(FadeIn(notes), run_time=th.t_normal)
        current, label = rest.body, None
        w1 = chain.frequency(1)
        for k in p.modes:
            canvas.beat()
            chain.set_mode(k)
            pic.t.set_value(0.0)
            body = always_redraw(pic._body_now)
            pic.body = body
            ratio = chain.frequency(k) / w1
            text = f"mode {k}  ·  {ratio:.2f} × f1" if k > 1 else "mode 1  ·  f1"
            new_label = canvas.label(text, color=th.accent)
            new_label.move_to(canvas.point(0.5, 0.08 if sensor_box is None else 0.02))
            anims = [ReplacementTransform(current, body), FadeIn(new_label)]
            if label is not None:
                anims.append(FadeOut(label))
            if p.annotate and k == p.modes[0]:
                anims.append(FadeOut(notes))
            canvas.play(*anims, run_time=th.t_normal)
            label, current = new_label, body
            periods = p.run[0] if p.run else 2.0
            t_end = periods * 2 * np.pi / w1
            canvas.play(pic.t.animate(rate_func=linear).set_value(t_end), run_time=periods * p.seconds)
            body.clear_updaters()

    # ---- pieces -------------------------------------------------------------------------
    def sensor(self, canvas, pic: ChainPicture, box, t_total: float, amp: float, axis: bool = True):
        p, th = self.params, canvas.theme
        if p.sensor is None:
            return None, None
        i = p.sensor - 1
        pic.highlight = {i}
        times = np.linspace(0, t_total, 900)
        values = np.array([pic.chain.displacement(t)[i] for t in times])
        r = canvas.region
        cx, cy, w, h = box
        left = canvas.point(cx, cy)[0] - r.width * w / 2
        base = canvas.point(cx, cy)[1]
        half = r.height * h / 2
        geom = (left, base, r.width * w, half)
        scale = float(np.abs(values).max()) or amp  # the trace fills its strip, whatever the level
        trace = always_redraw(lambda: time_trace(times, values, pic.t.get_value, geom, th.accent,
                                                 th.stroke_width * 0.6, scale))
        record = None
        if axis:
            line = Line([left, base, 0], [left + r.width * w, base, 0], color=th.grid,
                        stroke_width=th.stroke_width * 0.4)
            name = canvas.label(f"sensor · bead {p.sensor}", color=th.accent_alt)
            name.next_to(line, DOWN, buff=0.12).align_to(line, LEFT)
            t_label = canvas.label("time", color=th.muted)
            t_label.next_to(line, DOWN, buff=0.12).align_to(line, RIGHT)
            record = VGroup(line, name, t_label)
        return trace, record

    def interface_mark(self, canvas, pic: ChainPicture):
        th, at = canvas.theme, self.params.interface.at
        x = pic.x_of(at)
        line = DashedLine([x, pic.base - pic.height * 0.5, 0], [x, pic.base + pic.height * 0.5, 0],
                          color=th.muted, stroke_width=th.stroke_width * 0.4, dash_length=0.08)
        a = canvas.label("medium 1", color=th.muted).next_to(line, LEFT, buff=0.25).align_to(line, UP)
        b = canvas.label("medium 2", color=th.muted).next_to(line, RIGHT, buff=0.25).align_to(line, UP)
        return VGroup(line, a, b)


class _Rest:
    """The chain's picture at rest (t fixed, no displacement), to morph from."""

    def __init__(self, pic: ChainPicture):
        chain = pic.chain
        saved = chain.A.copy(), chain.B.copy()
        chain.A, chain.B = np.zeros_like(saved[0]), np.zeros_like(saved[1])
        self.body = pic._body_now()
        chain.A, chain.B = saved


