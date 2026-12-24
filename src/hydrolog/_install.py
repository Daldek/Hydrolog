"""The command that installs an extra of Hydrolog, exact to the tag (Nogat REL-5.1).

Hydrolog is installed from the release tags of its Git repository: a bare name would
ask PyPI, where the project is not.
"""

from __future__ import annotations

from typing import Final

from hydrolog import __version__

__all__ = ["install_command"]

_REPOSITORY: Final = "https://github.com/Daldek/Hydrolog.git"


def install_command(extra: str) -> str:
    """Return the ``pip install`` line of an ``extra`` at the version that runs."""
    return f'pip install "hydrolog[{extra}] @ git+{_REPOSITORY}@v{__version__}"'
