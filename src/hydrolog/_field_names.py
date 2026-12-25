"""The fields of Hydrolog that change their unit suffix (Nogat DAT-4.1, DAT-10.2).

A document or a table may name such a field by its present name (``discharge_m3_per_s``)
or by the old one (``discharge_m3s``); two different values are an error. Hydrolog
still writes the old ones and names its fields and arguments by them, so a reader
rewrites the present names once (:func:`by_written_names`), and an error names a field
as the document does (:func:`as_given`). The pairs are Nogat's
(:func:`szkarpawa.schemas.vocabulary`).

An object with such an attribute has it under both names (:class:`PresentName`).
"""

from __future__ import annotations

import functools
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from typing import Any

import numpy as np
from szkarpawa import InvalidParameterError, SzkarpawaError
from szkarpawa.schemas import vocabulary

__all__ = ["PresentName", "as_given", "by_written_names", "present_names"]


@functools.cache
def present_names() -> Mapping[str, str]:
    """Return the present name of each field Hydrolog writes by its old one."""
    return {
        old: new
        for entry in vocabulary()["renamed_fields"]
        if entry["project"] == "Hydrolog"
        for old, new in entry["fields"].items()
    }


def _one_value(fields: Mapping[str, Any], present: str, old: str) -> Any:
    """Return the value of a renamed field that has either name, or both.

    ``None`` hides nothing: the other name counts.

    Raises
    ------
    InvalidParameterError
        If the names hold different values (``details.reason`` ``names_disagree``).
    """
    value, former = fields.get(present), fields.get(old)
    if value is None:
        return former
    if former is not None and not np.array_equal(value, former):
        raise InvalidParameterError(
            f"The fields {present!r} and {old!r} are one field and hold different "
            "values",
            details={"reason": "names_disagree", "field": present, "former": old},
            hint=f"Keep {present!r} alone.",
        )
    return value


def by_written_names(fields: Mapping[str, Any]) -> Mapping[str, Any]:
    """Return an object of a document with its fields under the names Hydrolog writes.

    Either name counts, and both where they hold the same (DAT-1.1). Objects inside it
    are left as they are, and an object without a present name is returned itself.
    """
    given = {old: new for old, new in present_names().items() if new in fields}
    if not given:
        return fields
    old_of = {new: old for old, new in given.items()}
    names = {name: old_of.get(name, name) for name in fields}
    return {
        written: _one_value(fields, given[written], written)
        if written in given
        else fields[name]
        for name, written in names.items()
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
            old: new
            for old, new in present_names().items()
            if new in fields and old not in fields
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


_NAMING = frozenset({"option", "field", "given", "missing", "groups"})
"""The details of an error that name fields."""


class PresentName:
    """The present name of an attribute that is stored, and written, by its old one.

    >>> class Peak:
    ...     peak_m3s = 12.0
    ...     peak_m3_per_s = PresentName("peak_m3s")
    >>> Peak().peak_m3_per_s
    12.0
    """

    def __init__(self, old: str) -> None:
        self.old = old

    def __get__(self, instance: object, owner: type | None = None) -> Any:
        """Return the value of the attribute; the descriptor itself on the class."""
        return self if instance is None else getattr(instance, self.old)
