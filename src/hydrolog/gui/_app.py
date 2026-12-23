"""The GUI's page as a :class:`~szkarpawa.server.Page` of ``hydrolog server``.

``hydrolog gui serve`` is ``hydrolog server`` with this page (ADR-0075). The page,
``web/`` at the app's root, computes nothing: it calls the
server's routes ``api/v1/<group>/<verb>`` relative to itself, so a host may mount the
app at any prefix, and the server keeps nothing of a visitor's, no session and no file.
The statistics the page offers are Statystyk's (Nogat ECO-108): the app also serves
Statystyk's API at ``statystyk/api/v1/``
(:data:`~hydrolog.gui._public.STATYSTYK_PREFIX`, Szkarpawa's server of
:data:`statystyk.TOOL`, :func:`statystyk_server`), with the app's number of workers
and run timeout; its workers start with the page's lifespan (or with its first run) and
end with it. Its runs count in a public GUI's daily totals, and the access log,
the proxy headers, the security headers, the request limit and the refusals of
this module cover it as they cover ``api/v1/``; its ``health`` is exempt from
the public limit and totals. Only the GUI serves it: ``hydrolog server`` does
not. After the APIs the page answers its own routes:

* ``GET api/terms``: ``{"terms", "operator_email", "gui"}``, the regulamin beside the
  page, the operator's address for „Zgłoś uwagę” and the deployment's GUIs for Nogat's
  app menu (``[nogat] gui`` of ``nogat.toml``, read at every request);
* ``POST api/stats/{event}``: one more of the daily totals the page counts itself;
* „Zgłoś uwagę” (Nogat DEV-15.12): ``POST api/feedback`` stores a report, its text and
  the context the page adds, in ``<data_dir>/hydrolog/feedback.sqlite3``;
* the admin panel (Nogat DEV-15.13), Nogat's kit shell at ``admin/`` (``admin`` answers
  ``308`` to it), on the core API ``api/admin/feedback``, ``api/admin/stats`` and
  ``api/admin/status``, which answers only the key of the file
  ``keys/hydrolog-admin-api.key``, else of the one ``HYDROLOG_ADMIN_API_KEY_FILE``
  names, in ``X-Admin-Key`` and refuses everything (``401 unauthorized``) without one;
* ``GET schemas/{file}``: a JSON Schema of the package, a file of the page;
* ``GET`` and ``HEAD health``: Szkarpawa's uptime check of Nogat DEV-15.21,
  ``{"status": "ok", "app": "hydrolog", "version"}`` with ``no-store``, read from
  nothing of the tool; a public GUI neither limits nor counts it
  (:data:`~hydrolog.gui._public.HEALTH`), the access log records it;
* ``GET /`` and ``GET index.html``: the start page, answered from memory with its Open
  Graph tags that name an address (``og:url``, ``og:image`` and its sub-properties)
  filled from Hydrolog's own entry of ``[nogat] gui`` (Nogat DEV-15.18,
  :func:`preview_tags`), read at every request; never from the request's ``Host``;
* ``GET terms.html``: the filled regulamin of a public deployment;
* the paths of releases before 0.11.1:
  ``regulamin.html`` answers ``308`` to ``terms.html``, and ``instrukcja`` and
  ``instrukcja/…`` answer ``308`` to the guide, ``guide/…``, the two examples by their
  old names to their new ones (:data:`MOVED_EXAMPLES`). Each ``Location`` is relative,
  so a host's prefix stays and the browser keeps the fragment.

An error of these routes is the server's problem document (``application/problem+json``
that is also ``hydrolog-error/1``, its ``title`` in the language of
``Accept-Language``); any other path under ``api/`` is ``404 not_found``, ``405
method_not_allowed`` for another method of one of them; under ``api/admin`` the admin
key is checked first, so without it such a path is ``401`` like every admin route
(Nogat DEV-15.13). Before the page the server's layer (Tuga's) answers ``health`` and
``api/v1/server`` and refuses a host the server does not answer for (``403 forbidden``,
``invalid_host``), a write from another site (``cross_site``) and a ``POST`` body that
is not JSON (``content_type``). Every other answer has the security headers of
:data:`SECURITY_HEADERS`, and a write from another port of the same host is refused
(``cross_site``; at Statystyk's API ``statystyk-error/1``, as every refusal of this
module there); ``Cache-Control`` is the API's own under ``api/v1/`` and
``statystyk/api/v1/``, ``no-store`` for the page's other ``api/`` routes, ``health`` and
the admin panel, ``no-cache`` for the page's files.

A deployment with ``[nogat.operator]`` in ``nogat.toml`` is public (Nogat DEV-15.7 to
DEV-15.11, :mod:`hydrolog.gui._public`): the app serves ``terms.html`` and names it
in ``nogat-server/1`` (Statystyk's too), limits the requests of each address and counts
its use in daily totals, ``analyses_run`` for every computation of either API answered
``ok`` but those of :data:`UNCOUNTED_GROUPS`. Given a
:class:`~szkarpawa.nogat_logging.ServerLog`, public or not, the server writes the access
log of Nogat DEV-12.4 (Statystyk's requests too, once) without the static content of
:data:`QUIET` (DEV-12.5).
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import hashlib
import html
import json
import logging
import mimetypes
import re
import secrets
import time
import weakref
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping, Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any, Final

import anyio
from starlette.applications import Starlette
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware import Middleware
from starlette.requests import ClientDisconnect, Request
from starlette.responses import (
    HTMLResponse,
    JSONResponse,
    PlainTextResponse,
    RedirectResponse,
    Response,
)
from starlette.routing import BaseRoute, Match, Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from statystyk import TOOL as STATYSTYK
from szkarpawa import API_BASE, credential, gui_addresses, resolve_setting
from szkarpawa.nogat_logging import ServerLog
from szkarpawa.server import (
    Page,
    ServerState,
    error_response,
    language_of,
    problem,
    problem_response,
    rest_problem,
)
from szkarpawa.server import create_app as create_server

import hydrolog
from hydrolog.exceptions import HydrologError, InvalidParameterError, NotFoundError
from hydrolog.gui import WEB_DIR
from hydrolog.gui._admin import status_document
from hydrolog.gui._feedback import (
    FILE_NAME,
    ID_MAX,
    LIST_LIMIT,
    LIST_LIMIT_MAX,
    REQUEST_MAX_BYTES,
    FeedbackStore,
    parse_read,
    parse_report,
)
from hydrolog.gui._public import (
    CATALOG_READS,
    HEALTH,
    STATS_FILE,
    STATYSTYK_PREFIX,
    DailyStats,
    Public,
    PublicGuard,
    RateLimiter,
    Upkeep,
    is_admin,
    is_api,
    load_public,
    route_path,
    stats_report,
)
from hydrolog.tool import ADMIN_API_KEY, TOOL

# The page's own types, whatever the host's registry says: on Windows it may map
# ``.js`` to ``text/plain``, and a browser refuses a module script of that type.
for _suffix, _type in (
    (".js", "text/javascript"),
    (".mjs", "text/javascript"),
    (".css", "text/css"),
):
    mimetypes.add_type(_type, _suffix)

TERMS_PAGE: Final = "terms.html"
"""The address of the regulamin beside the page (Nogat DEV-15.7)."""
MOVED_TERMS: Final = "regulamin.html"
"""The regulamin's address before 0.11.1: ``308`` to :data:`TERMS_PAGE`."""
GUIDE: Final = "guide/"
"""The guide's address beside the page (Nogat DEV-15.14)."""
MOVED_GUIDE: Final = "instrukcja"
"""The guide's folder before 0.11.1: it and each path below answer ``308``."""
MOVED_EXAMPLES: Final[Mapping[str, str]] = {
    "przyklady/siec.json": "examples/hydrolog_network_example.json",
    "przyklady/stacja.csv": "examples/hydrolog_station-series_example.csv",
}
"""The guide's examples before 0.11.1 (path below the guide: path now)."""
GUI_ADDRESS: Final = "../../"
"""The page's address relative to ``/api/v1/server``, ``gui`` of ``nogat-server/1``."""
STATYSTYK_GUI_ADDRESS: Final = "../../../"
"""The page's address relative to ``statystyk/api/v1/server``, ``gui`` of Statystyk's
``nogat-server/1``: the GUI served beside that API."""
STATS_EVENTS: Final[Mapping[str, str]] = {
    "station": "stations_opened",
    "download": "downloads",
}
"""What the page counts itself (``POST api/stats/{event}``): event -> daily total."""
STATS_DAYS: Final = 30
"""The days ``api/admin/stats`` gives without ``from`` (Nogat DEV-15.13)."""
UNCOUNTED_GROUPS: Final = frozenset({"commands", "view"})
"""The groups whose computations ``analyses_run`` leaves out: the catalog's own
documents and the views the page reads for itself."""
CONTENT_SECURITY_POLICY: Final = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
SECURITY_HEADERS: Final[tuple[tuple[str, str], ...]] = (
    ("content-security-policy", CONTENT_SECURITY_POLICY),
    ("x-frame-options", "DENY"),
    ("x-content-type-options", "nosniff"),
    ("referrer-policy", "no-referrer"),
    ("cross-origin-opener-policy", "same-origin"),
    ("cross-origin-resource-policy", "same-origin"),
    ("permissions-policy", "camera=(), microphone=(), geolocation=()"),
)
"""Headers of the page's responses; ``Cache-Control`` depends on the path."""
ADMIN_PAGE: Final = "/admin"
"""The admin page's path without its slash, which answers ``308`` to the page."""
SCHEMAS_DIR: Final = Path(hydrolog.__file__).resolve().parent / "schemas"
"""The JSON Schemas of the package, the page's files ``schemas/<file>``."""
TEND_S: Final = 10.0
"""How often a public GUI forgets ended windows and rewrites its totals when due [s]."""
QUIET: Final = rf"^/(css|src|vendor|nogat|schemas)/|^/theme-init\.js$|{CATALOG_READS}"
"""The static content of the access log (Nogat DEV-12.5): the page's files, the
package's schemas and the reads of the catalog, the same for every client, are logged
only when answered with 400 or more."""
PREVIEW_MARKER: Final = "<!-- og:address -->"
"""The line of the start page that the server replaces with :func:`preview_tags`."""
PREVIEW_IMAGE: Final = "nogat/og-image.png"
"""The social preview image beside the page, Nogat's ``design/social/hydrolog/``."""
PREVIEW_TAGLINE: Final = "Hydrologic calculations: tc, SCS-CN, hydrographs, routing"
"""The image's tagline, which the start page's description repeats (DEV-15.18)."""
START_PAGES: Final[tuple[tuple[str, str], ...]] = (
    ("/", ""),
    ("/index.html", "index.html"),
)
"""The start page's routes and each one's own path below the GUI's address."""

_API = "/api/"
_UNSAFE = frozenset({"POST", "PUT", "PATCH", "DELETE"})
_REFUSED_SITES = frozenset({"cross-site", "same-site"})
_JSON = "application/json"
_ALL_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
_LOG = logging.getLogger(__name__)

_Handler = Callable[[Request], Awaitable[Response]]


def _tool_of(scope: Scope) -> str:
    """Return the name of the tool whose API a request reaches.

    Statystyk's under :data:`~hydrolog.gui._public.STATYSTYK_PREFIX`, else Hydrolog's
    (its API and the page's own routes).
    """
    if route_path(scope).startswith(f"{STATYSTYK_PREFIX}/"):
        return STATYSTYK.name
    return TOOL.name


def _refusal(
    request: Request,
    code: str,
    message: str,
    details: Mapping[str, Any],
    *,
    hint: str | None = None,
    headers: Mapping[str, str] | None = None,
) -> Response:
    """Return the problem document of a refusal of the app's own (no exception)."""
    lang = language_of(request.headers.get("accept-language"))
    body = rest_problem(
        code,
        message,
        details,
        tool=_tool_of(request.scope),
        instance=request.url.path,
        lang=lang,
        hint=hint,
    )
    return problem_response(body, lang, headers)


def _admin_key() -> str | None:
    """Return the admin key now; ``None`` without one or with a file spoilt since.

    A file that cannot be used stops the start (:func:`build_app`); later the log gives
    the reason and the panel is shut, so that no answer and no log names the file.
    """
    try:
        return credential(TOOL.name, ADMIN_API_KEY)
    except HydrologError as error:
        _LOG.warning("The admin panel is shut: %s", (error.details or {}).get("reason"))
        return None


def _admin_refusal(request: Request) -> Response | None:
    """Return the ``401`` of a request without the admin key, ``None`` with it.

    The key is read on every request (a rotated key file applies at once) and
    compared in constant time with the bytes of ``X-Admin-Key``; without a key on the
    server the admin routes refuse every request.
    """
    expected = _admin_key()
    supplied = request.headers.get("x-admin-key")
    if expected is None:
        reason = "admin_key_not_configured"
        message = "No admin key is set on the server"
        hint = (
            "Put it in keys/hydrolog-admin-api.key of nogat's configuration directory "
            f"or in the file {ADMIN_API_KEY}_FILE names."
        )
    elif not supplied:
        reason = "admin_key_missing"
        message = "The admin API key is missing"
        hint = "Send it in the X-Admin-Key header."
    # Starlette decodes a header as Latin-1: these are the bytes the client sent
    elif not secrets.compare_digest(
        supplied.encode("latin-1"), expected.encode("utf-8")
    ):
        reason = "admin_key_invalid"
        message = "The admin API key is invalid"
        hint = "Send the configured key in the X-Admin-Key header."
    else:
        return None
    return _refusal(request, "unauthorized", message, {"reason": reason}, hint=hint)


def _query_int(
    request: Request, name: str, default: int, *, minimum: int, maximum: int
) -> int:
    """Return the whole-number query parameter ``name`` within its bounds."""
    text = request.query_params.get(name)
    if text is None:
        return default
    if re.fullmatch(r"-?[0-9]{1,30}", text) is None:
        raise InvalidParameterError(
            f"The parameter {name} must be a whole number, got {text!r}",
            details={
                "parameter": name,
                "reason": "type",
                "expected": "integer",
                "value": text,
            },
        )
    value = int(text)
    for reason, bound, outside in (
        ("minimum", minimum, value < minimum),
        ("maximum", maximum, value > maximum),
    ):
        if outside:
            raise InvalidParameterError(
                f"The parameter {name} must be {'>=' if reason == 'minimum' else '<='}"
                f" {bound}, got {value}",
                details={
                    "parameter": name,
                    "reason": reason,
                    reason: bound,
                    "value": value,
                },
            )
    return value


def _query_day(request: Request, name: str, default: date) -> date:
    """Return the query parameter ``name``, a UTC day ``YYYY-MM-DD``."""
    text = request.query_params.get(name)
    if text is None:
        return default
    try:
        if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text) is None:
            raise ValueError(text)
        return date.fromisoformat(text)
    except ValueError:
        raise InvalidParameterError(
            f"The parameter {name} must be a day YYYY-MM-DD, got {text!r}",
            details={
                "parameter": name,
                "reason": "format",
                "expected": "YYYY-MM-DD",
                "value": text,
            },
        ) from None


def _reject_constant(name: str) -> Any:
    raise ValueError(f"{name} is not JSON")


def _too_large(limit: int) -> InvalidParameterError:
    return InvalidParameterError(
        f"The request is larger than {limit} bytes",
        details={"reason": "too_large", "limit_bytes": limit},
    )


def _declared_length(request: Request) -> int | None:
    """Return ``Content-Length``, if the request has one."""
    text = request.headers.get("content-length")
    if text is None:
        return None
    if not text.isdigit():
        raise InvalidParameterError(
            "Content-Length must be a number of bytes",
            details={"reason": "content_length", "value": text},
        )
    return int(text)


async def _json_object(request: Request) -> dict[str, Any]:
    """Return the JSON object of a body of :data:`REQUEST_MAX_BYTES` at most.

    Raises
    ------
    InvalidParameterError
        Another media type than JSON (``content_type``), a larger body
        (``too_large``), no JSON (``invalid_json``) or JSON that is no object
        (``type``).
    """
    media_type = request.headers.get("content-type", "").partition(";")[0]
    if media_type.strip().lower() != _JSON:
        raise InvalidParameterError(
            f"The body must be {_JSON}",
            details={"reason": "content_type", "expected": _JSON},
        )
    limit = REQUEST_MAX_BYTES
    declared = _declared_length(request)
    if declared is not None and declared > limit:
        raise _too_large(limit)
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise _too_large(limit)
        chunks.append(chunk)
    try:
        value = json.loads(b"".join(chunks), parse_constant=_reject_constant)
    except (ValueError, RecursionError) as exc:
        raise InvalidParameterError(
            f"The body is not valid JSON: {exc}", details={"reason": "invalid_json"}
        ) from exc
    if not isinstance(value, dict):
        raise InvalidParameterError(
            "The body must be a JSON object",
            details={"reason": "type", "expected": "object"},
        )
    return value


def _endpoint(handler: _Handler) -> _Handler:
    """Wrap a handler of the page's API: an error is the server's problem document."""

    async def endpoint(request: Request) -> Response:
        try:
            return await handler(request)
        except (HydrologError, OSError) as error:
            return error_response(error, request, tool=TOOL.name)
        except ClientDisconnect:  # nobody reads the answer
            return Response(status_code=400)

    return endpoint


def _admin(handler: _Handler) -> _Handler:
    """Wrap a handler of the admin panel: it runs only with the admin key."""

    async def admin(request: Request) -> Response:
        refusal = _admin_refusal(request)
        return refusal if refusal is not None else await handler(request)

    return admin


def _unknown_route(routes: Sequence[BaseRoute]) -> _Handler:
    """Return the endpoint of a path under ``api/`` that no route of the page takes.

    A path of one of ``routes`` asked with another method is ``405
    method_not_allowed`` with ``Allow``; any other path, among them those of the
    private API the GUI had before it became a client of the server, ``404
    not_found``.
    """

    async def endpoint(request: Request) -> Response:
        allowed = [
            method
            for route in routes
            if isinstance(route, Route)
            and route.matches(request.scope)[0] == Match.PARTIAL
            for method in sorted(route.methods or ())
        ]
        if allowed:
            allow = ", ".join(dict.fromkeys(allowed))
            return _refusal(
                request,
                "method_not_allowed",
                f"The method {request.method} is not allowed here; allowed: {allow}",
                {"reason": "method", "method": request.method, "allowed": allow},
                headers={"Allow": allow},
            )
        path = request.url.path
        missing = NotFoundError(
            f"No route {path!r}", details={"reason": "unknown_route", "route": path}
        )
        return error_response(missing, request, tool=TOOL.name)

    return endpoint


def _cache_control(scope: Scope) -> str | None:
    """Return the ``Cache-Control`` of an answer; ``None`` keeps the API's own."""
    route = route_path(scope)
    if route.startswith((f"{API_BASE}/", f"{STATYSTYK_PREFIX}{API_BASE}/")):
        return None
    if route.startswith(_API) or route == HEALTH or is_admin(route):
        return "no-store"
    return "no-cache"


def _secure(headers: MutableHeaders, scope: Scope) -> None:
    """Set the security headers of every answer and its ``Cache-Control``.

    The page's files are revalidated (``no-cache``); the answers of the page's
    ``api/`` routes, of ``health`` and every answer of the admin panel are not stored
    (``no-store``, Nogat DEV-15.13, DEV-15.21); the APIs' (``api/v1/``,
    ``statystyk/api/v1/``) keep their own (a ``GET`` of a read-only command is
    ``public`` for an hour, AGI-6.8), ``no-store`` when they have none.
    """
    for name, value in SECURITY_HEADERS:
        headers[name] = value
    control = _cache_control(scope)
    if control is None:
        headers.setdefault("cache-control", "no-store")
    else:
        headers["cache-control"] = control


def _failure(scope: Scope, error: Exception) -> Response:
    """Return the ``500`` of a defect below that answered nothing.

    Under an API's path (:func:`~hydrolog.gui._public.is_api`) it is the problem
    document of ``internal_error`` of that API's tool, as the server answers it; a
    page's path gets Starlette's plain text. The server's handler logs the defect.
    """
    if not is_api(route_path(scope)):
        return PlainTextResponse("Internal Server Error", status_code=500)
    request = Request(scope)
    lang = language_of(request.headers.get("accept-language"))
    body = problem(error, tool=_tool_of(scope), instance=request.url.path, lang=lang)
    return problem_response(body, lang)


class _Guard:
    """Security headers of every response and the refusal of cross-site writes.

    ``POST``, ``PUT``, ``PATCH`` and ``DELETE`` are refused when ``Sec-Fetch-Site`` is
    ``cross-site`` or ``same-site``; ``Cache-Control`` is that of :func:`_secure`.
    """

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def guarded(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                _secure(MutableHeaders(scope=message), scope)
            await send(message)

        site = Headers(scope=scope).get("sec-fetch-site", "").lower()
        if scope["method"] in _UNSAFE and site in _REFUSED_SITES:
            refused = HydrologError(
                f"A {site} request may not change anything here",
                code="forbidden",
                details={"reason": "cross_site", "sec_fetch_site": site},
            )
            refusal = error_response(refused, Request(scope), tool=_tool_of(scope))
            await refusal(scope, receive, guarded)
            return
        try:
            await self.app(scope, receive, guarded)
        except Exception as error:
            if not started:  # a defect below that sent nothing
                await _failure(scope, error)(scope, receive, guarded)
            raise


def _rate_limited(scope: Scope, wait: int) -> Response:
    """Return the ``429`` of an API route over the request limit (Nogat DEV-15.9)."""
    return _refusal(
        Request(scope),
        "rate_limited",
        f"Too many requests from this address; try again in {wait} s",
        {"reason": "rate_limited", "retry_after_s": wait},
        hint=f"Wait {wait} s before the next request.",
    )


def _moved(target: str, request: Request) -> Response:
    """Return ``308`` to ``target``, relative to the request's folder, with its query.

    A relative address holds under a host's prefix, and the browser keeps the fragment
    of the old address (RFC 9110, section 10.2.2).
    """
    query = request.url.query
    return RedirectResponse(target + (f"?{query}" if query else ""), status_code=308)


async def _moved_terms(request: Request) -> Response:
    """``GET regulamin.html``: ``308`` to ``terms.html``."""
    return _moved(TERMS_PAGE, request)


async def _moved_guide(request: Request) -> Response:
    """``GET instrukcja`` and ``instrukcja/…``: ``308`` to ``guide/…``.

    The path below the guide stays, but the two examples take their new names
    (:data:`MOVED_EXAMPLES`); a renamed picture or stylesheet is not followed.
    """
    rest = request.path_params.get("rest")
    if rest is None:  # "instrukcja" without its slash: the guide is beside it
        return _moved(GUIDE, request)
    up = "../" * (rest.count("/") + 1)
    return _moved(up + GUIDE + MOVED_EXAMPLES.get(rest, rest), request)


async def _admin_page(request: Request) -> Response:
    """``GET admin``: ``308`` to ``admin/``, the panel (Nogat DEV-15.13).

    The address is relative, so it holds under a host's prefix.
    """
    query = request.url.query
    target = "admin/" + (f"?{query}" if query else "")
    return RedirectResponse(target, status_code=308)


def preview_tags(address: str | None, page: str, query: str) -> str:
    """Return the start page's Open Graph tags that name its address (DEV-15.18).

    Parameters
    ----------
    address : str or None
        Hydrolog's entry of ``[nogat] gui`` (:func:`szkarpawa.gui_addresses`,
        stripped and not blank); ``None`` gives ``""``, so the page never names an
        address the deployment did not give.
    page : str
        The page's own path below that address (``""`` for the start, ``index.html``),
        not the request's, so a host's mount prefix never doubles.
    query : str
        The request's query, kept in ``og:url`` after ``?`` when there is one.

    Returns
    -------
    str
        ``og:url``, ``og:image`` (:data:`PREVIEW_IMAGE` under the address),
        ``og:image:type``, ``og:image:width``, ``og:image:height`` and
        ``og:image:alt``, one ``<meta>`` a line, each value HTML-escaped.
    """
    if not address:
        return ""
    base = address if address.endswith("/") else f"{address}/"
    url = f"{base}{page}?{query}" if query else f"{base}{page}"
    tags = (
        ("og:url", url),
        ("og:image", f"{base}{PREVIEW_IMAGE}"),
        ("og:image:type", "image/png"),
        ("og:image:width", "1200"),
        ("og:image:height", "630"),
        ("og:image:alt", f"Hydrolog, Nogat ecosystem: {PREVIEW_TAGLINE}"),
    )
    return "\n".join(
        f'<meta property="{name}" content="{html.escape(value)}">'
        for name, value in tags
    )


def _start_page(gui: _Gui, start: str, page: str) -> _Handler:
    """Return the endpoint of the start page at ``page``, its address tags filled.

    The answer is ``text/html`` with an ``ETag`` of the filled page, so a browser
    revalidates it (``304``) as it did the file, and a changed address is a new page.
    """

    async def endpoint(request: Request) -> Response:
        table = await anyio.to_thread.run_sync(gui.gui_table)
        tags = preview_tags((table or {}).get(TOOL.name), page, request.url.query)
        body = start.replace(PREVIEW_MARKER, tags, 1).encode("utf-8")
        etag = f'"{hashlib.sha256(body).hexdigest()[:32]}"'
        asked = request.headers.get("if-none-match", "")
        if etag in (tag.strip(" W/") for tag in asked.split(",")):
            return Response(status_code=304, headers={"etag": etag})
        return HTMLResponse(body, headers={"etag": etag})

    return endpoint


class _Gui:
    """The page's state and the handlers of its routes.

    The reports, the deployment, its daily totals and their upkeep, and Statystyk's
    server, whose workers run with the page's lifespan.
    """

    def __init__(self, *, data_dir: Path, config: Mapping[str, Any] | None) -> None:
        self.started_at = datetime.now(UTC)
        self.started = time.monotonic()
        self.data_dir = data_dir / TOOL.name
        """``<data_dir>/hydrolog``: the reports and the daily totals."""
        self.reports = FeedbackStore(self.data_dir / FILE_NAME)
        self.config = config
        self.public: Public | None = load_public(config)
        self.stats: DailyStats | None = None
        self.upkeep: Upkeep | None = None
        if self.public is not None:
            self.stats = DailyStats(self.data_dir / STATS_FILE)
            limiter = RateLimiter(
                self.public.request_limit, self.public.request_window_s
            )
            self.upkeep = Upkeep(limiter, self.stats)
        self.statystyk: ServerState | None = None
        """The state of Statystyk's server the app mounts (:func:`statystyk_server`)."""
        self._finalizer = weakref.finalize(self, _flush, self.stats)

    def close(self) -> None:
        """Stop Statystyk's workers and write a public GUI's totals (once).

        The totals are also written at exit.
        """
        if self.statystyk is not None:
            self.statystyk.close()
        self._finalizer()

    def count(self, total: str) -> None:
        """Add one to a daily total of a public GUI (nothing otherwise)."""
        if self.stats is not None:
            self.stats.count(total)

    def computed(self, command: str) -> None:
        """Count a computation answered ``ok`` (:attr:`Page.computed`).

        ``analyses_run`` counts every command but those of :data:`UNCOUNTED_GROUPS`.
        """
        if command.partition(" ")[0] not in UNCOUNTED_GROUPS:
            self.count("analyses_run")

    def terms_entry(self, address: str = GUI_ADDRESS) -> dict[str, str] | None:
        """Return ``terms`` of ``nogat-server/1``: the regulamin's address and version.

        ``None`` when the GUI serves no regulamin; the address is relative to the API's
        ``server`` route, whence ``address`` is the page's (:data:`GUI_ADDRESS` from
        ``/api/v1/server``, :data:`STATYSTYK_GUI_ADDRESS` from Statystyk's).
        """
        public = self.public
        if public is None or public.terms is None or public.terms_version is None:
            return None
        return {"url": address + TERMS_PAGE, "version": public.terms_version}

    @contextlib.asynccontextmanager
    async def lifespan(self) -> AsyncIterator[None]:
        """Run Statystyk's workers and a public GUI's upkeep while the server runs.

        At the end it closes them (:meth:`close`).

        Starlette runs no lifespan of a mounted app, so the page's starts the workers of
        Statystyk's requests; those of its jobs, which only its keyed ``commands batch``
        needs, start with a first job. :meth:`close` stops them all.
        """
        if self.statystyk is not None:
            self.statystyk.runner.start()
        tending = None
        if self.upkeep is not None:
            tending = asyncio.ensure_future(_tend(self.upkeep))
        try:
            yield
        finally:
            if tending is not None:
                tending.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tending
            await anyio.to_thread.run_sync(self.close)

    # --- the deployment ---------------------------------------------------------------

    async def terms_page(self, request: Request) -> Response:
        """``GET terms.html``: a public deployment's filled regulamin, else 404."""
        page = None if self.public is None else self.public.terms
        if page is None:
            return PlainTextResponse("Not Found", status_code=404)
        return HTMLResponse(page)

    def gui_table(self) -> dict[str, str] | None:
        """Return ``[nogat] gui`` of the app's settings, else of the file now."""
        return gui_addresses(file_data=self.config)

    async def terms(self, request: Request) -> Response:
        """``GET api/terms``: ``{"terms", "operator_email", "gui"}``.

        ``terms`` is the regulamin's address beside the page, ``None`` when the GUI
        serves none; ``operator_email`` is ``[nogat.operator] email`` of a public
        deployment (Nogat DEV-15.7, DEV-15.12); ``gui`` is the deployment's table of
        GUI addresses (``[nogat] gui`` of ``nogat.toml``, read at every request;
        ``None`` without it), which the page gives Nogat's app menu (DEV-15.4,
        ADR-0027).
        """
        public = self.public
        gui = await anyio.to_thread.run_sync(self.gui_table)
        return JSONResponse(
            {
                "terms": TERMS_PAGE if public is not None and public.terms else None,
                "operator_email": None if public is None else public.operator_email,
                "gui": gui,
            }
        )

    async def stats_event(self, request: Request) -> Response:
        """``POST api/stats/{event}``: ``204``, one more of a daily total.

        ``station``: a station's series the page opened; ``download``: a file it
        saved. Nothing is counted when the GUI is not public.
        """
        event = request.path_params["event"]
        total = STATS_EVENTS.get(event)
        if total is None:
            raise NotFoundError(
                f"No total {event!r}",
                details={
                    "reason": "no_total",
                    "value": event,
                    "allowed": [*STATS_EVENTS],
                },
            )
        self.count(total)
        return Response(status_code=204)

    # --- „Zgłoś uwagę” and the admin panel --------------------------------------------

    async def feedback(self, request: Request) -> Response:
        """``POST api/feedback``: store a report; ``{"id", "status"}``.

        The body is ``{"message", "context"}`` and nothing else (Nogat DEV-15.12).
        """
        report = parse_report(
            await _json_object(request), app_version=hydrolog.__version__
        )
        number = await anyio.to_thread.run_sync(self.reports.add, report)
        return JSONResponse({"id": number, "status": "ok"})

    async def feedback_list(self, request: Request) -> Response:
        """``GET api/admin/feedback?limit=50&offset=0``: a page, newest first.

        The answer is ``{"items", "total", "unread_count"}``; ``limit`` is 1 to 200.
        """
        limit = _query_int(
            request, "limit", LIST_LIMIT, minimum=1, maximum=LIST_LIMIT_MAX
        )
        offset = _query_int(request, "offset", 0, minimum=0, maximum=ID_MAX)
        listing = await anyio.to_thread.run_sync(
            functools.partial(self.reports.listing, limit=limit, offset=offset)
        )
        return JSONResponse(listing)

    async def feedback_mark(self, request: Request) -> Response:
        """``PATCH api/admin/feedback/{id}`` with ``{"is_read": bool}``: the report."""
        number = request.path_params["feedback_id"]
        is_read = parse_read(await _json_object(request))
        report = await anyio.to_thread.run_sync(
            functools.partial(self.reports.set_read, number, is_read=is_read)
        )
        if report is None:
            raise _missing(number)
        return JSONResponse(report)

    async def feedback_delete(self, request: Request) -> Response:
        """``DELETE api/admin/feedback/{id}``: ``{"status": "deleted"}``."""
        number = request.path_params["feedback_id"]
        if not await anyio.to_thread.run_sync(self.reports.delete, number):
            raise _missing(number)
        return JSONResponse({"status": "deleted"})

    async def admin_stats(self, request: Request) -> Response:
        """``GET api/admin/stats?from=&to=``: ``{days, totals}`` (Nogat DEV-15.13).

        The days of ``stats.jsonl`` from ``from`` to ``to``, UTC days ``YYYY-MM-DD``
        both included: by default the last :data:`STATS_DAYS` up to today, the
        current day as counted so far. A GUI that is not public counts nothing, but
        gives the lines a public run left.
        """
        last = _query_day(request, "to", datetime.now(UTC).date())
        first = _query_day(request, "from", last - timedelta(days=STATS_DAYS - 1))
        if first > last:
            raise InvalidParameterError(
                f"The day from ({first}) is after the day to ({last})",
                details={
                    "parameter": "from",
                    "reason": "maximum",
                    "maximum": last.isoformat(),
                    "value": first.isoformat(),
                },
            )
        today = None if self.stats is None else self.stats.snapshot()
        report = await anyio.to_thread.run_sync(
            stats_report,
            self.data_dir / STATS_FILE,
            first.isoformat(),
            last.isoformat(),
            today,
        )
        return JSONResponse(report)

    async def admin_status(self, request: Request) -> Response:
        """``GET api/admin/status``: the server and its checks (Nogat DEV-15.13).

        The checks are ``data_dir`` and ``feedback_db``
        (:mod:`hydrolog.gui._admin`).
        """
        document = await anyio.to_thread.run_sync(
            functools.partial(
                status_document,
                version=hydrolog.__version__,
                started_at=self.started_at,
                uptime_s=time.monotonic() - self.started,
                data_dir=self.data_dir,
                reports=self.reports,
            )
        )
        return JSONResponse(document)


def _missing(number: int) -> NotFoundError:
    """Return the ``404`` of a report that does not exist (``feedback_not_found``)."""
    return NotFoundError(
        f"Feedback {number} not found",
        details={"reason": "feedback_not_found", "feedback_id": number},
    )


def _flush(stats: DailyStats | None) -> None:
    if stats is not None:
        stats.flush()


def _answered_hosts(gui: _Gui, hosts: Sequence[str]) -> list[str]:
    """Return the names both servers of the app answer for beside this computer's.

    Those of the caller, of Hydrolog's setting ``hosts`` and of the addresses of
    ``[nogat] gui`` (an entry that is a path of the same origin names none).
    """
    setting = resolve_setting("hosts", tool=TOOL, file_data=gui.config).value
    addresses = (gui.gui_table() or {}).values()
    return [
        *hosts,
        *filter(None, setting.split(",")),
        *(address for address in addresses if "://" in address),
    ]


def statystyk_server(
    gui: _Gui, *, workers: int, run_timeout_s: float, hosts: Sequence[str]
) -> Starlette:
    """Return Statystyk's server, which the GUI's app mounts (Nogat ECO-108).

    It is mounted at :data:`~hydrolog.gui._public.STATYSTYK_PREFIX`: Szkarpawa's app of
    :data:`statystyk.TOOL`, where the page's statistics run:
    ``workers`` workers of its requests, each run within ``run_timeout_s``, as
    Hydrolog's. Its ``nogat-server/1`` names the page beside it
    (:data:`STATYSTYK_GUI_ADDRESS`) and a public GUI's regulamin, and each of its runs
    answered ``ok`` counts in the GUI's daily totals (:meth:`_Gui.computed`). The GUI's
    app around it applies the proxy headers (it trusts no proxy itself), writes the
    access log and guards the requests; it answers for the same ``hosts`` and keeps no
    job on disk.
    """
    return create_server(
        STATYSTYK,
        workers=workers,
        run_timeout_s=run_timeout_s,
        hosts=hosts,
        trusted_proxies=(),
        page=Page(
            routes=(),
            gui=STATYSTYK_GUI_ADDRESS,
            terms=gui.terms_entry(STATYSTYK_GUI_ADDRESS),
            computed=gui.computed,
            public=gui.public is not None,
        ),
    )


def build_app(
    *,
    workers: int,
    run_timeout_s: float,
    data_dir: Path,
    config: Mapping[str, Any] | None = None,
    log: ServerLog | None = None,
    state_dir: Path | None = None,
    trusted_proxies: str | Sequence[str] | None = None,
    hosts: Sequence[str] = (),
) -> Starlette:
    """Build the app; see :func:`hydrolog.gui.create_app`."""
    credential(TOOL.name, ADMIN_API_KEY)  # an unusable key file stops the start
    gui = _Gui(data_dir=data_dir, config=config)
    answered = _answered_hosts(gui, hosts)
    statystyk = statystyk_server(
        gui, workers=workers, run_timeout_s=run_timeout_s, hosts=answered
    )
    gui.statystyk = statystyk.state.server
    report = "/api/admin/feedback/{feedback_id:int}"
    api: list[BaseRoute] = [
        Route("/api/terms", _endpoint(gui.terms), methods=["GET"]),
        Route("/api/stats/{event}", _endpoint(gui.stats_event), methods=["POST"]),
        Route("/api/feedback", _endpoint(gui.feedback), methods=["POST"]),
        Route(
            "/api/admin/feedback",
            _endpoint(_admin(gui.feedback_list)),
            methods=["GET"],
        ),
        Route(report, _endpoint(_admin(gui.feedback_mark)), methods=["PATCH"]),
        Route(report, _endpoint(_admin(gui.feedback_delete)), methods=["DELETE"]),
        Route("/api/admin/stats", _endpoint(_admin(gui.admin_stats)), methods=["GET"]),
        Route(
            "/api/admin/status", _endpoint(_admin(gui.admin_status)), methods=["GET"]
        ),
    ]
    routes: list[BaseRoute] = [
        Route(f"/{TERMS_PAGE}", gui.terms_page, methods=["GET"]),
        Route(f"/{MOVED_TERMS}", _moved_terms, methods=["GET"]),
        Route(f"/{MOVED_GUIDE}", _moved_guide, methods=["GET"]),
        Route(f"/{MOVED_GUIDE}/{{rest:path}}", _moved_guide, methods=["GET"]),
        Route(ADMIN_PAGE, _admin_page, methods=["GET"]),
        *api,
        *(
            Route(path, _endpoint(_admin(_unknown_route(api))), methods=[*_ALL_METHODS])
            for path in ("/api/admin", "/api/admin/{rest:path}")
        ),
        Route(f"{_API}{{rest:path}}", _unknown_route(api), methods=list(_ALL_METHODS)),
        Mount(STATYSTYK_PREFIX, app=statystyk),
        Mount("/schemas", app=StaticFiles(directory=SCHEMAS_DIR)),
        *_start_routes(gui),
        Mount("/", app=StaticFiles(directory=WEB_DIR, html=True, check_dir=False)),
    ]
    middleware = [Middleware(_Guard)]
    if gui.upkeep is not None:
        middleware.insert(
            0,
            Middleware(
                PublicGuard, upkeep=gui.upkeep, refusal=_rate_limited, secure=_secure
            ),
        )
    page = Page(
        routes=routes,
        middleware=middleware,
        gui=GUI_ADDRESS,
        terms=gui.terms_entry(),
        computed=gui.computed,
        lifespan=gui.lifespan,
        public=gui.public is not None,
        state=gui,
        quiet=QUIET,
    )
    return create_server(
        TOOL,
        workers=workers,
        run_timeout_s=run_timeout_s,
        state_dir=state_dir,
        trusted_proxies=trusted_proxies,
        hosts=answered,
        page=page,
        log=log,
    )


def _start_routes(gui: _Gui) -> list[BaseRoute]:
    """Return the routes of the start page (:data:`START_PAGES`); none without it."""
    index = WEB_DIR / "index.html"
    if not index.is_file():
        return []
    start = index.read_text(encoding="utf-8")
    return [
        Route(path, _start_page(gui, start, page), methods=["GET"])
        for path, page in START_PAGES
    ]


async def _tend(upkeep: Upkeep) -> None:
    """Tend the limit and the totals every :data:`TEND_S` seconds until cancelled."""
    while True:
        await asyncio.sleep(TEND_S)
        try:
            await upkeep.tend()
        except Exception:  # the next round tries again
            _LOG.exception("The upkeep of the public GUI failed")
