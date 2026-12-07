"""Exceptions and the error-code registry of Hydrolog, the framework's (Nogat ECO-106).

Hydrolog's errors are those of Szkarpawa, the framework of the Nogat computation tools
it is built on (:mod:`szkarpawa.exceptions`): :class:`HydrologError` is
:class:`szkarpawa.SzkarpawaError`, the base of every error of a tool on Szkarpawa, and
the classes below are Szkarpawa's, so ``except HydrologError`` catches every error of
Hydrolog, the framework's validation of a command included. Every error carries a
machine-readable ``code`` from the Nogat error registry (ERR-3), JSON-compatible
``details`` and an optional one-line ``hint``; each class has a default code, and a
raise site may pass another registered code with ``code=``. :func:`error_document`
describes an exception as a ``hydrolog-error/1`` document, the same in the CLI, the
MCP server, the REST server and for Python callers.

Notes
-----
Messages are English; only the registry titles are localized (``lang="pl"`` or
``"en"``). :class:`InvalidParameterError` is also a :class:`ValueError`, so ``except
ValueError`` handlers keep catching invalid arguments; :func:`error_document` checks
:class:`HydrologError` first, so it never reports such an error as a bug.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Any, Final, Literal

from szkarpawa.exceptions import ERROR_CODES as _REGISTRY
from szkarpawa.exceptions import (
    CalculationError,
    ConflictError,
    ErrorCode,
    ErrorSpec,
    ForbiddenPathError,
    InputDataError,
    InvalidParameterError,
    MissingDependencyError,
    NotFoundError,
    OutputError,
    SzkarpawaError,
)
from szkarpawa.exceptions import error_document as _error_document

__all__ = [
    "ERROR_CODES",
    "ERROR_SCHEMA",
    "CalculationError",
    "ConflictError",
    "ErrorCode",
    "ErrorSpec",
    "ForbiddenPathError",
    "HydrologError",
    "InputDataError",
    "InvalidParameterError",
    "MissingDependencyError",
    "NotFoundError",
    "OutputError",
    "error_document",
]

HydrologError = SzkarpawaError
"""Base exception of every Hydrolog error: :class:`szkarpawa.SzkarpawaError`."""

ERROR_SCHEMA: Final = "hydrolog-error/1"
"""Value of the ``schema`` key of an error document."""

_USED_CODES: Final = (
    "internal_error",
    "validation_error",
    "not_found",
    "conflict",
    "source_unavailable",
    "missing_dependency",
    "data_error",
    "io_error",
    "forbidden",
    "calculation_error",
    "cancelled",
    "terminated",
)
"""Registry codes that Hydrolog can end a call with (ERR-1: none of its own);
``source_unavailable`` is the PMAXTP of IMGW-PIB that ``precip pmaxtp`` fetches."""

ERROR_CODES: Mapping[str, ErrorSpec] = MappingProxyType(
    {code: spec for code, spec in _REGISTRY.items() if code in _USED_CODES}
)
"""The registry codes Hydrolog uses, keyed by code, in the order of the registry."""


def error_document(
    exc: BaseException,
    command: str | None = None,
    lang: Literal["pl", "en"] = "en",
) -> dict[str, Any]:
    """Describe an exception as a ``hydrolog-error/1`` document.

    The document is the CLI stderr line (``--json``), the content of an MCP
    ``isError`` result and the body of a REST problem. A :class:`HydrologError` keeps
    its ``code``, ``hint`` and ``details``. An :class:`OSError` that no operation
    wrapped is reported as ``io_error`` (``details``: ``errno`` name and ``path``).
    Every other exception is a bug and becomes ``internal_error`` with the exception
    class in ``details["exception"]``.

    Parameters
    ----------
    exc : BaseException
        The exception to describe.
    command : str or None, optional
        Catalog name of the failed command (``"tc kirpich"``), if known.
    lang : {"pl", "en"}, optional
        Language of ``title`` (machine output is English, AGI-9.2); ``message`` and
        ``hint`` are always English.

    Returns
    -------
    dict
        ``{"schema": "hydrolog-error/1", "code", "title", "message", "hint",
        "details", "exit_code", "command"}``; JSON-compatible. ``hint`` and
        ``command`` are left out when there is none.

    Raises
    ------
    ValueError
        If ``lang`` is not ``"pl"`` or ``"en"``.

    Examples
    --------
    >>> doc = error_document(NotFoundError("No such command"), "x y", "en")
    >>> doc["schema"], doc["code"], doc["title"], doc["exit_code"]
    ('hydrolog-error/1', 'not_found', 'Not found', 3)
    """
    return _error_document(exc, command, lang, tool="hydrolog")
