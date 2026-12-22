"""The two apps whose routes Hydrolog's interface snapshot lists (Nogat AGI-4.5).

``interface/routes.json`` holds the routes of ``hydrolog server`` (``api``) and of
``hydrolog gui serve`` (``gui``: the same server with the page, Statystyk's API and
the page's routes). Both are built without reading a configuration file, so the
snapshot does not depend on the machine. The command that writes the snapshot (one
line; ``CLAUDE.md``)::

    uv run python -m szkarpawa.testing.interface write --tool hydrolog.tool:TOOL
    --directory interface --app api=scripts.interface_apps:api
    --app gui=scripts.interface_apps:gui
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any


def api() -> Any:
    """Return the app of ``hydrolog server``."""
    from szkarpawa.server import create_app

    from hydrolog.tool import TOOL

    return create_app(TOOL)


def gui() -> Any:
    """Return the app of ``hydrolog gui serve``, with no settings and no data."""
    from hydrolog.gui import create_app

    data_dir = Path(tempfile.gettempdir()) / "hydrolog-interface-snapshot"
    return create_app(workers=1, data_dir=data_dir, config={})


APPS = {"api": api, "gui": gui}
"""The apps by their name in ``routes.json``."""
