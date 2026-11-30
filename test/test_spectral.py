"""library.spectral: Fourier series, spectra, short-time spectra and aliasing."""

import numpy as np
import pytest

from presentation_vibe.library.spectral import (
    alias_frequency,
    partial_sum,
    series_terms,
    spectrum,
    stft_columns,
)


def test_fourier_series_of_a_square_wave_has_odd_harmonics():
    mean, terms = series_terms(lambda x: np.where(x < 0.5, 1.0, -1.0), count=3)
    assert mean == pytest.approx(0, abs=1e-6)
    assert [t.k for t in terms] == [1, 3, 5]
    assert terms[0].amplitude == pytest.approx(4 / np.pi, rel=1e-3)
    x = np.linspace(0.05, 0.45, 50)
    _, many = series_terms(lambda x: np.where(x < 0.5, 1.0, -1.0), count=200)
    assert np.abs(partial_sum(mean, many, x) - 1).max() < 0.05


def test_sine_series_of_a_plucked_string():
    _, terms = series_terms(lambda x: 1 - np.abs(2 * x - 1), basis="sine", count=2)
    assert [t.k for t in terms] == [1, 3]
    assert terms[0].amplitude == pytest.approx(8 / np.pi ** 2, rel=1e-3)


def test_alias_frequency_and_spectra():
    assert alias_frequency(7, 8) == pytest.approx(-1)
    assert alias_frequency(3, 8) == pytest.approx(3)
    fs = 100
    t = np.arange(0, 1, 1 / fs)
    f, mag = spectrum(np.sin(2 * np.pi * 10 * t), fs)
    assert f[np.argmax(mag)] == pytest.approx(10, abs=0.2) and mag.max() == pytest.approx(1, abs=0.05)
    cols = stft_columns(np.sin(2 * np.pi * 10 * t), fs, np.array([0.5]), 0.4, np.array([5.0, 10.0, 20.0]))
    assert np.argmax(cols[:, 0]) == 1


def test_spectrogram_scan_is_in_db_and_aligned_with_the_signal():
    from presentation_vibe.library.spectral import SpectrogramScan
    from test_widgets import RecordingCanvas

    canvas = RecordingCanvas()
    t = np.linspace(0, 2, 801)
    scan = SpectrogramScan(canvas, t, np.sin(2 * np.pi * 20 * t), 0.25, (0, 100), rows=20, columns=16,
                           db_range=40)
    level = scan.levels(0.25)
    assert level.min() >= 0 and level.max() == pytest.approx(1)
    row = int(np.argmin(np.abs(scan.freqs - 20)))
    assert np.argmax(level[:, 8]) == row
    assert np.isclose(scan.cells[0][0].get_center()[0], scan.x_of(scan.col_t[0]))
