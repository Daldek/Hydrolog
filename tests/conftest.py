"""Pytest configuration and shared fixtures."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from szkarpawa import config_path

from hydrolog.nogat_formulas import register_profiles
from tests import user_directories

# The directories of this machine's user, whose server may run beside the tests, are out
# of the reach of the tests and of the programs they start.
user_directories.isolate("HYDROLOG")

# The Hypothesis profiles of Nogat CMP-6.9: `gate` (50 derandomized examples) unless
# HYPOTHESIS_PROFILE names `ci` (1,000) or `nightly` (20,000).
register_profiles()


@pytest.fixture(autouse=True)
def user_directories_untouched() -> Iterator[None]:
    """Fail the test that reached for the user's own directories, even caught."""
    yield
    found = user_directories.touched[:]
    user_directories.touched.clear()
    assert found == []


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
    """Isolate every test from the settings and key files of the developer's machine."""
    for name in list(os.environ):
        if name.startswith(("HYDROLOG_", "NOGAT_")):
            monkeypatch.delenv(name)
    monkeypatch.setenv("NOGAT_CONFIG", str(tmp_path / "absent.toml"))
    # The key files. On Windows, Tuga reads LOCALAPPDATA and platformdirs asks the
    # system unless its own variable is set: both have to name the same directory.
    homes = ("XDG_CONFIG_HOME", "LOCALAPPDATA", "WIN_PD_OVERRIDE_LOCAL_APPDATA")
    for name in homes:
        monkeypatch.setenv(name, str(tmp_path / "config"))
    for kind in ("data", "cache", "state"):
        monkeypatch.setenv(f"XDG_{kind.upper()}_HOME", str(tmp_path / "user" / kind))


@pytest.fixture
def key_file() -> Callable[[str, str], Path]:
    """Return ``key_file(name, text)``: write a fixed key file of the test's own."""

    def write(name: str, text: str) -> Path:
        path = config_path({}).parent / "keys" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        path.chmod(0o600)
        return path

    return write


@pytest.fixture
def home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Make ``tmp_path`` the home directory that ``~`` stands for, and return it.

    ``os.path.expanduser`` reads ``HOME`` on POSIX and ``USERPROFILE`` on Windows.
    """
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    return tmp_path
