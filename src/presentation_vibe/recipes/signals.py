"""Signal recipes: synthetic signals and audio preparation."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from pydantic import Field

from ..registry import RECIPES
from .base import Recipe, RecipeParams


def read_wav(path: Path) -> tuple[int, np.ndarray]:
    """Read a .wav as float mono in [-1, 1]."""
    from scipy.io import wavfile

    sr, x = wavfile.read(path)
    if x.dtype.kind == "i":
        x = x.astype(np.float64) / np.iinfo(x.dtype).max
    elif x.dtype.kind == "u":
        x = (x.astype(np.float64) - 128) / 128
    if x.ndim == 2:
        x = x.mean(axis=1)
    return sr, x.astype(np.float64)


def write_wav(path: Path, sr: int, x: np.ndarray) -> None:
    from scipy.io import wavfile

    wavfile.write(path, sr, (np.clip(x, -1, 1) * 32767).astype(np.int16))


class ChirpParams(RecipeParams):
    f0: float = Field(1.0, description="start frequency (Hz)")
    f1: float = Field(8.0, description="end frequency (Hz)")
    duration: float = Field(2.0, description="seconds", gt=0)
    sample_rate: int = Field(400, description="samples per second", gt=0)


@RECIPES.register
class Chirp(Recipe):
    """A linear chirp as (t, y) columns in a .npy - a synthetic test signal (no data needed)."""

    name = "chirp"
    Params = ChirpParams

    def run(self, params, inputs, output):
        t = np.arange(0, params.duration, 1 / params.sample_rate)
        k = (params.f1 - params.f0) / params.duration
        y = np.sin(2 * np.pi * (params.f0 * t + 0.5 * k * t**2))
        np.save(output, np.column_stack([t, y]))


class WaveformParams(RecipeParams):
    start: float = Field(0.0, description="seconds into the file", ge=0)
    duration: float | None = Field(None, description="seconds (default: to the end)", gt=0)
    points: int = Field(2000, description="number of (t, y) points to keep", ge=10)


@RECIPES.register
class Waveform(Recipe):
    """A .wav from data/ reduced to (t, amplitude) points in a .npy, ready for `plot`."""

    name = "waveform"
    Params = WaveformParams
    inputs = {"audio": "a .wav file, usually in data/"}

    def run(self, params, inputs, output):
        sr, x = read_wav(inputs["audio"])
        a = int(params.start * sr)
        b = len(x) if params.duration is None else a + int(params.duration * sr)
        x = x[a:b]
        idx = np.linspace(0, len(x) - 1, min(params.points, len(x))).astype(int)
        np.save(output, np.column_stack([idx / sr, x[idx]]))


class TrimParams(RecipeParams):
    start: float = Field(0.0, description="seconds into the file", ge=0)
    duration: float | None = Field(None, description="seconds (default: to the end)", gt=0)
    normalize: bool = Field(True, description="scale the peak to -1 dBFS")
    fade: float = Field(0.02, description="fade in/out in seconds", ge=0)


@RECIPES.register
class TrimAudio(Recipe):
    """Cut a segment out of a .wav from data/ (mono, optional normalisation and fades)."""

    name = "trim_audio"
    Params = TrimParams
    inputs = {"audio": "a .wav file, usually in data/"}

    def run(self, params, inputs, output):
        sr, x = read_wav(inputs["audio"])
        a = int(params.start * sr)
        b = len(x) if params.duration is None else a + int(params.duration * sr)
        x = x[a:b].copy()
        if params.normalize and np.abs(x).max() > 0:
            x *= 10 ** (-1 / 20) / np.abs(x).max()
        n = int(params.fade * sr)
        if n and len(x) > 2 * n:
            ramp = np.linspace(0, 1, n)
            x[:n] *= ramp
            x[-n:] *= ramp[::-1]
        write_wav(output, sr, x)


class VoiceParams(RecipeParams):
    f0: float = Field(220.0, description="fundamental frequency (Hz)")
    duration: float = Field(0.6, description="seconds", gt=0)
    sample_rate: int = Field(8000, description="samples per second", gt=0)
    vibrato: float = Field(5.0, description="vibrato rate (Hz)")


@RECIPES.register
class SyntheticVoice(Recipe):
    """A sung-vowel-like tone (harmonics, vibrato, envelope) as (t, y) in a .npy - no data needed.

    A stand-in for a real recording; for a real one use `waveform` on a .wav in data/.
    """

    name = "synthetic_voice"
    Params = VoiceParams

    def run(self, params, inputs, output):
        t = np.arange(0, params.duration, 1 / params.sample_rate)
        f = params.f0 * (1 + 0.01 * np.sin(2 * np.pi * params.vibrato * t))
        phase = 2 * np.pi * np.cumsum(f) / params.sample_rate
        y = sum(np.sin(k * phase) / k**1.2 for k in range(1, 8))
        env = np.minimum(1, t / 0.05) * np.minimum(1, (params.duration - t) / 0.15)
        np.save(output, np.column_stack([t, y * env]))


class RoomParams(RecipeParams):
    rt60: float = Field(0.4, description="reverberation time (s): decay to -60 dB", gt=0)
    duration: float = Field(0.5, description="seconds", gt=0)
    sample_rate: int = Field(8000, description="samples per second", gt=0)
    reflections: int = Field(6, description="number of distinct early reflections", ge=0)
    seed: int = Field(7, description="random seed (the result is reproducible)")


@RECIPES.register
class RoomImpulse(Recipe):
    """A synthetic room impulse response: direct sound, early reflections, decaying tail."""

    name = "room_impulse"
    Params = RoomParams

    def run(self, params, inputs, output):
        rng = np.random.default_rng(params.seed)
        n = int(params.duration * params.sample_rate)
        t = np.arange(n) / params.sample_rate
        h = rng.standard_normal(n) * 10 ** (-3 * t / params.rt60) * 0.25
        h[0] = 1.0
        for k in range(params.reflections):
            i = int(rng.uniform(0.005, 0.08) * params.sample_rate)
            h[i] += rng.uniform(0.3, 0.7) * (1 - k / max(params.reflections, 1))
        np.save(output, np.column_stack([t, h]))


def load_signal(path: Path) -> tuple[float, np.ndarray]:
    """(sample rate, samples) of a (t, y) .npy written by the recipes above."""
    arr = np.load(path)
    if arr.ndim == 1:
        raise ValueError(f"{path.name}: expected (t, y) columns")
    dt = float(arr[1, 0] - arr[0, 0])
    return 1.0 / dt, arr[:, 1]


@RECIPES.register
class Convolve(Recipe):
    """Convolve a signal with an impulse response (both (t, y) .npy at the same rate)."""

    name = "convolve"
    inputs = {"signal": "a (t, y) .npy, e.g. derived/voice.npy",
              "impulse": "a (t, y) .npy, e.g. derived/rir.npy"}

    def run(self, params, inputs, output):
        sr, x = load_signal(inputs["signal"])
        sr_h, h = load_signal(inputs["impulse"])
        if abs(sr - sr_h) > 1e-6 * sr:
            raise ValueError(f"sample rates differ: {sr} vs {sr_h}")
        s = np.convolve(x, h)
        s /= np.abs(s).max() or 1.0
        np.save(output, np.column_stack([np.arange(len(s)) / sr, s]))


class ToWavParams(RecipeParams):
    gain_db: float = Field(-3.0, description="peak level in dBFS", le=0)


@RECIPES.register
class ToWav(Recipe):
    """Turn a (t, y) .npy into a .wav, so the audience hears what the slide shows."""

    name = "to_wav"
    Params = ToWavParams
    inputs = {"signal": "a (t, y) .npy"}

    def run(self, params, inputs, output):
        sr, y = load_signal(inputs["signal"])
        y = y / (np.abs(y).max() or 1.0) * 10 ** (params.gain_db / 20)
        write_wav(output, int(round(sr)), y)
