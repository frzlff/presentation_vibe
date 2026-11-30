"""nn: a feed-forward network, one layer of its forward pass per click."""

from __future__ import annotations

from typing import Literal

import numpy as np
from manim import DOWN, FadeIn, SurroundingRectangle, Write
from pydantic import Field

from ..library.network import Network
from ..registry import WIDGETS
from .base import Widget, WidgetParams

MAX_NEURONS = 12
MAX_LAYERS = 8
SIGMA = {"sigmoid": r"\sigma", "tanh": r"\tanh", "relu": r"\mathrm{ReLU}", "linear": ""}


class NnParams(WidgetParams):
    layers: list[int] = Field(description="neurons per layer, input first, e.g. [3, 4, 4, 2]")
    input: list[float] | None = Field(None, description="input values (one per input neuron); "
                                      "default: seeded random values in [0, 1]")
    weights: list[list[list[float]]] | None = Field(None, description="one matrix per layer "
                                                    "step, rows = neurons of the next layer; "
                                                    "default: seeded random (1/sqrt(fan-in))")
    biases: list[list[float]] | None = Field(None, description="one list per layer step "
                                             "(default: 0 with given weights, else small random)")
    activation: Literal["sigmoid", "tanh", "relu", "linear"] = Field("sigmoid", description=
                                                                    "applied in every layer")
    seed: int = Field(0, description="for the random weights / inputs")
    labels: list[str] | None = Field(None, description="caption under each layer (default: "
                                     "input, hidden ..., output)")
    outputs: list[str] | None = Field(None, description="names of the output neurons; a last "
                                      "click shows them and marks the largest")
    values: bool = Field(True, description="write each activation inside its neuron (when "
                         "the neurons are large enough)")
    formula: bool = Field(True, description="write a = σ(W a + b) at the top")


@WIDGETS.register
class Nn(Widget):
    """A feed-forward neural network; each click propagates the signal one layer further.

    Neurons are circles in columns, edges join neighbouring layers. The forward pass is
    computed (given or seeded random weights): per click the edges into the next layer
    light up — accent for positive, second accent for negative weights, wider for larger ones, more
    opaque for larger contributions — signals run along them and the neurons fill with
    their activation. With ``outputs`` a last click names the outputs and marks the winner.
    """

    name = "nn"
    Params = NnParams
    beats = ["the formula and the network appear; the input layer fills with its values",
             "each click propagates one layer: the edges into it light up by weight, signals "
             "run along them, its neurons fill with their activation",
             "with outputs: a last click names the outputs and marks the largest"]

    def extra_checks(self):
        p, out = self.params, []
        if not 2 <= len(p.layers) <= MAX_LAYERS:
            out.append(("layers", f"between 2 and {MAX_LAYERS} layers, got {len(p.layers)}"))
        bad = [n for n in p.layers if not 1 <= n <= MAX_NEURONS]
        if bad:
            out.append(("layers", f"1 to {MAX_NEURONS} neurons per layer, got {bad}"))
        if p.input is not None and len(p.input) != p.layers[0]:
            out.append(("input", f"{len(p.input)} values for {p.layers[0]} input neurons"))
        if p.weights is not None:
            want = [(n_out, n_in) for n_in, n_out in zip(p.layers, p.layers[1:])]
            got = [np.shape(w) for w in p.weights]
            if [tuple(g) for g in got] != want:
                out.append(("weights", f"shapes must be {want} (rows = next layer), got "
                            f"{[tuple(g) for g in got]}"))
        if p.biases is not None and [len(b) for b in p.biases] != p.layers[1:]:
            out.append(("biases", f"lengths must be {p.layers[1:]}, got {[len(b) for b in p.biases]}"))
        if p.labels is not None and len(p.labels) != len(p.layers):
            out.append(("labels", f"one per layer ({len(p.layers)}), got {len(p.labels)}"))
        if p.outputs is not None and len(p.outputs) != p.layers[-1]:
            out.append(("outputs", f"one per output neuron ({p.layers[-1]}), got {len(p.outputs)}"))
        return out

    def default_labels(self) -> list[str]:
        n = len(self.params.layers)
        return ["input"] + (["hidden"] * (n - 2)) + ["output"]

    def animate(self, canvas):
        p, th = self.params, canvas.theme
        top = 0.5
        if p.formula:
            f = SIGMA[p.activation]
            inner = r"W^{(l)}\, a^{(l-1)} + b^{(l)}"
            body = rf"{f}\!\left({inner}\right)" if f else inner
            eq = canvas.tex(rf"a^{{(l)}} = {body}")
            canvas.fit(eq, width=0.45, height=0.13, at=(0.5, 0.92))
            top = 0.44
        right = 0.8 if p.outputs else 0.86
        net = Network(canvas, p.layers, input=p.input, weights=p.weights, biases=p.biases,
                      activation=p.activation, seed=p.seed, values=p.values,
                      box=(0.5 - (0.86 - right) / 2, top, right, 0.76))
        captions = [canvas.label(t).next_to(col, DOWN, buff=0.3)
                    for t, col in zip(p.labels or self.default_labels(), net.neurons)]
        low = min(c.get_bottom()[1] for c in captions)
        for c in captions:
            c.shift(DOWN * (c.get_bottom()[1] - low))  # one baseline for all captions

        if p.formula:
            canvas.play(Write(eq), run_time=th.t_normal)
        net.draw()
        canvas.play(*[FadeIn(c) for c in captions], run_time=th.t_fast)
        for layer in range(1, len(p.layers)):
            canvas.beat()
            captions[layer].set_color(th.accent)
            net.forward(layer)
            captions[layer].set_color(th.muted)
        if p.outputs:
            canvas.beat()
            names, best = net.outputs(p.outputs)
            mark = SurroundingRectangle(net.neurons[-1][best], color=th.accent, buff=0.08,
                                        stroke_width=th.stroke_width * 0.6)
            canvas.play(FadeIn(names, lag_ratio=0.1), FadeIn(mark), run_time=th.t_normal)
