"""Widgets: parameter checks and the beat structure, driven through a recording canvas."""

import numpy as np
import pytest

from presentation_vibe.layouts.base import Rect
from presentation_vibe.library.convolution import DiscreteConvolution, SlidingConvolution
from presentation_vibe.theme import get_theme
from presentation_vibe.validate import check_file
from presentation_vibe.widgets.convolution import Convolution, ConvolutionParams
from presentation_vibe.widgets.nn import Nn, NnParams
from presentation_vibe.widgets.wavelet import Wavelet, WaveletParams

from helpers import write_deck


class _NoScene:
    def remove(self, *mobs):
        pass

    def add(self, *mobs):
        pass

    def replace(self, *mobs):
        pass


class RecordingCanvas:
    """Canvas stand-in: real mobject helpers; plays and clicks are recorded, not rendered."""

    def __init__(self):
        from presentation_vibe.canvas import Canvas

        self._real = Canvas(scene=None, theme=get_theme("default"), region=Rect(-6, -2.5, 6, 2.5),
                            deck_dir=None)
        self.theme = self._real.theme
        self.plays, self.beats, self.added = [], 0, []

    def play(self, *anims, **kw):
        """Record, and jump every animation to its end state (so positions can be checked)."""
        from manim.animation.animation import prepare_animation

        self.plays.append(anims)
        for a in anims:
            a = prepare_animation(a)
            a.begin()
            a.finish()
            a.clean_up_from_scene(_NoScene())

    def beat(self, notes=""):
        self.beats += 1

    def add(self, *mobs):
        self.added += mobs

    def remove(self, *mobs):
        pass

    def wait(self, seconds=None):
        pass

    def __getattr__(self, name):
        return getattr(self._real, name)


def widget(**params):
    return Convolution(ConvolutionParams(**params))


def test_convolution_checks():
    assert widget(signal="rect(x)", kernel="tri(x)").extra_checks() == []
    assert widget(signal=[1, 2], kernel=[1, -1], stops=[0, 2]).extra_checks() == []
    (field, msg), = widget(signal="rect(x)", kernel=[1, 2]).extra_checks()
    assert field == "kernel" and "same kind" in msg
    (field, msg), = widget(signal="rect(x)", kernel="foo(x)").extra_checks()
    assert field == "kernel" and "unknown name 'foo'" in msg
    (field, _), = widget(signal="rect(x)", kernel="rect(x)", stops=[5]).extra_checks()
    assert field == "stops"
    (field, _), = widget(signal=[1, 2], kernel=[1], stops=[2]).extra_checks()
    assert field == "stops"
    (field, msg), = widget(signal=[1] * 20, kernel=[1, 1, 1]).extra_checks()
    assert field == "signal" and "too many" in msg


def test_convolution_typo_in_a_deck_suggests_the_parameter(tmp_path):
    _, diags = check_file(write_deck(tmp_path, """
        ---
        title: T
        ---
        ## S {layout=full-figure}
        ```convolution
        signal: "rect(x)"
        kernal: "rect(x)"
        ```
        """))
    assert any("unknown parameter 'kernal'" in d.message and "did you mean 'kernel'" in d.message
               for d in diags), diags.format()


def test_discrete_convolution_values_and_padding():
    canvas = RecordingCanvas()
    conv = DiscreteConvolution(canvas, [1, 3, 3, 1], [1, 0, -1])
    assert list(conv.y) == [1, 3, 2, -2, -3, -1] and conv.n_out == 6
    assert conv.products(0) == [(0, 1, 1)]  # x[-1], x[-2] are padding: no product
    assert len(conv.products(2)) == 3
    # the flipped kernel at n has h[j] in column n - j; y[n] sits under column n
    conv.step(2)
    assert np.allclose(conv.h_cells[0].get_center()[0], conv.col(2, "h")[0])
    assert np.allclose(conv.h_cells[2].get_center()[0], conv.col(0, "h")[0])
    assert np.allclose(conv.y_cells[0].get_center()[0], conv.col(2, "y")[0])
    for cell in [*conv.x_cells, *conv.h_cells, *conv.y_cells, conv.sum]:
        assert canvas.region.left - 1e-6 <= cell.get_left()[0]
        assert cell.get_right()[0] <= canvas.region.right + 1e-6


def test_sliding_convolution_flip_mirrors_the_kernel():
    def ramp(x):
        return np.where((x >= 0) & (x <= 1), 1 - x, 0.0)  # peak at 0, tail to the right

    canvas = RecordingCanvas()
    conv = SlidingConvolution(canvas, ramp, ramp, tau_range=(-3, 3), t_start=-2)
    conv.unflip()
    conv.g_curve.update()
    as_given = conv.g_curve.get_center()[0]
    conv.mirror.set_value(1.0)
    conv.g_curve.update()
    assert as_given > conv.upper.c2p(0, 0)[0] > conv.g_curve.get_center()[0]


@pytest.mark.parametrize("params, beats", [
    # symmetric continuous: kernel enters flipped, two default stops
    ({"signal": "rect(x)", "kernel": "rect(x)"}, 1 + 2),
    # asymmetric continuous: as given, mirrored, shifted, two stops, result
    ({"signal": "rect(x)", "kernel": "exp(-x) * step(x)", "result": "r"}, 3 + 2 + 1),
    # discrete, asymmetric: as given, mirrored, one click per output sample
    ({"signal": [1, 3, 3, 1], "kernel": [1, 0, -1]}, 2 + 6),
    # discrete, symmetric, explicit stops
    ({"signal": [1, 2, 3], "kernel": [1, 1], "flip": False, "stops": [1, 2]}, 1 + 2),
])
def test_convolution_beats(params, beats):
    canvas = RecordingCanvas()
    w = widget(**params)
    assert w.extra_checks() == []
    w.animate(canvas)
    assert canvas.beats == beats


def test_wavelet_checks():
    with pytest.raises(ValueError, match="exactly one"):
        WaveletParams()
    with pytest.raises(ValueError, match="exactly one"):
        WaveletParams(signal="sin(x)", data="derived/chirp.npy")
    ok = Wavelet(WaveletParams(signal="sin(2*pi*3*x)", freqs=(1, 8), scan=[2, 6]))
    assert ok.extra_checks() == []
    (field, _), = Wavelet(WaveletParams(signal="sin(x)", freqs=(8, 1))).extra_checks()
    assert field == "freqs"
    (field, _), = Wavelet(WaveletParams(signal="sin(x)", freqs=(1, 8), scan=[20])).extra_checks()
    assert field == "scan"


def test_wavelet_scans_rows_one_click_each_then_fills_the_rest():
    canvas = RecordingCanvas()
    w = Wavelet(WaveletParams(signal="sin(2*pi*(1 + 2*x)*x)", freqs=(0.75, 8), rows=8,
                              columns=24, scan=2))
    w.animate(canvas)
    assert canvas.beats == 1 + 2 + 1  # wavelet appears, two rows, the rest


def test_wavelet_scan_geometry():
    from presentation_vibe.library.wavelet import WaveletScan

    canvas = RecordingCanvas()
    t = np.linspace(0, 2, 801)
    scan = WaveletScan(canvas, t, np.sin(2 * np.pi * 3 * t), freqs=(1, 8), rows=8, columns=16)
    # time runs across both the signal and the scalogram at the same scale
    assert np.isclose(scan.signal.get_left()[0], scan.x_of(0), atol=1e-6)
    assert np.isclose(scan.rows[0][-1].get_center()[0], scan.x_of(scan.cell_t[-1]))
    assert scan.freqs[0] > scan.freqs[-1]  # highest frequency on top
    assert scan.rows.get_bottom()[1] > scan.signal.get_top()[1]
    # the 3 Hz row is the brightest in the middle of the signal
    mid = [row[8].get_fill_color().to_rgb().sum() for row in scan.rows]
    assert np.argmin(np.abs(np.log(scan.freqs / 3))) == int(np.argmax(mid))


def nn(**params):
    return Nn(NnParams(**params))


def test_nn_checks():
    assert nn(layers=[3, 4, 2], input=[1, 0, 1], outputs=["a", "b"]).extra_checks() == []
    assert [f for f, _ in nn(layers=[3]).extra_checks()] == ["layers"]
    assert [f for f, _ in nn(layers=[3, 13]).extra_checks()] == ["layers"]
    assert [f for f, _ in nn(layers=[3, 2], input=[1, 2]).extra_checks()] == ["input"]
    (field, msg), = nn(layers=[2, 1], weights=[[[1.0], [2.0]]]).extra_checks()
    assert field == "weights" and "(1, 2)" in msg
    assert [f for f, _ in nn(layers=[2, 1], outputs=["a", "b"]).extra_checks()] == ["outputs"]
    assert [f for f, _ in nn(layers=[2, 1], labels=["a"]).extra_checks()] == ["labels"]


@pytest.mark.parametrize("params, beats", [
    ({"layers": [3, 4, 2]}, 2),                                   # one click per layer
    ({"layers": [3, 5, 4, 2], "outputs": ["speech", "music"]}, 4),  # + the outputs
])
def test_nn_one_click_per_layer(params, beats):
    canvas = RecordingCanvas()
    w = nn(**params)
    w.animate(canvas)
    assert canvas.beats == beats


def test_network_fits_the_region_and_shows_the_computed_values():
    from presentation_vibe.library.network import Network

    canvas = RecordingCanvas()
    net = Network(canvas, [3, 12, 2], input=[1, 0, 1], seed=2)
    for m in (net.neurons, net.edges):
        assert canvas.region.bottom <= m.get_bottom()[1] and m.get_top()[1] <= canvas.region.top
        assert canvas.region.left <= m.get_left()[0] and m.get_right()[0] <= canvas.region.right
    assert len(net.edges[0]) == 12 and len(net.edges[0][0]) == 3  # [next neuron][previous]
    assert np.allclose(net.acts[1], 1 / (1 + np.exp(-(net.weights[0] @ [1, 0, 1] + net.biases[0]))))


# ---- chain, fourier, sampling, spectrogram, placeholder -------------------------------------
from presentation_vibe.widgets.chain import Chain, ChainParams  # noqa: E402
from presentation_vibe.widgets.fourier import Fourier, FourierParams  # noqa: E402
from presentation_vibe.widgets.placeholder import Placeholder, PlaceholderParams  # noqa: E402
from presentation_vibe.widgets.sampling import Sampling, SamplingParams  # noqa: E402
from presentation_vibe.widgets.spectrogram import Spectrogram, SpectrogramParams  # noqa: E402


def test_chain_checks():
    assert Chain(ChainParams(masses=8, sensor=3, modes=[1, 2])).extra_checks() == []
    assert [f for f, _ in Chain(ChainParams(masses=4, modes=[5])).extra_checks()] == ["modes"]
    assert [f for f, _ in Chain(ChainParams(masses=6, refine=[3], sensor=5)).extra_checks()] == ["sensor"]
    assert [f for f, _ in Chain(ChainParams(initial="foo(x)")).extra_checks()] == ["initial"]
    with pytest.raises(ValueError, match="transverse"):
        ChainParams(continuum=True, motion="longitudinal")
    with pytest.raises(ValueError, match="interface"):
        ChainParams(continuum=True, interface={"at": 0.5})


@pytest.mark.parametrize("params, beats", [
    ({"masses": 6}, 1 + 1),                                      # rest, one run
    ({"masses": 6, "run": [1, 1], "annotate": True}, 1 + 2),
    ({"masses": 6, "refine": [12, 24], "continuum": True}, 1 + 1 + 2 * (1 + 1)),
    ({"masses": 6, "modes": [1, 2, 3]}, 3),
    ({"masses": 8, "sensor": 4, "interface": {"at": 0.5}}, 2),
])
def test_chain_beats(params, beats):
    canvas = RecordingCanvas()
    Chain(ChainParams(**params)).animate(canvas)
    assert canvas.beats == beats


def test_chain_stays_in_its_region():
    from presentation_vibe.library.lattice import Chain as Model
    from presentation_vibe.library.lattice import ChainPicture

    canvas = RecordingCanvas()
    pic = ChainPicture(canvas, Model(10), box=(0.5, 0.55, 0.92, 0.6))
    pic.chain.set_initial(np.ones(10) * 0.0 + np.sin(np.pi * pic.chain.x))
    body = pic._body_now()
    r = canvas.region
    assert r.left <= body.get_left()[0] and body.get_right()[0] <= r.right
    assert r.bottom <= body.get_bottom()[1] and body.get_top()[1] <= r.top + 0.2


@pytest.mark.parametrize("params, beats", [
    ({"signal": "rect(2*x - 0.5)", "terms": 3}, 3),
    ({"signal": "rect(2*x - 0.5)", "terms": 2, "final": 20}, 3),
    ({"signal": "1 - abs(2*x - 1)", "basis": "sine", "terms": 3}, 3),
])
def test_fourier_one_click_per_term(params, beats):
    canvas = RecordingCanvas()
    w = Fourier(FourierParams(**params))
    assert w.extra_checks() == []
    w.animate(canvas)
    assert canvas.beats == beats


def test_sampling_and_spectrogram_and_placeholder_beats():
    canvas = RecordingCanvas()
    Sampling(SamplingParams(rate=8, frequencies=[1, 3, 7])).animate(canvas)
    assert canvas.beats == 1 + 2
    assert [f for f, _ in Sampling(SamplingParams(x_range=(1, 0))).extra_checks()] == ["x_range"]
    canvas = RecordingCanvas()
    Spectrogram(SpectrogramParams(signal="sin(2*pi*5*x)", samples=400, rows=8, columns=16,
                                  windows=[0.2, 0.05])).animate(canvas)
    assert canvas.beats == 2 + 1
    with pytest.raises(ValueError, match="exactly one"):
        SpectrogramParams()
    canvas = RecordingCanvas()
    Placeholder(PlaceholderParams(title="Ear", owner="Elie", items=["a"])).animate(canvas)
    assert canvas.beats == 0
