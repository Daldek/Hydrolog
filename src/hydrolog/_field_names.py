"""The fields of Hydrolog that changed their unit suffix (Nogat DAT-4.1, DAT-10.2).

Hydrolog writes such a field by its present name (``discharge_m3_per_s``) and reads the
old one (``discharge_m3s``) of a stored document or table for good (DAT-1.2); the
present one counts where both stand. A reader rewrites the old names once
(:func:`by_present_names`), and an error names a field as the document does
(:func:`as_given`). The pairs are Nogat's (:func:`szkarpawa.schemas.vocabulary`).

An object of the library has the old attribute too, until :data:`REMOVED_IN`
(:class:`FormerName`), and its constructor the old argument
(:func:`takes_former_fields`).
"""

from __future__ import annotations

import functools
import inspect
import re
import warnings
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from typing import Any, Final, cast

from szkarpawa import Deprecated, SzkarpawaError
from szkarpawa.schemas import vocabulary

__all__ = [
    "REMOVED_IN",
    "FormerName",
    "as_given",
    "by_present_names",
    "present_names",
    "takes_former_fields",
    "with_former_arguments",
]

REMOVED_IN: Final = "0.23.0"
"""The version that removes the old names of attributes and arguments."""

_NAMING: Final = frozenset({"option", "field", "given", "missing", "groups"})
"""The details of an error that name fields."""


@functools.cache
def present_names() -> Mapping[str, str]:
    """Return the present name of each field Hydrolog wrote by an old one."""
    return {
        old: new
        for entry in vocabulary()["renamed_fields"]
        if entry["project"] == "Hydrolog"
        for old, new in entry["fields"].items()
    }


def by_present_names(fields: Mapping[str, Any]) -> Mapping[str, Any]:
    """Return an object of a document with its fields under their present names.

    The present name counts where both stand (DAT-1.1). Objects inside it are left as
    they are, and an object without an old name is returned itself.
    """
    names = present_names()
    if names.keys().isdisjoint(fields):
        return fields
    return {
        names.get(name, name): value
        for name, value in fields.items()
        if names.get(name) not in fields
    }


def _renamed(value: Any, names: Mapping[str, str]) -> Any:
    if isinstance(value, str):
        return re.sub(r"\w+", lambda word: names.get(word[0], word[0]), value)
    if isinstance(value, list):
        return [_renamed(item, names) for item in value]
    return value


@contextmanager
def as_given(fields: Mapping[str, Any]) -> Iterator[None]:
    """Name the fields of ``fields`` in an error raised inside as the document does."""
    try:
        yield
    except SzkarpawaError as exc:
        names = {
            new: old
            for old, new in present_names().items()
            if old in fields and new not in fields
        }
        if not names:
            raise
        details = {
            key: _renamed(value, names) if key in _NAMING else value
            for key, value in exc.details.items()
        }
        raise type(exc)(
            _renamed(str(exc), names), details=details, hint=_renamed(exc.hint, names)
        ) from exc


def _warn(old: str, new: str, *, stacklevel: int) -> None:
    warnings.warn(
        Deprecated(name=old, replacement=new, removed_in=REMOVED_IN),
        stacklevel=stacklevel + 1,
    )


class FormerName:
    """The old name of an attribute: it gives the value of the present one and warns.

    >>> class Peak:
    ...     peak_m3_per_s = 12.0
    ...     peak_m3s = FormerName("peak_m3_per_s")
    >>> with warnings.catch_warnings(record=True) as caught:
    ...     warnings.simplefilter("always")
    ...     Peak().peak_m3s, str(caught[0].message).split(";")[0]
    (12.0, "'peak_m3s' is deprecated: use 'peak_m3_per_s'")
    """

    def __init__(self, present: str) -> None:
        self.present = present
        self.old = present

    def __set_name__(self, owner: type, name: str) -> None:
        """Learn the old name."""
        self.old = name

    def __get__(self, instance: object, owner: type | None = None) -> Any:
        """Return the value of the attribute; the descriptor itself on the class."""
        if instance is None:
            return self
        _warn(self.old, self.present, stacklevel=2)
        return getattr(instance, self.present)


def takes_former_fields[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    """Let a function take its renamed arguments by their old names, with a warning.

    The signature stays that of the present names.
    """
    arguments = inspect.signature(function).parameters
    former = {old: new for old, new in present_names().items() if new in arguments}

    @functools.wraps(function)
    def call(*args: P.args, **kwargs: P.kwargs) -> R:
        if former.keys().isdisjoint(kwargs):
            return function(*args, **kwargs)
        for name in former.keys() & kwargs.keys():
            _warn(name, former[name], stacklevel=2)
        renamed = {former.get(name, name): value for name, value in kwargs.items()}
        return cast(Callable[..., R], function)(*args, **renamed)

    return call


def with_former_arguments[T](cls: type[T]) -> type[T]:
    """Let the constructor of a dataclass take its renamed fields by the old names."""
    cls.__init__ = takes_former_fields(cls.__init__)  # type: ignore[method-assign]
    return cls
