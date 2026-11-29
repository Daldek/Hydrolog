"""Hydrolog's web GUI: a page and its server, alone or hosted by Nogat (extra ``gui``).

Plan 2026-11-02 (``docs/plans/2026-11-02-hydrolog-gui.md``). The page (``web/``, Preact
modules without a build) computes nothing: every hydrological value comes from the
catalog through ``hydrolog server`` (:mod:`hydrolog.server`, ADR-0075), whose routes
``api/v1/<group>/<verb>`` the page calls; they run :func:`~hydrolog.catalog.run_command`
in warm worker processes, and nothing of a visitor's is kept on the server.

* :func:`serve` -- the standalone server (``hydrolog gui serve``, ``127.0.0.1:8070``
  by default); it blocks until Ctrl+C or ``SIGTERM``.
* :func:`create_app` -- the ASGI app; a host mounts it at a prefix of its origin.
* :func:`gui_module` -- the description of the module that Nogat's GUI platform finds
  through the entry point group ``nogat.gui``.

Importing this package does not import Starlette or uvicorn; :func:`create_app` and
:func:`serve` raise :class:`~hydrolog.exceptions.MissingDependencyError`
(``pip install "hydrolog[gui]"``) when the extra is missing.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from hydrolog.gui._extra import require_gui_extra
from hydrolog.gui.server import serve

if TYPE_CHECKING:
    from starlette.applications import Starlette

    from hydrolog.server.nogat_logging import ServerLog

__all__ = ["SECTIONS", "WEB_DIR", "GuiModule", "create_app", "gui_module", "serve"]

WEB_DIR: Final = Path(__file__).resolve().parent / "web"
"""The page's directory (package data ``gui/web/**``)."""
SECTIONS: Final[tuple[tuple[str, str], ...]] = (
    ("hydrogram", "Hydrogram zlewni"),
    ("siec", "Sieć i trasowanie"),
    ("statystyka", "Statystyka przepływów"),
    ("kalkulatory", "Kalkulatory"),
    ("polecenia", "Wszystkie polecenia"),
)
"""The sections of the page: the id of its address (``#hydrogram``) and its title."""


@dataclass(frozen=True)
class GuiModule:
    """A GUI module as Nogat's GUI platform hosts it (plan D4; a proposal to Nogat).

    Attributes
    ----------
    name : str
        Id of the module (``"hydrolog"``).
    title : str
        Title shown by the host.
    web : Path
        Directory of the page's static files.
    index : str
        The page, relative to ``web``.
    sections : tuple of (str, str)
        The sections: the fragment of the address and the Polish title.
    app : callable
        :func:`create_app`: ``app(work_root=...)`` returns the ASGI app that serves
        ``web`` and answers ``api/...`` relative to the page, at any prefix
        (``data_dir=`` places the reports of „Zgłoś uwagę”).
    """

    name: str
    title: str
    web: Path
    index: str
    sections: tuple[tuple[str, str], ...]
    app: Callable[..., Starlette]


def create_app(
    *,
    workers: int = 2,
    run_timeout_s: float = 30.0,
    data_dir: Path | None = None,
    config: Mapping[str, Any] | None = None,
    log: ServerLog | None = None,
    state_dir: Path | None = None,
    trusted_proxies: str | Sequence[str] | None = None,
) -> Starlette:
    """Create the ASGI app of the GUI: ``hydrolog server`` with the page.

    The app is the server's (:func:`hydrolog.server.create_app`), its API at
    ``api/v1`` relative to the page: the catalog's routes, ``nogat-server/1`` with the
    page's address and regulamin, OpenAPI and the jobs. Beside it the page has its
    files at the root, ``schemas/<file>``, ``regulamin.html``, ``admin/`` and its routes
    ``api/terms``, ``api/stats/{event}``, ``api/feedback`` and ``api/admin/...``
    (:mod:`hydrolog.gui._app`). Nothing of a visitor's is kept on the server: no
    session, no file. The worker processes start with the app's lifespan, or with the
    first run when a host does not run the lifespan of a mounted app; they end with
    the lifespan, or when the interpreter exits.

    Parameters
    ----------
    workers : int, optional
        Worker processes of the requests' runs (at least 1).
    run_timeout_s : float, optional
        Longest run of a request [s]; a longer one ends ``cancelled`` (``timeout``).
    data_dir : Path, optional
        The shared data directory (DEV-18.2): the reports of „Zgłoś uwagę” go to
        ``<data_dir>/hydrolog/feedback.sqlite3``, created by the first report, and a
        public GUI's daily totals to ``<data_dir>/hydrolog/stats.jsonl``; ``None``
        (default) takes the setting ``data_dir`` (``HYDROLOG_DATA_DIR``,
        ``NOGAT_DATA_DIR``, ``nogat.toml``, else the user data directory of
        ``nogat``). The admin routes answer only the key of
        ``HYDROLOG_ADMIN_API_KEY`` or ``HYDROLOG_ADMIN_API_KEY_FILE``, read on every
        request.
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
    from hydrolog._settings import TOOL, resolve_setting
    from hydrolog.gui._app import build_app

    if data_dir is None:
        data_dir = Path(resolve_setting("data_dir", file_data=config).value)
    return build_app(
        workers=workers,
        run_timeout_s=run_timeout_s,
        data_dir=Path(data_dir),
        config=config,
        log=log,
        jobs_file=None if state_dir is None else Path(state_dir) / TOOL / "jobs.json",
        trusted_proxies=trusted_proxies,
    )


def gui_module() -> GuiModule:
    """Describe the GUI for Nogat's GUI platform (entry point ``nogat.gui``).

    Returns
    -------
    GuiModule
        ``name="hydrolog"``, ``title="Hydrolog"``, the page's directory and
        ``index.html``, the five sections and :func:`create_app`.
    """
    return GuiModule(
        name="hydrolog",
        title="Hydrolog",
        web=WEB_DIR,
        index="index.html",
        sections=SECTIONS,
        app=create_app,
    )
