"""Hydrolog's web GUI: a page and its server (extra ``gui``).

The page (``web/``, Preact
modules without a build) computes nothing: every hydrological value comes from the
catalog through ``hydrolog server`` (Szkarpawa's :mod:`szkarpawa.server` with
Hydrolog's :data:`~hydrolog.tool.TOOL`, ADR-0075), whose routes
``api/v1/<group>/<verb>`` the page calls, and its statistics from Statystyk's server
at ``statystyk/api/v1/`` beside it (Nogat ECO-108); they run the catalogs' commands in
warm worker processes, and nothing of a visitor's is kept on the server.

* :func:`serve` -- the standalone server (``hydrolog gui serve``, ``127.0.0.1:8070``
  by default); it blocks until Ctrl+C or ``SIGTERM``.
* :func:`create_app` -- the ASGI app; a host mounts it at a prefix of its origin.

Importing this package does not import Starlette or uvicorn; :func:`create_app` and
:func:`serve` raise :class:`~hydrolog.exceptions.MissingDependencyError` when the
extra ``gui`` is missing; its hint is the command that installs it.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from hydrolog.gui._extra import require_gui_extra
from hydrolog.gui.server import serve

if TYPE_CHECKING:
    from starlette.applications import Starlette
    from szkarpawa.nogat_logging import ServerLog

__all__ = ["WEB_DIR", "create_app", "serve"]

WEB_DIR: Final = Path(__file__).resolve().parent / "web"
"""The page's directory (package data ``gui/web/**``)."""


def create_app(
    *,
    workers: int = 2,
    run_timeout_s: float = 30.0,
    data_dir: Path | None = None,
    config: Mapping[str, Any] | None = None,
    log: ServerLog | None = None,
    state_dir: Path | None = None,
    trusted_proxies: str | Sequence[str] | None = None,
    hosts: Sequence[str] = (),
) -> Starlette:
    """Create the ASGI app of the GUI: ``hydrolog server`` with the page.

    The app is the server's (:func:`szkarpawa.server.create_app` of Hydrolog's tool),
    its API at ``api/v1`` relative to the page: the catalog's routes,
    ``nogat-server/1`` with the page's address and regulamin, OpenAPI and the jobs.
    Beside it are Statystyk's API at ``statystyk/api/v1`` (Szkarpawa's server of
    Statystyk, whose analyses the page offers, Nogat ECO-108), the page's files at the
    root, ``schemas/<file>``, ``terms.html``, ``admin/`` and the page's routes
    ``api/terms``, ``api/stats/{event}``, ``api/feedback`` and ``api/admin/...``
    (:mod:`hydrolog.gui._app`). Nothing of a visitor's is kept on the server: no
    session, no file. The worker processes of both APIs start with the app's lifespan,
    or with their first run when a host does not run the lifespan of a mounted app;
    they end with the lifespan, or when the interpreter exits.

    Parameters
    ----------
    workers : int, optional
        Worker processes of the requests' runs (at least 1), of each API.
    run_timeout_s : float, optional
        Longest run of a request [s] of either API; a longer one ends ``cancelled``
        (``timeout``).
    data_dir : Path, optional
        The shared data directory (DEV-18.2): the reports of „Zgłoś uwagę” go to
        ``<data_dir>/hydrolog/feedback.sqlite3``, created by the first report, and a
        public GUI's daily totals to ``<data_dir>/hydrolog/stats.jsonl``; ``None``
        (default) takes the setting ``data_dir`` (``HYDROLOG_DATA_DIR``,
        ``NOGAT_DATA_DIR``, ``nogat.toml``, else the user data directory of
        ``nogat``). The admin routes answer only the key of
        ``keys/hydrolog-admin-api.key``, else of the file
        ``HYDROLOG_ADMIN_API_KEY_FILE`` names, read on every request.
    config : Mapping, optional
        The parsed ``nogat.toml`` to use; ``None`` (default) reads the file
        (``NOGAT_CONFIG`` or the user configuration directory): at the start for
        ``[nogat.operator]`` (with it the GUI is public: its regulamin, the request
        limit ``request_limit`` in ``request_window`` seconds and the daily totals;
        Nogat DEV-15.7 to DEV-15.12), at every request for ``[nogat] gui``.
    log : ServerLog, optional
        Nogat's logs (DEV-12.4 to DEV-12.9): with it the app's outermost middleware
        but the proxy headers is the access log, one record per request but the
        page's files, the package's schemas and the reads of the catalog answered
        below 400 (:data:`hydrolog.gui._app.QUIET`, paths at the root of the origin),
        outside the request limit; ``None`` (default) logs no request, as a host with
        its own access log mounts the app. ``hydrolog gui serve`` gives one and
        starts and stops it.
    state_dir : Path, optional
        The shared state directory: the ids and times of the active jobs go to
        ``<state_dir>/hydrolog/jobs.json``, so that the next start keeps them
        ``interrupted``; ``None`` (default) keeps nothing on disk.
    trusted_proxies : str or sequence of str, optional
        The addresses whose ``X-Forwarded-For`` and ``X-Forwarded-Proto`` are
        believed (AGI-6.9); ``None`` (default) reads ``FORWARDED_ALLOW_IPS``, else
        ``127.0.0.1``.
    hosts : sequence of str, optional
        Names or addresses both APIs and the page answer for beside ``localhost``, the
        loopback addresses, the setting ``hosts`` and the addresses of ``[nogat] gui``,
        such as the public name of a host that mounts the app. A request for another
        ``Host`` is refused (``403 forbidden``, ``invalid_host``).

    Returns
    -------
    starlette.applications.Starlette
        The app: the page at its root, the API under ``api/v1``.

    Raises
    ------
    MissingDependencyError
        If the ``gui`` extra (Starlette, uvicorn) is not installed.
    InvalidParameterError
        If ``workers`` is below 1 or ``run_timeout_s`` is not positive.
    HydrologError
        If a key file cannot be used, a key stands in the environment
        (``credential_in_environment``) or a host is no name.
    """
    from hydrolog.exceptions import InvalidParameterError

    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise InvalidParameterError(
            f"workers must be an integer >= 1, got {workers!r}",
            details={"option": "workers", "reason": "minimum", "minimum": 1},
        )
    if not run_timeout_s > 0:
        raise InvalidParameterError(
            f"run_timeout_s must be > 0, got {run_timeout_s!r}",
            details={
                "option": "run_timeout_s",
                "reason": "exclusive_minimum",
                "exclusive_minimum": 0,
            },
        )
    require_gui_extra()
    from szkarpawa import resolve_setting

    from hydrolog.gui._app import build_app
    from hydrolog.tool import TOOL

    if data_dir is None:
        data_dir = Path(
            resolve_setting("data_dir", tool=TOOL.name, file_data=config).value
        )
    return build_app(
        workers=workers,
        run_timeout_s=run_timeout_s,
        data_dir=Path(data_dir),
        config=config,
        log=log,
        state_dir=state_dir,
        trusted_proxies=trusted_proxies,
        hosts=hosts,
    )
