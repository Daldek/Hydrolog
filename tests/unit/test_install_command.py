"""The command that installs an extra names one exact version (Nogat REL-5.1)."""

import pytest

from hydrolog import _install
from hydrolog._install import install_command

ADDRESS = "git+https://github.com/Daldek/Hydrolog.git"
COMMIT = "0123456789abcdef0123456789abcdef01234567"


class _Installed:
    """The package as an installer recorded it: its ``direct_url.json``."""

    def __init__(self, origin):
        self.origin = origin

    def read_text(self, name):
        return self.origin if name == "direct_url.json" else ""


@pytest.mark.parametrize(
    ("version", "origin", "command"),
    [
        ("1.2.0", "", f'pip install "hydrolog[mcp] @ {ADDRESS}@v1.2.0"'),
        (
            "1.3.0.dev0",
            f'{{"vcs_info": {{"commit_id": "{COMMIT}"}}}}',
            f'pip install "hydrolog[mcp] @ {ADDRESS}@{COMMIT}"',
        ),
        ("1.3.0.dev0", '{"dir_info": {"editable": true}}', "uv sync --all-extras"),
        ("1.3.0.dev0", "", "uv sync --all-extras"),
    ],
)
def test_the_command_names_the_tag_the_commit_or_the_checkout(
    monkeypatch, version, origin, command
):
    """A development version has no tag to install."""
    monkeypatch.setattr(_install, "__version__", version)
    monkeypatch.setattr(
        "importlib.metadata.distribution", lambda name: _Installed(origin)
    )

    assert install_command("mcp") == command
