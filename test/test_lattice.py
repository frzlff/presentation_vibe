"""library.lattice: spring-mass chains and grids, and their continuum limit."""

import numpy as np
import pytest

from presentation_vibe.library.lattice import Chain, Grid, String, zigzag


def bump(x):
    return np.exp(-((x - 0.3) / 0.08) ** 2)


@pytest.mark.parametrize("ends", [("fixed", "fixed"), ("fixed", "free"), ("free", "free")])
def test_refined_chain_converges_to_the_wave_equation(ends):
    s = String(ends)
    s.set_initial(bump(s.x))
    errors = []
    for n in (12, 48, 200):
        c = Chain(n, ends)
        c.set_initial(bump(c.x))
        errors.append(np.abs(c.displacement(0.9) - np.interp(c.x, s.x, s.displacement(0.9))).max())
    assert errors[0] > errors[1] > errors[2] and errors[2] < 0.05


def test_wave_speed_is_one_and_ends_reflect_with_the_right_sign():
    c = Chain(100)
    c.set_initial(bump(c.x), -np.gradient(bump(c.x), c.x))  # one pulse, travelling right
    assert c.x[np.argmax(c.displacement(0.3))] == pytest.approx(0.6, abs=0.02)
    assert c.displacement(1.0).min() < -0.9  # back from the fixed end: upside down
    c = Chain(100, ("fixed", "free"))
    c.set_initial(bump(c.x), -np.gradient(bump(c.x), c.x))
    assert c.displacement(1.0).max() > 0.9  # back from the free end: upright


def test_chain_modes_are_standing_sines_with_lattice_frequencies():
    n = 10
    c = Chain(n)
    k = np.arange(1, n + 1)
    expected = 2 * (n + 1) * np.sin(k * np.pi / (2 * (n + 1)))  # 2 sqrt(K/m) sin(q a / 2)
    assert np.allclose(c.w, expected)
    assert np.allclose(c.mode_shape(2), np.sin(2 * np.pi * c.x) / np.abs(np.sin(2 * np.pi * c.x)).max())
    c.set_mode(3)
    period = 2 * np.pi / c.frequency(3)
    assert np.allclose(c.displacement(period), c.displacement(0), atol=1e-9)


def test_heavier_medium_reflects_part_of_a_pulse():
    n = 120
    x = np.arange(1, n + 1) / (n + 1)
    c = Chain(n, mass=np.where(x >= 0.5, 4.0, 1.0))
    c.set_initial(bump(x), -np.gradient(bump(x), x))
    u = c.displacement(0.6)
    reflected, transmitted = u[x < 0.5], u[x >= 0.5]
    assert reflected.min() < -0.2  # light to heavy: the echo is inverted
    assert transmitted.max() > 0.3


def test_grid_tap_spreads_symmetrically_and_damping_decays():
    g = Grid(15)
    g.tap((0.5, 0.5))
    u = g.displacement(0.2)
    assert np.allclose(u, u.T) and np.allclose(u, u[::-1, ::-1])
    gd = Grid(15, damping=2.0)
    gd.tap((0.5, 0.5))
    assert np.abs(gd.displacement(3.0)).max() < 0.2 * np.abs(g.displacement(3.0)).max() + 1e-12


def test_zigzag_runs_from_end_to_end():
    pts = zigzag(np.array([0, 0, 0]), np.array([2, 0, 0]), coils=3, amplitude=0.1)
    assert np.allclose(pts[0], [0, 0, 0]) and np.allclose(pts[-1], [2, 0, 0])
    assert np.isclose(np.abs(pts[:, 1]).max(), 0.1)
