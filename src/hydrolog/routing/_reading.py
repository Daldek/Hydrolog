"""Reading and writing the objects of a network document (ADR-0012).

A rainfall, a runoff model, a watershed and every node are JSON objects that a class
reads and writes itself. The helpers here are what those classes share: the errors of
an object that is not what the class takes, and the arguments of a constructor, which
name the fields of the object and give the defaults that a document leaves out.

A field that the class does not know is passed over (Nogat DAT-6.1): a document of a
later version still opens. The names are said once for the document, in the notice
``unknown_field`` (:func:`unknown_noted`), so that a misspelt one is seen.

An error of a nested object names the object in its message and in ``details.field``
(``rainfall.total_mm``), so that the document can be corrected without a search.
"""

from __future__ import annotations

import inspect
from collections.abc import Collection, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, NoReturn

from szkarpawa import UnknownField, notify

from hydrolog.exceptions import InvalidParameterError
from hydrolog.routing._checks import shown

__all__ = [
    "as_object",
    "at",
    "constructor_arguments",
    "constructor_defaults",
    "fail",
    "note_unknown",
    "required",
    "unknown_noted",
    "within",
    "without_defaults",
]


def fail(
    message: str, *, reason: str, hint: str | None = None, **details: object
) -> NoReturn:
    """Raise the error of an object that is not valid."""
    raise InvalidParameterError(
        message, details={"reason": reason, **details}, hint=hint
    )


def as_object(value: object, subject: str) -> Mapping[str, Any]:
    """Return ``value`` when it is a JSON object, else refuse it (``wrong_type``)."""
    if not isinstance(value, Mapping):
        fail(
            f"{subject} must be an object, not {type(value).__name__}",
            reason="wrong_type",
            hint="Write it as a JSON object: {...}.",
        )
    return value


_PATH: ContextVar[tuple[str, ...]] = ContextVar("hydrolog_reading_path", default=())
_UNKNOWN: ContextVar[list[str] | None] = ContextVar("hydrolog_unknown", default=None)


@contextmanager
def at(name: str) -> Iterator[None]:
    """Name the object that is read inside the block in the notice of its fields."""
    token = _PATH.set((*_PATH.get(), name))
    try:
        yield
    finally:
        _PATH.reset(token)


@contextmanager
def unknown_noted() -> Iterator[None]:
    """Say once, after the block, which fields of a document were passed over.

    A reader inside the reader of the whole document leaves it to that one.
    """
    if _UNKNOWN.get() is not None:
        yield
        return
    found: list[str] = []
    token = _UNKNOWN.set(found)
    try:
        yield
    finally:
        _UNKNOWN.reset(token)
    if found:
        notify(UnknownField(fields=found))


def note_unknown(fields: Mapping[str, Any], known: Collection[str]) -> None:
    """Note the fields of an object that its reader does not know."""
    path = _PATH.get()
    names = [".".join((*path, shown(name))) for name in fields if name not in known]
    if not names:
        return
    with unknown_noted():
        found = _UNKNOWN.get()
        assert found is not None  # unknown_noted has opened the list
        found.extend(names)


def required(
    subject: str, fields: Mapping[str, Any], name: str, *, hint: str | None = None
) -> Any:
    """Return the field ``name``, or refuse the object for lacking it.

    A field whose value is ``None`` is not given. The error has ``reason``
    ``missing_field`` and ``details.field``.
    """
    value = fields.get(name)
    if value is None:
        fail(
            f"{subject} needs {name!r}",
            reason="missing_field",
            hint=hint,
            field=name,
        )
    return value


@contextmanager
def within(path: str) -> Iterator[None]:
    """Name ``path`` in the error of whatever is read inside the block.

    The message gets the path in front (``rainfall: Option 'total_mm'...``) and
    ``details.option`` and ``details.field``, when the error has them, become
    ``rainfall.total_mm``; an error that names no field gets ``details.field`` the
    path itself.

    Parameters
    ----------
    path : str
        Where the object is in its node or document (``"rainfall"``, ``"runoff"``).
    """
    try:
        with at(path):
            yield
    except InvalidParameterError as exc:
        details = dict(exc.details)
        named = False
        for key in ("option", "field"):
            if isinstance(details.get(key), str):
                details[key] = f"{path}.{details[key]}"
                named = True
        if not named:
            details["field"] = path
        raise InvalidParameterError(
            f"{path}: {exc}", details=details, hint=exc.hint
        ) from exc


def constructor_arguments(cls: type) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return the names of the arguments of a constructor and those it requires.

    The names are those of the fields of the object in a document: a class is read by
    handing it the fields that are in its signature.
    """
    arguments = [
        item
        for item in inspect.signature(cls).parameters.values()
        if item.kind
        in (inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY)
    ]
    return (
        tuple(item.name for item in arguments),
        tuple(
            item.name for item in arguments if item.default is inspect.Parameter.empty
        ),
    )


def constructor_defaults(cls: type) -> dict[str, object]:
    """Return the defaults of the arguments of a constructor; ``None`` is none."""
    return {
        name: item.default
        for name, item in inspect.signature(cls).parameters.items()
        if item.default is not inspect.Parameter.empty and item.default is not None
    }


def without_defaults(cls: type, values: Mapping[str, Any]) -> dict[str, Any]:
    """Return the ``values`` that are not the default of the constructor of ``cls``.

    A document leaves a default out, so that an object and its document are the same
    whether the default was written or not.
    """
    defaults = constructor_defaults(cls)
    return {
        name: value
        for name, value in values.items()
        if name not in defaults or value != defaults[name]
    }
