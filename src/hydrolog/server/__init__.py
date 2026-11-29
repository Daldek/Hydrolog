"""``hydrolog server``: the REST interface of the command catalog (extra ``server``).

Nogat AGI §6, ECO-095, ADR-0075 (the Latarnik plan's step H1). Every command with a
route is served at ``/api/v1/<group>/<verb>`` and answers the ``hydrolog-result/1``
envelope; errors are ``application/problem+json`` with the fields of
``hydrolog-error/1``; ``GET /api/v1/server`` is ``nogat-server/1``, ``GET
/api/v1/openapi.json`` the OpenAPI 3.1 document, and the ``long`` commands also run as
jobs, ``nogat-job/1``, at ``POST /api/v1/jobs``. The server takes no file path (an
option with a ``path_role`` is ``forbidden``: the inline forms carry the data) and
writes no file; the commands whose ``rest.key`` is true need its key in ``X-API-Key``
(``HYDROLOG_API_KEY`` or ``HYDROLOG_API_KEY_FILE``). ``hydrolog gui serve`` is the same
server with the GUI's page (:mod:`hydrolog.gui`).

* :func:`serve` -- bind ``127.0.0.1:8070`` (by default), serve until Ctrl+C or
  ``SIGTERM``, with Nogat's logs in ``<state_dir>/hydrolog/logs``;
* :func:`create_app` -- the ASGI app.

The modules: ``_routes`` (the routes of the catalog), ``_problems`` (the problem
documents), ``_jobs`` (the jobs), ``_cache`` (the provider's cache), ``_openapi`` (the
OpenAPI document and ``nogat-server/1``), ``_runner`` and ``_worker`` (warm worker
processes), ``_app`` (the Starlette app), ``_serving`` (uvicorn with Nogat's logs) and
``nogat_logging`` (Nogat's reference module, copied byte for byte, ADR-0037).
Importing this package imports neither Starlette nor uvicorn.
"""

from __future__ import annotations

import errno
import importlib
import socket
import sys
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from hydrolog.exceptions import (
    ConflictError,
    InvalidParameterError,
    MissingDependencyError,
)

if TYPE_CHECKING:
    from starlette.applications import Starlette

    from hydrolog.server.nogat_logging import ServerLog

__all__ = [
    "DEFAULT_HOST",
    "DEFAULT_PORT",
    "INSTALL_HINT",
    "REQUIREMENTS",
    "create_app",
    "require_server_extra",
    "serve",
    "url_of",
]

DEFAULT_HOST: Final = "127.0.0.1"
"""The address the server listens on by default: this computer only (AGI-6.9)."""
DEFAULT_PORT: Final = 8070
"""The port of Hydrolog's one process, its API and its GUI (``gui serve``)."""
REQUIREMENTS: Final = ("starlette>=1.10,<2", "uvicorn>=0.54,<1")
"""Requirements of the extra ``server``; ``pyproject.toml`` says the same."""
INSTALL_HINT: Final = 'pip install "hydrolog[server]"'
"""Command that installs the extra, as shown in the ``missing_dependency`` error."""
_MODULES: Final = ("starlette", "uvicorn")
_IN_USE = frozenset(
    code
    for code in (errno.EADDRINUSE, getattr(errno, "WSAEADDRINUSE", None))
    if code is not None
)


def require_server_extra(extra: str = "server", hint: str = INSTALL_HINT) -> None:
    """Raise :class:`MissingDependencyError` unless Starlette and uvicorn import.

    Parameters
    ----------
    extra : str, optional
        The extra named in the error (``gui`` for ``hydrolog gui serve``).
    hint : str, optional
        The command that installs it.

    Raises
    ------
    MissingDependencyError
        If a package of the extra is missing; ``hint`` says how to install it.
    """
    for module in _MODULES:
        try:
            importlib.import_module(module)
        except ImportError as exc:
            raise MissingDependencyError(
                f"The server needs the '{extra}' extra ({', '.join(REQUIREMENTS)}): "
                f"cannot import {module!r} ({exc})",
                hint=hint,
                details={"extra": extra, "module": module},
            ) from exc


def create_app(
    *,
    workers: int = 2,
    run_timeout_s: float = 30.0,
    job_workers: int = 1,
    job_timeout_s: float = 600.0,
    job_keep_s: float = 3600.0,
    jobs_per_client: int = 2,
    state_dir: Path | None = None,
    trusted_proxies: str | Sequence[str] | None = None,
    log: ServerLog | None = None,
) -> Starlette:
    """Create the ASGI app of ``hydrolog server``.

    The worker processes start with the app's lifespan, or with the first run; they
    end with the lifespan, or when the interpreter exits.

    Parameters
    ----------
    workers : int, optional
        Worker processes of the requests' runs (at least 1).
    run_timeout_s : float, optional
        Longest run of a request [s]; a longer one ends ``cancelled`` (``timeout``).
    job_workers : int, optional
        Worker processes of the jobs (at least 1), apart from the requests'.
    job_timeout_s : float, optional
        Longest run of a job [s].
    job_keep_s : float, optional
        How long an ended job is kept [s] (then ``not_found``, ``job_expired``).
    jobs_per_client : int, optional
        Most active jobs of one client address.
    state_dir : Path, optional
        The shared state directory: the ids and times of the active jobs go to
        ``<state_dir>/hydrolog/jobs.json``, so that the next start keeps them
        ``interrupted``; ``None`` (default) keeps nothing on disk.
    trusted_proxies : str or sequence of str, optional
        The addresses whose ``X-Forwarded-For`` and ``X-Forwarded-Proto`` are
        believed (AGI-6.9); ``None`` (default) reads ``FORWARDED_ALLOW_IPS``, else
        ``127.0.0.1``.
    log : ServerLog, optional
        Nogat's logs: with it the app's outermost middleware but the proxy headers is
        the access log (DEV-12.4 to DEV-12.9).

    Returns
    -------
    starlette.applications.Starlette
        The app.

    Raises
    ------
    MissingDependencyError
        If the ``server`` extra (Starlette, uvicorn) is not installed.
    InvalidParameterError
        If a count is below 1 or a time is not positive.
    """
    for name, count in (
        ("workers", workers),
        ("job_workers", job_workers),
        ("jobs_per_client", jobs_per_client),
    ):
        if isinstance(count, bool) or not isinstance(count, int) or count < 1:
            raise InvalidParameterError(
                f"{name} must be an integer >= 1, got {count!r}",
                details={"option": name, "reason": "minimum", "minimum": 1},
            )
    for name, seconds in (
        ("run_timeout_s", run_timeout_s),
        ("job_timeout_s", job_timeout_s),
        ("job_keep_s", job_keep_s),
    ):
        if not seconds > 0:
            raise InvalidParameterError(
                f"{name} must be > 0, got {seconds!r}",
                details={
                    "option": name,
                    "reason": "exclusive_minimum",
                    "exclusive_minimum": 0,
                },
            )
    require_server_extra()
    from hydrolog._settings import TOOL
    from hydrolog.server._app import build_app

    return build_app(
        workers=workers,
        run_timeout_s=run_timeout_s,
        job_workers=job_workers,
        job_timeout_s=job_timeout_s,
        job_keep_s=job_keep_s,
        jobs_per_client=jobs_per_client,
        jobs_file=None if state_dir is None else Path(state_dir) / TOOL / "jobs.json",
        trusted_proxies=trusted_proxies,
        log=log,
    )


def _now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def url_of(host: str, port: int) -> str:
    """Return the address of the server, ``http://<host>:<port>/``.

    Parameters
    ----------
    host : str
        Host name or address; an IPv6 address is put in brackets.
    port : int
        TCP port.

    Returns
    -------
    str
        The URL.
    """
    shown = f"[{host}]" if ":" in host else host
    return f"http://{shown}:{port}/"


def bind(host: str, port: int) -> socket.socket:
    """Return a listening socket bound to ``host:port`` (port 0: a free one).

    Raises
    ------
    InvalidParameterError
        If ``host`` cannot be resolved (``details.reason`` ``invalid_host``).
    ConflictError
        If the port is in use (``details.reason`` ``port_in_use``).
    """
    try:
        family, kind, proto, _, address = socket.getaddrinfo(
            host, port, type=socket.SOCK_STREAM, flags=socket.AI_PASSIVE
        )[0]
    except socket.gaierror as exc:
        raise InvalidParameterError(
            f"Option 'host': cannot resolve {host!r} ({exc})",
            details={"option": "host", "reason": "invalid_host", "value": host},
        ) from exc
    listener = socket.socket(family, kind, proto)
    try:
        if sys.platform != "win32":  # on Windows the option would share the port
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(address)
        listener.listen()
    except OSError as exc:
        listener.close()
        if exc.errno in _IN_USE:
            raise ConflictError(
                f"Port {port} of {host} is in use",
                details={"reason": "port_in_use", "host": host, "port": port},
                hint="Stop the program that uses it or choose another with --port.",
            ) from exc
        raise
    return listener


def serve(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    open_browser: bool = False,
    make_app: Callable[[ServerLog, Path], Starlette] | None = None,
    warnings: Sequence[tuple[str, str]] = (),
    extra: str = "server",
    hint: str = INSTALL_HINT,
) -> dict[str, Any]:
    """Serve until Ctrl+C or ``SIGTERM``.

    It keeps Nogat's logs (DEV-12.4 to DEV-12.9) in ``<state_dir>/hydrolog/logs``;
    its record ``start`` on standard error names the address once it listens.

    Parameters
    ----------
    host : str, optional
        Address to listen on (``127.0.0.1``: this computer only).
    port : int, optional
        TCP port (``0`` takes a free one; the record ``start`` names it).
    open_browser : bool, optional
        Open the address in the default browser once the server listens.
    make_app : callable, optional
        ``(log, state_dir) -> app``; :func:`create_app` with the log and the state
        directory by default (``hydrolog gui serve`` gives the GUI's).
    warnings : sequence of (str, str), optional
        ``(event, message)`` warnings of the caller, written as app records of the
        log once it has started, never on standard error (Nogat DEV-12.7).
    extra, hint : str, optional
        The extra and its install command named when Starlette or uvicorn is
        missing.

    Returns
    -------
    dict
        ``url``, ``started_at`` and ``stopped_at`` (UTC, ISO 8601).

    Raises
    ------
    MissingDependencyError
        If the extra (Starlette, uvicorn) is not installed.
    ConflictError
        If the port is in use (``details.reason`` ``port_in_use``).
    InvalidParameterError
        If ``host`` cannot be resolved (``details.reason`` ``invalid_host``).
    """
    from hydrolog import __version__
    from hydrolog._settings import TOOL, resolve_setting

    require_server_extra(extra, hint)
    from hydrolog.server._serving import run
    from hydrolog.server.nogat_logging import ServerLog

    state_dir = Path(resolve_setting("state_dir").value)
    log = ServerLog(TOOL, __version__, state_dir / TOOL / "logs")
    build = make_app or (lambda log, state: create_app(log=log, state_dir=state))
    listener = bind(host, port)
    try:
        url = url_of(host, listener.getsockname()[1])
        started_at = _now()
        run(
            lambda: build(log, state_dir),
            listener,
            url=url,
            open_browser=open_browser,
            log=log,
            warnings=warnings,
        )
    finally:
        listener.close()
    return {"url": url, "started_at": started_at, "stopped_at": _now()}
