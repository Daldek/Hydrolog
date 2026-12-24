"""The standalone GUI server: ``hydrolog gui serve`` (ADR-0075).

:func:`serve` is Szkarpawa's :func:`szkarpawa.server.serve` of Hydrolog's tool with the
GUI's app (:func:`hydrolog.gui.create_app`): the same server, its ``/api/v1`` and the
page. It binds the address and blocks until Ctrl+C or ``SIGTERM``, which stop it
gracefully: it returns, so the command ends with exit code 0. It keeps Nogat's logs
(DEV-12.4 to DEV-12.9) in ``<state_dir>/hydrolog/logs``; its record ``start`` on
standard error names the address once it listens. It has no sign-in: anyone who reaches
the address can use it, so beyond loopback it belongs behind an authenticating proxy
(``docs/USAGE.md``). It answers for the address it listens on; behind ``0.0.0.0`` the
setting ``hosts`` or ``[nogat] gui`` names the server. :func:`url_of` and
:func:`loopback` are the server's.

Importing this module imports neither Starlette nor uvicorn.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from szkarpawa.server import loopback, url_of

if TYPE_CHECKING:
    from starlette.applications import Starlette
    from szkarpawa.nogat_logging import ServerLog

__all__ = ["loopback", "serve", "url_of"]


def serve(
    *,
    host: str,
    port: int,
    open_browser: bool,
    warnings: Sequence[tuple[str, str]] = (),
) -> dict[str, Any]:
    """Serve the GUI until Ctrl+C or ``SIGTERM``.

    Parameters
    ----------
    host : str
        Address to listen on (``127.0.0.1`` for this computer only).
    port : int
        TCP port (``0`` takes a free one; the record ``start`` names it).
    open_browser : bool
        Open the page in the default browser once the server listens.
    warnings : sequence of (str, str), optional
        ``(event, message)`` warnings of the caller, written as app records of the
        log once it has started, never on standard error (Nogat DEV-12.7).

    Returns
    -------
    dict
        ``url`` (the page), ``started_at`` and ``stopped_at`` (UTC, ISO 8601).

    Raises
    ------
    MissingDependencyError
        If the ``gui`` extra (Starlette, uvicorn) is not installed.
    ConflictError
        If the port is in use (``details.reason`` ``port_in_use``).
    InvalidParameterError
        If ``host`` cannot be resolved (``details.reason`` ``invalid_host``).
    """
    from szkarpawa.server import serve as serve_server

    from hydrolog.gui import create_app
    from hydrolog.gui._extra import INSTALL_HINT
    from hydrolog.tool import TOOL

    # all addresses (0.0.0.0) are no name of the server
    hosts = () if host in ("", "0.0.0.0", "::") else (url_of(host, port),)

    def make_app(log: ServerLog, state_dir: Path) -> Starlette:
        return create_app(log=log, state_dir=state_dir, hosts=hosts)

    return serve_server(
        TOOL,
        host=host,
        port=port,
        open_browser=open_browser,
        make_app=make_app,
        warnings=warnings,
        extra="gui",
        hint=INSTALL_HINT,
    )
