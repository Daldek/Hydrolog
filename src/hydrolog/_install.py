"""The command that installs an extra of Hydrolog, exact to a version (Nogat REL-5.1).

Hydrolog is installed from the release tags of its Git repository, a development version
from a commit: a bare name would ask PyPI, where the project is not.
"""

from __future__ import annotations

import json
import re
from typing import Final

from hydrolog import __version__

__all__ = ["install_command"]

_RELEASE: Final = re.compile(r"\d+\.\d+\.\d+")
_REPOSITORY: Final = "https://github.com/Daldek/Hydrolog.git"


def _reference() -> str | None:
    """Return the tag of a release, else the commit installed; None in a checkout.

    A development version has no tag. The commit is the one the installer recorded for
    the package (PEP 610).
    """
    if _RELEASE.fullmatch(__version__):
        return f"v{__version__}"
    from importlib.metadata import distribution

    origin = json.loads(distribution("hydrolog").read_text("direct_url.json") or "{}")
    commit: str | None = origin.get("vcs_info", {}).get("commit_id")
    return commit


def install_command(extra: str) -> str:
    """Return the command that adds an ``extra`` to the version that runs."""
    reference = _reference()
    if reference is None:
        return "uv sync --all-extras"
    return f'pip install "hydrolog[{extra}] @ git+{_REPOSITORY}@{reference}"'
