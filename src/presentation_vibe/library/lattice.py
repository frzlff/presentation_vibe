"""Spring-mass lattices as pictures: a 1D chain, its continuum limit and a 2D scalar grid.

Every model is solved exactly by its normal modes (no time stepping, so any frame can be
drawn at any time), and scaled so that the long-wave speed is c = 1: a wave crosses the
domain [0, 1] in one time unit, whatever the number of masses. Refining a chain therefore
keeps the wave speed and converges to the wave equation u_tt = u_xx (:class:`String`)::

    chain = Chain(12, ends=("fixed", "fixed"))
    chain.set_initial(np.exp(-((chain.x - 0.3) / 0.08) ** 2))
    pic = ChainPicture(canvas, chain, motion="transverse")
    canvas.play(FadeIn(pic.group))
    canvas.play(pic.t.animate(rate_func=linear).set_value(2.0), run_time=5)   # 2 time units

``Grid`` / ``GridPicture`` do the same for a square scalar lattice (a drumhead: every node
moves out of the plane), drawn in an oblique view.
"""

from __future__ import annotations

from typing import Callable

import numpy as np
from manim import (
    DOWN,
    UP,
    Circle,
    DashedLine,
    Line,
    ManimColor,
    ValueTracker,
    VGroup,
    VMobject,
    always_redraw,
    interpolate_color,
)

ENDS = ("fixed", "free")


# ---- models ------------------------------------------------------------------------------
class _Modal:
    """u(t) = Phi (A cos(w t) + B sin(w t) / w) * exp(-sigma t), Phi M-orthonormal."""

    x: np.ndarray
    w: np.ndarray
    phi: np.ndarray
    weight: np.ndarray  # mass (chain) or quadrature weight (string) per point
    sigma: np.ndarray

    def set_initial(self, u0: np.ndarray, v0: np.ndarray | None = None) -> None:
        """Initial displacement ``u0`` and velocity ``v0`` (default 0) at the points ``x``."""
        u0 = np.broadcast_to(np.asarray(u0, float), self.x.shape)
        v0 = np.zeros_like(u0) if v0 is None else np.broadcast_to(np.asarray(v0, float), self.x.shape)
        self.A = self.phi.T @ (self.weight * u0)
        self.B = self.phi.T @ (self.weight * v0)

    def set_mode(self, k: int, amplitude: float = 1.0) -> None:
        """Start in mode ``k`` (1-based, lowest first), scaled to a peak of ``amplitude``."""
        self.A = np.zeros(len(self.w))
        self.B = np.zeros(len(self.w))
        self.A[k - 1] = amplitude / (np.abs(self.phi[:, k - 1]).max() or 1.0)

    def coefficients(self, t: float) -> np.ndarray:
        w = self.w
        with np.errstate(divide="ignore", invalid="ignore"):
            s = np.where(w > 1e-9, np.sin(w * t) / np.where(w > 1e-9, w, 1), t)
        return (self.A * np.cos(w * t) + self.B * s) * np.exp(-self.sigma * t)

    def displacement(self, t: float) -> np.ndarray:
        """Displacement of every point at time ``t``."""
        return self.phi @ self.coefficients(t)

    def mode_shape(self, k: int) -> np.ndarray:
        """Mode ``k`` (1-based) at the points, peak 1, positive where it first moves."""
        v = self.phi[:, k - 1]
        v = v / (np.abs(v).max() or 1.0)
        first = v[np.argmax(np.abs(v) > 1e-6)]
        return v if first >= 0 else -v

    def frequency(self, k: int) -> float:
        """Angular frequency of mode ``k`` (1-based)."""
        return float(self.w[k - 1])

    def _damp(self, damping: float) -> None:
        w1 = self.w[self.w > 1e-9]
        w1 = w1.min() if len(w1) else 1.0
        self.sigma = damping * (self.w / w1) ** 2  # viscous springs: decay grows with w^2


class Chain(_Modal):
    """A 1D chain of ``n`` masses on [0, 1], springs between neighbours (and to a fixed end's wall).

    Masses sit at x_i = i a, a = 1 / (n + 1). Uniform mass a and stiffness 1 / a make the
    long-wave speed c = a sqrt(K / m) = 1. ``ends``: "fixed" (a spring to a wall) or
    "free" (no spring), per end. ``mass`` (n values) and ``stiffness`` (n + 1 springs,
    wall-to-first first) are relative factors, e.g. a heavier second half for an
    interface. ``damping``: decay rate of the lowest mode; higher modes decay with w^2.
    """

    def __init__(self, n: int, ends: tuple[str, str] = ("fixed", "fixed"),
                 mass: np.ndarray | None = None, stiffness: np.ndarray | None = None,
                 damping: float = 0.0):
        if n < 1:
            raise ValueError("a chain needs at least one mass")
        if any(e not in ENDS for e in ends):
            raise ValueError(f"ends must be {ENDS}, got {ends}")
        self.n, self.ends = n, tuple(ends)
        self.a = 1.0 / (n + 1)
        self.x = np.arange(1, n + 1) * self.a
        m = self.a * (np.ones(n) if mass is None else np.asarray(mass, float))
        k = (np.ones(n + 1) if stiffness is None else np.asarray(stiffness, float)) / self.a
        k = k.copy()
        if ends[0] == "free":
            k[0] = 0.0
        if ends[1] == "free":
            k[n] = 0.0
        self.m, self.k = m, k
        K = np.zeros((n, n))
        for j in range(n + 1):  # spring j joins mass j-1 and mass j (walls at -1 and n)
            if j - 1 >= 0:
                K[j - 1, j - 1] += k[j]
            if j < n:
                K[j, j] += k[j]
            if 0 <= j - 1 and j < n:
                K[j - 1, j] -= k[j]
                K[j, j - 1] -= k[j]
        self.K = K
        s = 1 / np.sqrt(m)
        w2, V = np.linalg.eigh(s[:, None] * K * s[None, :])
        self.w = np.sqrt(np.clip(w2, 0, None))
        self.phi = s[:, None] * V  # Phi^T M Phi = I
        self.weight = m
        self._damp(damping)
        self.set_initial(np.zeros(n))


class String(_Modal):
    """The continuum limit of :class:`Chain`: the wave equation u_tt = u_xx on [0, 1].

    Same ends (fixed: u = 0, free: u_x = 0), solved by its first ``modes`` standing waves
    on ``points`` sample points; with the chain's initial data it is the curve the chain
    converges to as it is refined.
    """

    def __init__(self, ends: tuple[str, str] = ("fixed", "fixed"), points: int = 401,
                 modes: int = 160, damping: float = 0.0):
        if any(e not in ENDS for e in ends):
            raise ValueError(f"ends must be {ENDS}, got {ends}")
        self.ends = tuple(ends)
        self.x = np.linspace(0, 1, points)
        k = np.arange(modes, dtype=float)
        left_fixed, right_fixed = ends[0] == "fixed", ends[1] == "fixed"
        if left_fixed and right_fixed:
            kk, f = k + 1, np.sin
        elif not left_fixed and not right_fixed:
            kk, f = k, np.cos
        else:
            kk, f = k + 0.5, np.sin if left_fixed else np.cos
        self.w = kk * np.pi
        self.phi = f(np.outer(self.x, self.w))
        dx = np.gradient(self.x)
        dx[0] = dx[-1] = dx[1] / 2
        norms = np.sqrt((self.phi ** 2 * dx[:, None]).sum(axis=0))
        self.phi = self.phi / norms
        self.weight = dx
        self._damp(damping)
        self.set_initial(np.zeros_like(self.x))


class Grid(_Modal):
    """A square scalar lattice of ``n`` x ``n`` masses, fixed at the border (a drumhead).

    Each node carries one number (its height); springs join grid neighbours. Scaled like
    :class:`Chain` (c = 1 on the unit square). Initial data are (n, n) arrays.
    """

    def __init__(self, n: int, damping: float = 0.0):
        self.n = n
        self.a = 1.0 / (n + 1)
        x = np.arange(1, n + 1) * self.a
        self.x = x
        self.X, self.Y = np.meshgrid(x, x, indexing="ij")
        k = np.arange(1, n + 1)
        self.phi1 = np.sqrt(2 * self.a) * np.sin(np.pi * np.outer(x, k))  # orthonormal columns
        lam = (4 / self.a ** 2) * np.sin(k * np.pi * self.a / 2) ** 2
        self.W = np.sqrt(lam[:, None] + lam[None, :])
        w_min = self.W.min()
        self.Sigma = damping * (self.W / w_min) ** 2
        self.A = np.zeros((n, n))
        self.B = np.zeros((n, n))

    def set_initial(self, u0: np.ndarray, v0: np.ndarray | None = None) -> None:
        p = self.phi1
        self.A = p.T @ np.asarray(u0, float) @ p
        self.B = np.zeros_like(self.A) if v0 is None else p.T @ np.asarray(v0, float) @ p

    def displacement(self, t: float) -> np.ndarray:
        W = self.W
        q = (self.A * np.cos(W * t) + self.B * np.sin(W * t) / W) * np.exp(-self.Sigma * t)
        return self.phi1 @ q @ self.phi1.T

    def tap(self, at: tuple[float, float] = (0.5, 0.5), width: float = 0.06,
            strength: float = 1.0) -> None:
        """Start at rest and hit the grid: a Gaussian velocity kick centred at ``at``."""
        v0 = strength * np.exp(-((self.X - at[0]) ** 2 + (self.Y - at[1]) ** 2) / (2 * width ** 2))
        self.set_initial(np.zeros_like(v0), v0)


# ---- pictures ----------------------------------------------------------------------------
def zigzag(p: np.ndarray, q: np.ndarray, coils: int = 5, amplitude: float = 0.1) -> np.ndarray:
    """Corner points of a spring from ``p`` to ``q``: straight ends, ``coils`` zigzags between."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    d = q - p
    length = np.linalg.norm(d[:2]) or 1e-9
    u = d / length
    nrm = np.array([-u[1], u[0], 0.0])
    pts = [p, p + d * 0.15]
    m = 2 * coils
    for i in range(m):
        f = 0.15 + 0.7 * (i + 0.5) / m
        pts.append(p + d * f + nrm * amplitude * (1 if i % 2 == 0 else -1))
    pts += [p + d * 0.85, q]
    return np.array(pts)


class ChainPicture:
    """Draws a :class:`Chain` in a box of the region; ``t`` (a ValueTracker) is the time.

    ``motion``: "transverse" (masses move up and down, like a string) or "longitudinal"
    (along the chain, like sound). Masses glow in the accent colour with their displacement; springs are
    zigzags (plain lines for long chains); a fixed end is a hatched wall. ``box`` is
    (centre x, centre y, width, height) as region fractions; displacements of size
    ``amplitude`` reach the top of the box (transverse) or 0.45 of a spacing (longitudinal).
    ``string`` (optional) is a :class:`String` drawn as a curve over the chain (transverse).
    """

    def __init__(self, canvas, chain: Chain, motion: str = "transverse",
                 box: tuple[float, float, float, float] = (0.5, 0.55, 0.9, 0.5),
                 amplitude: float = 1.0, string: String | None = None):
        self.canvas, self.chain, self.motion, self.string = canvas, chain, motion, string
        th = self.theme = canvas.theme
        r = canvas.region
        cx, cy, w, h = box
        self.width, self.height = r.width * w, r.height * h
        self.left = canvas.point(cx, cy)[0] - self.width / 2
        self.base = canvas.point(cx, cy)[1]
        self.amplitude = amplitude
        self.t = ValueTracker(0.0)
        self.highlight: set[int] = set()
        spacing = chain.a * self.width
        self.radius = float(np.clip(spacing * 0.28, 0.035, 0.17))
        rel = chain.m / chain.m.min()  # heavier beads are drawn larger (radius ~ mass^(1/3))
        self.radii = self.radius * np.minimum(rel ** (1 / 3), 1.8)
        self.coils = 4 if spacing > 0.9 else 3
        self.spring_amp = float(min(0.11, spacing * 0.16))
        self.plain = spacing < 0.32
        self.rest = DashedLine([self.x_of(0), self.base, 0], [self.x_of(1), self.base, 0],
                               color=th.grid, stroke_width=th.stroke_width * 0.3, dash_length=0.08)
        self.walls = VGroup(*[self._wall(e) for e in (0, 1) if chain.ends[e] == "fixed"])
        self.body = always_redraw(self._body_now)
        self.curve = always_redraw(self._curve_now) if string is not None else None
        self.group = VGroup(self.walls, self.body)

    # geometry
    def x_of(self, x: float) -> float:
        return self.left + x * self.width

    def positions(self, t: float | None = None) -> np.ndarray:
        """Screen positions of the masses at time ``t`` (default: now)."""
        u = self.chain.displacement(self.t.get_value() if t is None else t) / self.amplitude
        x = np.array([self.x_of(v) for v in self.chain.x])
        y = np.full_like(x, self.base)
        if self.motion == "transverse":
            y = y + u * self.height / 2
        else:
            x = x + u * 0.45 * self.chain.a * self.width
        return np.column_stack([x, y, np.zeros_like(x)])

    def _wall(self, end: int) -> VGroup:
        th = self.theme
        x = self.x_of(end)
        hgt = min(self.height * 0.5, 0.9)
        wall = VGroup(Line([x, self.base - hgt / 2, 0], [x, self.base + hgt / 2, 0], color=th.muted,
                           stroke_width=th.stroke_width * 0.6))
        sign = -1 if end == 0 else 1
        for y in np.linspace(self.base - hgt / 2, self.base + hgt / 2, 6)[1:]:
            wall.add(Line([x, y, 0], [x + sign * 0.12, y - 0.12, 0], color=th.muted,
                          stroke_width=th.stroke_width * 0.4))
        return wall

    def _body_now(self) -> VGroup:
        th, ch = self.theme, self.chain
        pos = self.positions()
        u = np.abs(ch.displacement(self.t.get_value())) / self.amplitude
        anchors = []
        if ch.ends[0] == "fixed":
            anchors.append((np.array([self.x_of(0), self.base, 0]), pos[0]))
        anchors += [(pos[i], pos[i + 1]) for i in range(ch.n - 1)]
        if ch.ends[1] == "fixed":
            anchors.append((pos[-1], np.array([self.x_of(1), self.base, 0])))
        springs = VGroup()
        for p, q in anchors:
            s = VMobject(stroke_color=th.muted, stroke_width=th.stroke_width * 0.45)
            if self.plain:
                s.set_points_as_corners([p, q])
            else:
                s.set_points_as_corners(zigzag(p, q, self.coils, self.spring_amp))
            springs.add(s)
        bg, accent = ManimColor(th.background), ManimColor(th.accent)
        masses = VGroup()
        for i, p in enumerate(pos):
            c = Circle(radius=self.radii[i], stroke_color=th.text, stroke_width=th.stroke_width * 0.45)
            c.set_fill(interpolate_color(bg, accent, float(min(1.0, u[i]))), opacity=1)
            if i in self.highlight:
                c.set_stroke(th.accent_alt, width=th.stroke_width * 0.9)
            masses.add(c.move_to(p))
        return VGroup(springs, masses)

    def _curve_now(self) -> VMobject:
        th, s = self.theme, self.string
        u = s.displacement(self.t.get_value()) / self.amplitude
        pts = np.column_stack([[self.x_of(v) for v in s.x], self.base + u * self.height / 2,
                               np.zeros_like(s.x)])
        curve = VMobject(stroke_color=th.accent_alt, stroke_width=th.stroke_width * 0.7)
        curve.set_points_as_corners(pts)
        return curve

    def annotations(self, which: tuple[str, ...] = ("m", "K", "a")) -> VGroup:
        """Labels m, K and a (or only those in ``which``) on the resting chain (as in a
        textbook figure)."""
        th, canvas, ch = self.theme, self.canvas, self.chain
        pos = self.positions(0.0)
        i = min(ch.n - 2, max(0, ch.n // 2 - 1))
        size = th.size_small * 1.3
        m = canvas.tex("m", color=th.muted, size=size).next_to(pos[i], UP, buff=self.radius + 0.1)
        mid = (pos[i] + pos[i + 1]) / 2
        k = canvas.tex("K", color=th.muted, size=size).next_to(mid, UP, buff=self.spring_amp + 0.12)
        y = self.base - self.radius - 0.35
        x0, x1 = pos[0][0], pos[1][0]
        a_line = VGroup(*[Line(p, q, color=th.muted, stroke_width=2) for p, q in (
            ([x0, y, 0], [x1, y, 0]), ([x0, y - 0.08, 0], [x0, y + 0.08, 0]),
            ([x1, y - 0.08, 0], [x1, y + 0.08, 0]))])
        a = canvas.tex("a", color=th.muted, size=size).next_to(a_line, DOWN, buff=0.08)
        parts = {"m": [m], "K": [k], "a": [a_line, a]}
        return VGroup(*[o for name in ("m", "K", "a") if name in which for o in parts[name]])


def time_trace(times: np.ndarray, values: np.ndarray, t_now: Callable[[], float],
               box: tuple[float, float, float, float], color: str, stroke_width: float,
               amplitude: float = 1.0) -> VMobject:
    """A trace of ``values`` over ``times`` that grows up to ``t_now()``, drawn in ``box``.

    ``box`` = (left, baseline y, width, half height) in scene units. Use with
    ``always_redraw(lambda: time_trace(...))`` for a "sensor" signal recorded live.
    """
    left, base, width, half = box
    tn = t_now()
    mask = times <= tn + 1e-9
    curve = VMobject(stroke_color=color, stroke_width=stroke_width)
    if mask.sum() < 2:
        curve.set_points_as_corners([[left, base, 0], [left + 1e-4, base, 0]])
        return curve
    span = times[-1] - times[0] or 1.0
    x = left + (times[mask] - times[0]) / span * width
    y = base + np.clip(values[mask] / amplitude, -1, 1) * half
    curve.set_points_as_corners(np.column_stack([x, y, np.zeros_like(x)]))
    return curve


class GridPicture:
    """Draws a :class:`Grid` in an oblique view: rest plane receding, heights up.

    Nodes are dots coloured by height (accent up, second accent down, background at rest), springs thin
    lines between neighbours. ``box`` = (centre x, centre y, width, height) as region
    fractions; heights of size ``amplitude`` rise a quarter of the box height.
    """

    def __init__(self, canvas, grid: Grid, box: tuple[float, float, float, float] = (0.5, 0.5, 0.8, 0.8),
                 amplitude: float = 1.0, tilt: float = 0.42, skew: float = 0.45):
        self.canvas, self.grid = canvas, grid
        self.theme = canvas.theme
        r = canvas.region
        cx, cy, w, h = box
        self.w, self.h = r.width * w, r.height * h
        self.c = canvas.point(cx, cy)
        self.amplitude, self.tilt, self.skew = amplitude, tilt, skew
        # depth axis: each row recedes up and to the right; scale so the plane fills the box
        self.unit = min(self.w / (1 + skew), self.h * 0.65 / tilt)  # heights use the rest
        self.t = ValueTracker(0.0)
        self.body = always_redraw(self._now)
        self.group = VGroup(self.body)

    def project(self, X: np.ndarray, Y: np.ndarray, U: np.ndarray) -> np.ndarray:
        u = self.unit
        sx = self.c[0] + ((X - 0.5) + self.skew * (Y - 0.5)) * u
        sy = self.c[1] + (self.tilt * (Y - 0.5)) * u + U / self.amplitude * self.h * 0.25
        return np.stack([sx, sy, np.zeros_like(sx)], axis=-1)

    def node(self, i: int, j: int, t: float | None = None) -> np.ndarray:
        """Screen position of node (i, j) at time ``t`` (default now)."""
        U = self.grid.displacement(self.t.get_value() if t is None else t)
        return self.project(self.grid.X, self.grid.Y, U)[i, j]

    def _now(self) -> VGroup:
        th, g = self.theme, self.grid
        U = g.displacement(self.t.get_value())
        P = self.project(g.X, g.Y, U)
        n = g.n
        lines = VGroup()
        for i in range(n):
            a = VMobject(stroke_color=th.grid, stroke_width=th.stroke_width * 0.35)
            a.set_points_as_corners(P[i, :, :])
            b = VMobject(stroke_color=th.grid, stroke_width=th.stroke_width * 0.35)
            b.set_points_as_corners(P[:, i, :])
            lines.add(a, b)
        bg, up, down = ManimColor(th.background), ManimColor(th.accent), ManimColor(th.accent_alt)
        dots = VGroup()
        rad = float(np.clip(self.unit * g.a * 0.16, 0.025, 0.07))
        # far rows first, so near dots are drawn on top
        for j in range(n - 1, -1, -1):
            for i in range(n):
                v = float(np.clip(U[i, j] / self.amplitude, -1, 1))
                col = interpolate_color(bg, up if v > 0 else down, min(1.0, abs(v) * 1.6))
                d = Circle(radius=rad, stroke_color=th.muted, stroke_width=1.2)
                d.set_fill(col, opacity=1).move_to(P[i, j])
                dots.add(d)
        return VGroup(lines, dots)


__all__ = ["Chain", "String", "Grid", "ChainPicture", "GridPicture", "zigzag", "time_trace",
           "ENDS"]
