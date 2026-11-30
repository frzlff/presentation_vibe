"""Library helpers, driven through a recording stand-in for the canvas (no rendering)."""

import numpy as np
import pytest
from manim import DOWN

from presentation_vibe.layouts.base import Rect
from presentation_vibe.library import convolution, equation, network, signals, wavelet
from presentation_vibe.library.expr import check_expr, evaluate
from presentation_vibe.theme import get_theme


class RecordingCanvas:
    """Canvas stand-in: real mobject helpers, recorded instead of rendered plays."""

    def __init__(self):
        from presentation_vibe.canvas import Canvas

        self._real = Canvas(scene=None, theme=get_theme("default"), region=Rect(-5, -3, 5, 3),
                            deck_dir=None)
        self.theme = self._real.theme
        self.plays = []

    def play(self, *anims, **kw):
        self.plays.append(anims)

    def __getattr__(self, name):
        return getattr(self._real, name)


def test_explain_term_marks_and_captions():
    canvas = RecordingCanvas()
    eq = canvas.tex(r"x(t) * r(t) = s(t)", isolate=["x(t)", "r(t)", "s(t)"])
    group = equation.explain_term(canvas, eq, "r(t)", "room impulse response", side=DOWN)
    mark, label = group
    assert mark.has_points() and label.get_top()[1] < equation.term(eq, "r(t)").get_bottom()[1]
    assert len(canvas.plays) == 1 and len(canvas.plays[0]) == 3
    equation.dismiss(canvas, eq, group)
    assert len(canvas.plays) == 2


def test_term_must_be_isolated():
    canvas = RecordingCanvas()
    eq = canvas.tex(r"a + b", isolate=["a"])
    with pytest.raises(KeyError, match="isolate"):
        equation.term(eq, "c")


def test_signals():
    w = signals.waveform(np.sin(np.linspace(0, 6, 100)), 4, 1, "#fff")
    assert abs(w.width - 4) < 1e-6 and w.height <= 1 + 1e-6
    s = signals.stems(np.array([1, 0, 0.5, 0]), 2, 1, "#fff")
    assert len(s) == 2
    long = np.zeros(5000)
    long[[10, 2000, 4000]] = [1.0, -0.6, 0.3]
    assert len(signals.stems(long, 2, 1, "#fff", max_stems=50)) == 3
    assert list(signals.peaks(np.array([0.1, -0.9, 0.2, 0.3]), 2)) == [-0.9, 0.3]
    c = signals.convolve([1, 0, 0], [1, 0.5])
    assert np.allclose(c, [1, 0.5, 0, 0])


def test_sliding_convolution_rect_gives_triangle():
    def rect(x):
        return (np.abs(x) <= 0.5).astype(float)

    tau = np.linspace(-3, 3, 3001)
    out = convolution.convolution_integral(rect, rect, np.array([-1.5, -0.5, 0, 0.5]), tau)
    assert np.allclose(out, [0, 0.5, 1, 0.5], atol=5e-3)

    canvas = RecordingCanvas()
    conv = convolution.SlidingConvolution(canvas, rect, rect, tau_range=(-3, 3), t_start=-2)
    assert abs(conv.value(0) - 1) < 5e-3 and conv.value(-2) < 1e-6
    # both axes share the horizontal scale: the guide from tau = t to the output is vertical
    assert np.allclose(conv.upper.c2p(0.7, 0)[0], conv.lower.c2p(0.7, 0)[0])
    # the boxes are drawn only over their support, not along the whole baseline
    assert conv.f_curve.width < 0.3 * conv.upper.x_axis.width
    conv.t.set_value(0.0)
    conv.overlap.update()
    assert conv.overlap.width < 0.3 * conv.upper.x_axis.width
    assert conv.slide_to(1.0) is not None


def test_expressions_are_sandboxed():
    assert check_expr("sin(2*pi*x) * exp(-x)") is None
    assert "not allowed" in check_expr("x.__class__")
    assert "unknown name" in check_expr("open('f')")
    assert np.allclose(evaluate("2*x", x=np.array([1.0, 2.0])), [2, 4])


def test_cwt_finds_the_frequency_at_equal_height_per_scale():
    fs, t = 400, np.arange(800) / 400
    freqs = np.array([1.5, 3.0, 6.0])
    for f, row in ((3.0, 1), (6.0, 2)):
        w = np.abs(wavelet.cwt(np.sin(2 * np.pi * f * t), fs, freqs))[:, 400]
        assert np.argmax(w) == row and 0.85 < w.max() < 1.05  # 1/s: same peak at every scale
    assert np.isclose(wavelet.freq_to_scale(1.0), 6 / (2 * np.pi))


def test_forward_pass_computes_xor_with_hand_weights():
    w = [np.array([[20.0, 20.0], [-20.0, -20.0]]), np.array([[20.0, 20.0]])]
    b = [np.array([-10.0, 30.0]), np.array([-30.0])]
    for x, want in (([0, 0], 0), ([0, 1], 1), ([1, 0], 1), ([1, 1], 0)):
        out = network.forward_pass([2, 2, 1], np.array(x, float), w, b, "sigmoid")[-1][0]
        assert round(out) == want
    w1, b1 = network.random_parameters([3, 4, 2], seed=5)
    w2, _ = network.random_parameters([3, 4, 2], seed=5)
    assert [m.shape for m in w1] == [(4, 3), (2, 4)] and np.allclose(w1[0], w2[0])  # seeded


def test_box_curve_and_fill_to_zero():
    canvas = RecordingCanvas()
    box = signals.Box(canvas, (0.5, 0.5, 0.5, 0.5), x_range=(0, 1), y_range=(-1, 1))
    assert np.allclose(box.p(0.5, 0), canvas.point(0.5, 0.5))
    assert np.allclose(box.p(1, 1), canvas.point(0.75, 0.75))
    x = np.linspace(0, 1, 200)
    c = signals.curve(box, x, 3 * np.sin(2 * np.pi * x), "#fff")
    assert c.get_top()[1] <= box.p(0, 1)[1] + 1e-6  # clipped to the box
    areas = signals.fill_to_zero(box, x, np.sin(2 * np.pi * x), "#f00", "#00f")
    assert len(areas) == 2  # one lobe above, one below
