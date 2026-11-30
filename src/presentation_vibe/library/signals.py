"""Signals as pictures: waveforms, impulse responses, discrete convolution."""

from __future__ import annotations

import numpy as np
from manim import Line, VGroup, VMobject


def waveform(samples: np.ndarray, width: float, height: float, color: str,
             stroke_width: float = 3.0) -> VMobject:
    """A 1-D signal as a polyline, ``width`` x ``height`` units, centred on the origin.

    Amplitudes are normalised to the peak, so 0 is the vertical centre.
    """
    y = np.asarray(samples, dtype=float)
    if y.ndim == 2:  # (t, y) columns
        y = y[:, 1]
    peak = np.abs(y).max() or 1.0
    x = np.linspace(-width / 2, width / 2, len(y))
    pts = np.column_stack([x, y / peak * height / 2, np.zeros_like(x)])
    curve = VMobject(stroke_color=color, stroke_width=stroke_width)
    curve.set_points_as_corners(pts)
    return curve


def peaks(samples: np.ndarray, n: int) -> np.ndarray:
    """Reduce a signal to ``n`` values: per bin, the sample with the largest magnitude."""
    y = np.asarray(samples, dtype=float)
    if len(y) <= n:
        return y
    bins = np.array_split(y, n)
    return np.array([b[np.argmax(np.abs(b))] for b in bins])


def stems(samples: np.ndarray, width: float, height: float, color: str,
          stroke_width: float = 3.0, max_stems: int = 160) -> VGroup:
    """A sparse signal (e.g. an impulse response) as vertical stems from a baseline.

    Long signals are reduced to ``max_stems`` stems with :func:`peaks`, so a room impulse
    response keeps its direct sound and strongest reflections.
    """
    y = np.asarray(samples, dtype=float)
    if y.ndim == 2:
        y = y[:, 1]
    y = peaks(y, max_stems)
    peak = np.abs(y).max() or 1.0
    x = np.linspace(-width / 2, width / 2, len(y))
    return VGroup(*[Line([xi, 0, 0], [xi, yi / peak * height, 0], color=color,
                         stroke_width=stroke_width) for xi, yi in zip(x, y) if abs(yi) > 1e-3 * peak])


def convolve(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    """Full discrete convolution, normalised to a peak of 1."""
    s = np.convolve(np.asarray(x, float), np.asarray(h, float))
    return s / (np.abs(s).max() or 1.0)


class Box:
    """Maps data (x, y) into a box of the canvas region: (centre x, centre y, width, height).

    ``x_range`` / ``y_range`` are the data limits at the box edges::

        box = Box(canvas, (0.5, 0.7, 0.8, 0.3), x_range=(0, 1), y_range=(-1, 1))
        canvas.play(Create(curve(box, t, np.sin(2 * np.pi * t), th.accent)))
    """

    def __init__(self, canvas, box: tuple[float, float, float, float],
                 x_range: tuple[float, float] = (0.0, 1.0), y_range: tuple[float, float] = (-1.0, 1.0)):
        cx, cy, w, h = box
        r = canvas.region
        self.width, self.height = r.width * w, r.height * h
        c = canvas.point(cx, cy)
        self.left, self.bottom = c[0] - self.width / 2, c[1] - self.height / 2
        self.x_range, self.y_range = x_range, y_range

    def x(self, x):
        x0, x1 = self.x_range
        return self.left + (np.asarray(x, float) - x0) / (x1 - x0) * self.width

    def y(self, y):
        y0, y1 = self.y_range
        return self.bottom + (np.asarray(y, float) - y0) / (y1 - y0) * self.height

    def p(self, x: float, y: float) -> np.ndarray:
        """The scene point of data point (x, y)."""
        return np.array([float(self.x(x)), float(self.y(y)), 0.0])

    def axis(self, color: str, stroke_width: float = 1.5, at: float = 0.0) -> Line:
        """The horizontal line y = ``at`` across the box."""
        return Line(self.p(self.x_range[0], at), self.p(self.x_range[1], at), color=color,
                    stroke_width=stroke_width)


def curve(box: Box, x: np.ndarray, y: np.ndarray, color: str, stroke_width: float = 3.0) -> VMobject:
    """y(x) as a polyline through ``box`` (values outside its y range are clipped)."""
    y = np.clip(np.asarray(y, float), *sorted(box.y_range))
    pts = np.column_stack([box.x(x), box.y(y), np.zeros(len(y))])
    c = VMobject(stroke_color=color, stroke_width=stroke_width)
    c.set_points_as_corners(pts)
    return c


def fill_to_zero(box: Box, x: np.ndarray, y: np.ndarray, pos_color: str, neg_color: str,
                 opacity: float = 0.4) -> VGroup:
    """The area between y(x) and zero, as filled strips: ``pos_color`` above, ``neg_color`` below."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    out = VGroup()
    sign = np.sign(y)
    start = 0
    for i in range(1, len(y) + 1):
        if i == len(y) or sign[i] != sign[start]:
            xs, ys = x[start:i + (i < len(y))], y[start:i + (i < len(y))]
            if len(xs) >= 2 and sign[start] != 0:
                pts = [box.p(xs[0], 0), *[box.p(a, b) for a, b in zip(xs, ys)], box.p(xs[-1], 0)]
                poly = VMobject(stroke_width=0).set_points_as_corners(pts + [pts[0]])
                poly.set_fill(pos_color if sign[start] > 0 else neg_color, opacity=opacity)
                out.add(poly)
            start = i
    return out
