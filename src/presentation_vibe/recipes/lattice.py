"""Lattice recipes: the sound of an excited spring-mass chain (modal synthesis)."""

from __future__ import annotations

from typing import Literal

import numpy as np
from pydantic import Field

from ..library.lattice import Chain
from ..registry import RECIPES
from .base import Recipe, RecipeParams


class ChainToneParams(RecipeParams):
    masses: int = Field(24, description="beads in the chain", ge=2, le=400)
    f0: float = Field(220.0, description="frequency of the lowest mode (Hz)", gt=0)
    duration: float = Field(1.5, description="seconds", gt=0)
    excite: Literal["pluck", "strike"] = Field("strike", description="pluck: released from a "
                                               "displaced shape; strike: hit (a velocity kick)")
    at: float = Field(0.2, description="where it is excited (0..1 along the chain)", gt=0, lt=1)
    width: float = Field(0.04, description="width of the excitation (0..1)", gt=0)
    sensor: float = Field(0.7, description="where the sound is picked up (0..1)", gt=0, lt=1)
    decay: float = Field(3.0, description="decay rate of the lowest mode (1/s); higher modes "
                         "decay faster (w^2)", ge=0)
    sample_rate: int = Field(16000, description="samples per second", gt=0)


@RECIPES.register
class ChainTone(Recipe):
    """The sound of an excited chain: one bead's motion as (t, y) in a .npy (no data needed).

    The chain of :mod:`presentation_vibe.library.lattice` is struck or plucked and solved
    by its modes, its time scaled so that the lowest mode sounds at ``f0``. The lattice's
    partials fall flat of the harmonic series (dispersion), more so for few beads. Make a
    .wav from it with ``to_wav`` to hear the lattice.
    """

    name = "chain_tone"
    Params = ChainToneParams

    def run(self, params, inputs, output):
        chain = Chain(params.masses)
        shape = np.exp(-((chain.x - params.at) / params.width) ** 2)
        if params.excite == "pluck":
            chain.set_initial(shape)
        else:
            chain.set_initial(np.zeros_like(shape), shape)
        scale = 2 * np.pi * params.f0 / chain.frequency(1)  # chain time per second
        t = np.arange(0, params.duration, 1 / params.sample_rate)
        w = chain.w * scale  # rad/s
        keep = w < np.pi * params.sample_rate * 0.9  # below Nyquist
        i = int(np.argmin(np.abs(chain.x - params.sensor)))
        amp_a, amp_b = chain.A * chain.phi[i], chain.B * chain.phi[i] / np.where(chain.w > 0, chain.w, 1)
        sigma = params.decay * (chain.w / chain.w[0]) ** 2
        y = np.zeros_like(t)
        for k in np.flatnonzero(keep):
            y += (amp_a[k] * np.cos(w[k] * t) + amp_b[k] * np.sin(w[k] * t)) * np.exp(-sigma[k] * t)
        y *= np.minimum(1, t / 0.002)  # no click at the start
        y /= np.abs(y).max() or 1.0
        np.save(output, np.column_stack([t, y]))
