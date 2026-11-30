"""Feed-forward neural networks as pictures: neurons, weighted edges, a forward pass.

Typical use in a widget or a generated ``scene.py``::

    net = Network(canvas, [3, 4, 2], input=[1.0, 0.5, -0.2], seed=1)
    net.draw()                                  # neurons and faint edges; inputs filled (plays)
    for layer in range(1, len(net.layers)):
        canvas.beat()
        net.forward(layer)                      # signals flow in, neurons light up (plays)

The pass is computed for real: a(l) = act(W(l) a(l-1) + b(l)), with given or seeded
random weights (scaled 1/sqrt(fan-in)), so the brightness of every neuron is its value.
"""

from __future__ import annotations

import numpy as np
from manim import RIGHT, Circle, Create, FadeIn, Line, ManimColor, ShowPassingFlash, VGroup, interpolate_color

ACTIVATIONS = {
    "sigmoid": lambda z: 1 / (1 + np.exp(-z)),
    "tanh": np.tanh,
    "relu": lambda z: np.maximum(z, 0.0),
    "linear": lambda z: z,
}


def forward_pass(layers: list[int], x: np.ndarray, weights: list[np.ndarray],
                 biases: list[np.ndarray], activation: str = "sigmoid") -> list[np.ndarray]:
    """Activations of every layer, input first. ``weights[l]`` has shape (layers[l+1], layers[l])."""
    act = ACTIVATIONS[activation]
    out = [np.asarray(x, float)]
    for w, b in zip(weights, biases):
        out.append(act(w @ out[-1] + b))
    return out


def random_parameters(layers: list[int], seed: int = 0) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Seeded weights ~ N(0, 1/fan-in) and small biases (repeatable pictures)."""
    rng = np.random.default_rng(seed)
    weights = [rng.normal(0, 1 / np.sqrt(n_in), (n_out, n_in)) for n_in, n_out in zip(layers, layers[1:])]
    biases = [rng.normal(0, 0.1, n) for n in layers[1:]]
    return weights, biases


def _fmt(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".") if abs(v) < 100 else f"{v:.0f}"


class Network:
    """Neurons in columns, edges between neighbouring layers, and a forward pass to animate.

    ``layers`` are the neuron counts, input first. ``box`` is (centre x, centre y, width,
    height) as region fractions. Neuron fill runs from the background to the accent with the
    activation (sigmoid as is; tanh |a|; relu and linear scaled by the layer's maximum).
    Edges carrying signal are accent for positive and second accent for negative weights, wider for
    larger weights. ``values`` writes each activation inside its neuron (when they fit).
    """

    def __init__(self, canvas, layers: list[int], input: list[float] | None = None,
                 weights: list | None = None, biases: list | None = None,
                 activation: str = "sigmoid", seed: int = 0, values: bool = True,
                 box: tuple[float, float, float, float] = (0.5, 0.45, 0.8, 0.78)):
        self.canvas = canvas
        th = self.theme = canvas.theme
        self.layers = list(layers)
        self.activation = activation
        rw, rb = random_parameters(self.layers, seed)
        self.weights = [np.asarray(w, float) for w in weights] if weights else rw
        self.biases = [np.asarray(b, float) for b in biases] if biases else (
            [np.zeros(n) for n in self.layers[1:]] if weights else rb)
        rng = np.random.default_rng(seed + 1)
        x = np.asarray(input, float) if input is not None else rng.uniform(0, 1, self.layers[0])
        self.acts = forward_pass(self.layers, x, self.weights, self.biases, activation)

        r = canvas.region
        cx, cy, w, h = box
        width, height = r.width * w, r.height * h
        n_max, n_layers = max(self.layers), len(self.layers)
        gap_x = width / max(n_layers - 1, 1)
        gap_y = height / max(n_max, 1)
        self.radius = min(gap_y * 0.42, gap_x * 0.16, 0.45)
        centre = canvas.point(cx, cy)
        self.pos = []
        for k, n in enumerate(self.layers):
            x0 = centre[0] - width / 2 + k * gap_x if n_layers > 1 else centre[0]
            ys = centre[1] + (np.arange(n) - (n - 1) / 2) * -gap_y
            self.pos.append([np.array([x0, y, 0.0]) for y in ys])

        self.neurons = VGroup(*[VGroup(*[Circle(self.radius, color=th.text,
                                                stroke_width=th.stroke_width * 0.6)
                                         .set_fill(th.background, opacity=1).move_to(p)
                                         for p in col]) for col in self.pos])
        self.edges = VGroup()  # edges[l - 1][j][i]: from neuron i of layer l-1 to j of layer l
        for k in range(1, n_layers):
            layer_edges = VGroup()
            for q in self.pos[k]:
                row = VGroup()
                for p in self.pos[k - 1]:
                    d = (q - p) / np.linalg.norm(q - p)
                    row.add(Line(p + d * self.radius, q - d * self.radius, color=th.grid,
                                 stroke_width=th.stroke_width * 0.35))
                layer_edges.add(row)
            self.edges.add(layer_edges)
        size = min(th.size_small, self.radius * 62)
        self.show_values = values and self.radius >= 0.2
        self.value_labels = VGroup(*[VGroup(*[canvas.tex(_fmt(a), size=size, color=th.text)
                                              .move_to(p) for a, p in zip(acts, col)])
                                     for acts, col in zip(self.acts, self.pos)])

    # ---- colours ------------------------------------------------------------------------
    def level(self, layer: int) -> np.ndarray:
        """Brightness 0..1 of every neuron of ``layer``."""
        a = np.asarray(self.acts[layer], float)
        if layer > 0 and self.activation == "sigmoid":
            return np.clip(a, 0, 1)
        if layer > 0 and self.activation == "tanh":
            return np.clip(np.abs(a), 0, 1)
        peak = np.abs(a).max()
        return np.abs(a) / peak if peak > 0 else np.zeros_like(a)

    def fill_color(self, layer: int, i: int):
        th = self.theme
        level = float(self.level(layer)[i])
        return interpolate_color(ManimColor(th.background), ManimColor(th.accent), level)

    # ---- animations ---------------------------------------------------------------------
    def draw(self) -> None:
        """Draw the neurons and faint edges, then fill the input layer (plays)."""
        th = self.theme
        self.canvas.play(Create(self.neurons, lag_ratio=0.05), Create(self.edges, lag_ratio=0.002),
                         run_time=th.t_slow)
        self.canvas.play(*self._fill(0), run_time=th.t_normal)

    def _fill(self, layer: int) -> list:
        anims = []
        for i, n in enumerate(self.neurons[layer]):
            anims.append(n.animate.set_fill(self.fill_color(layer, i), opacity=1)
                         .set_stroke(self.theme.accent if self.level(layer)[i] > 0.5 else self.theme.text))
        if self.show_values:
            for i, v in enumerate(self.value_labels[layer]):
                v.set_color(self.theme.background if self.level(layer)[i] > 0.6 else self.theme.text)
            anims.append(FadeIn(self.value_labels[layer]))
        return anims

    def forward(self, layer: int) -> None:
        """Signals flow along the edges into ``layer``, which then lights up (plays)."""
        th = self.theme
        w = self.weights[layer - 1]
        prev = np.abs(self.acts[layer - 1])
        contrib = np.abs(w) * prev[None, :]
        peak = contrib.max() or 1.0
        wmax = np.abs(w).max() or 1.0
        # dim the edges of the previous step
        dim = [e.animate.set_stroke(th.grid, width=th.stroke_width * 0.35, opacity=1)
               for e in self.edges[layer - 2].family_members_with_points()] if layer > 1 else []
        flashes, recolor = [], []
        for j, row in enumerate(self.edges[layer - 1]):
            for i, edge in enumerate(row):
                color = th.accent if w[j, i] >= 0 else th.accent_alt
                width = th.stroke_width * (0.3 + 0.9 * abs(w[j, i]) / wmax)
                opacity = 0.25 + 0.75 * contrib[j, i] / peak
                recolor.append(edge.animate.set_stroke(color, width=width, opacity=opacity))
                if contrib[j, i] > 0.05 * peak:
                    flashes.append(ShowPassingFlash(edge.copy().set_stroke(color, width=width * 2,
                                                                            opacity=1), time_width=0.6))
        self.canvas.play(*dim, *recolor, *flashes, run_time=th.t_slow)
        self.canvas.play(*self._fill(layer), run_time=th.t_normal)

    def outputs(self, names: list[str]):
        """Names right of the output neurons; the largest output in accent. Returns (labels, winner)."""
        th = self.theme
        best = int(np.argmax(self.acts[-1]))
        labels = VGroup(*[self.canvas.label(n, color=th.accent if k == best else th.muted)
                          .next_to(c, RIGHT, buff=0.25)
                          for k, (n, c) in enumerate(zip(names, self.neurons[-1]))])
        return labels, best
