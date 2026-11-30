"""Derived assets: manifest, recipes, and the 'needs to be re-rendered from data' errors."""

import numpy as np
import pytest
import yaml

from presentation_vibe import derived
from presentation_vibe.paths import REPO_ROOT
from presentation_vibe.recipes.signals import write_wav


def make_deck_dir(tmp_path, manifest: dict):
    d = tmp_path / "talk"
    (d / "derived").mkdir(parents=True)
    (d / "derived" / "manifest.yml").write_text(yaml.safe_dump(manifest))
    return d


def test_synthetic_recipe_derives_and_checks_clean(tmp_path):
    d = make_deck_dir(tmp_path, {"chirp.npy": {"recipe": "chirp", "params": {"duration": 1}}})
    assert derived.check_ref("derived/chirp.npy", d, d / "talk.md", 3, "talk")[0].code == \
        "missing-derived"
    assert derived.derive(d) == ["chirp.npy"]
    arr = np.load(d / "derived" / "chirp.npy")
    assert arr.shape[1] == 2 and arr.shape[0] == 400
    assert derived.check_ref("derived/chirp.npy", d, d / "talk.md", 3, "talk") == []


def test_missing_asset_explains_recipe_and_missing_data(tmp_path):
    d = make_deck_dir(tmp_path, {"voice.wav": {"recipe": "trim_audio",
                                               "inputs": {"audio": "data/__nope__/voice.wav"}}})
    diags = derived.check_ref("derived/voice.wav", d, d / "talk.md", 7, "talk")
    assert [x.code for x in diags] == ["missing-derived", "missing-data"]
    assert "re-rendered from data" in diags[0].message
    assert "presentation_vibe derive talk voice.wav" in " ".join(diags[0].hints)
    assert "data/__nope__/voice.wav" in diags[1].message


def test_stale_when_data_changes(tmp_path):
    data = tmp_path / "voice_src.wav"
    write_wav(data, 8000, np.sin(np.linspace(0, 100, 8000)))
    d = make_deck_dir(tmp_path, {"voice.wav": {"recipe": "trim_audio",
                                               "inputs": {"audio": str(data)},
                                               "params": {"duration": 0.5}}})
    derived.derive(d, ["voice.wav"])
    assert derived.check_ref("derived/voice.wav", d, d / "talk.md", 1, "talk") == []
    write_wav(data, 8000, np.cos(np.linspace(0, 100, 8000)))
    diags = derived.check_ref("derived/voice.wav", d, d / "talk.md", 1, "talk")
    assert [x.code for x in diags] == ["stale-derived"] and diags[0].severity == "warning"


def test_unknown_recipe_and_unlisted_file(tmp_path):
    d = make_deck_dir(tmp_path, {"x.npy": {"recipe": "chrip"}})
    diags = derived.check_ref("derived/x.npy", d, d / "talk.md", 1, "talk")
    assert diags[0].code == "unknown-recipe" and "did you mean 'chirp'" in diags[0].message
    diags = derived.check_ref("derived/other.npy", d, d / "talk.md", 1, "talk")
    assert diags[0].code == "missing-derived" and "no entry" in diags[0].message


def test_derive_refuses_missing_data(tmp_path):
    d = make_deck_dir(tmp_path, {"v.wav": {"recipe": "waveform", "inputs": {"audio": "data/zz.wav"}}})
    with pytest.raises(FileNotFoundError, match="not present on this machine"):
        derived.derive(d)
    assert REPO_ROOT.exists()


def test_derived_inputs_are_made_first(tmp_path):
    d = make_deck_dir(tmp_path, {
        "wet.npy": {"recipe": "convolve", "inputs": {"signal": "derived/voice.npy",
                                                     "impulse": "derived/rir.npy"}},
        "voice.npy": {"recipe": "synthetic_voice", "params": {"duration": 0.2}},
        "rir.npy": {"recipe": "room_impulse", "params": {"duration": 0.1}},
        "wet.wav": {"recipe": "to_wav", "inputs": {"signal": "derived/wet.npy"}},
    })
    done = derived.derive(d, ["wet.wav"])
    assert done.index("voice.npy") < done.index("wet.npy") < done.index("wet.wav")
    assert done.index("rir.npy") < done.index("wet.npy")
    assert (d / "derived" / "wet.wav").stat().st_size > 1000
