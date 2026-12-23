"""Pytest configuration and shared fixtures."""

import os
from pathlib import Path

import pytest

from hydrolog.nogat_formulas import register_profiles

# The Hypothesis profiles of Nogat CMP-6.9: `gate` (50 derandomized examples) unless
# HYPOTHESIS_PROFILE names `ci` (1,000) or `nightly` (20,000).
register_profiles()


@pytest.fixture
def sample_watershed_params() -> dict:
    """Sample watershed parameters for testing."""
    return {
        "area_km2": 45.3,
        "cn": 72,
        "tc_min": 68.5,
        "length_km": 8.2,
        "slope_percent": 2.3,
    }


@pytest.fixture
def sample_precipitation_mm() -> float:
    """Sample precipitation depth for testing."""
    return 38.5


@pytest.fixture(autouse=True)
def _isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Isolate every test from the settings of the developer's machine."""
    for name in list(os.environ):
        if name.startswith(("HYDROLOG_", "NOGAT_")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("NOGAT_CONFIG", str(tmp_path / "absent.toml"))


@pytest.fixture
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Make ``tmp_path`` the home directory that ``~`` stands for, and return it.

    ``os.path.expanduser`` reads ``HOME`` on POSIX and ``USERPROFILE`` on Windows.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    return tmp_path
