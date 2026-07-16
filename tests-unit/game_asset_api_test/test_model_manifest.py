"""Tests for the verified game-asset model manifest."""

from dataclasses import FrozenInstanceError
from hashlib import sha256
import os
from pathlib import Path
import subprocess
import sys

import pytest

from game_asset_api.model_manifest import MODEL_SPECS, ModelSpec, install, verify_file


def test_manifest_contains_verified_model_specs():
    specs_by_filename = {spec.filename: spec for spec in MODEL_SPECS}

    assert specs_by_filename["sd_xl_base_1.0.safetensors"].size == 6_938_078_334
    assert (
        specs_by_filename["pixel-art-xl.safetensors"].sha256
        == "4234637cb80c998f41e348e6a6cb6bc20d8d038b2b0f256b6129b3b5e353eef7"
    )
    assert (
        specs_by_filename["BiRefNet-general-epoch_244.safetensors"].size
        == 444_473_596
    )


def test_model_spec_is_immutable_and_builds_destination(tmp_path):
    spec = ModelSpec("model.safetensors", "checkpoints", "https://example.invalid/model", 1, "0" * 64)

    assert spec.destination(tmp_path) == tmp_path / "models" / "checkpoints" / "model.safetensors"
    with pytest.raises(FrozenInstanceError):
        spec.filename = "other.safetensors"


def test_verify_file_rejects_matching_size_with_wrong_hash(tmp_path):
    candidate = tmp_path / "candidate.safetensors"
    candidate.write_bytes(b"12345")

    assert verify_file(candidate, 5, "0" * 64) is False


def test_install_returns_an_already_verified_destination(tmp_path):
    payload = b"verified model"
    spec = ModelSpec(
        "model.safetensors",
        "checkpoints",
        "https://example.invalid/model",
        len(payload),
        sha256(payload).hexdigest(),
    )
    destination = spec.destination(tmp_path)
    destination.parent.mkdir(parents=True)
    destination.write_bytes(payload)

    assert install(spec, tmp_path) == destination


def test_installer_script_imports_manifest_when_launched_by_path():
    project_root = Path(__file__).resolve().parents[2]
    script = project_root / "scripts" / "install_game_asset_models.py"
    code = (
        "from pathlib import Path; import runpy, sys; "
        f"root = Path({str(project_root)!r}); script = Path({str(script)!r}); "
        "sys.path = [str(script.parent)] + [entry for entry in sys.path[1:] "
        "if entry and Path(entry).resolve() != root]; "
        "runpy.run_path(str(script), run_name='installer_test')"
    )
    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)

    result = subprocess.run(
        [sys.executable, "-c", code],
        capture_output=True,
        text=True,
        env=environment,
        check=False,
    )

    assert result.returncode == 0, result.stderr
