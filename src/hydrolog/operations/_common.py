"""Helpers shared by the operations of the groups ``cn`` ... ``hydrograph``.

They raise :class:`~hydrolog.exceptions.InvalidParameterError` with the same
``details`` vocabulary as :func:`hydrolog.validate_command` (``option`` and
``reason``), so an error raised by an operation looks like one raised by the
catalog.
"""

from __future__ import annotations

import math
import numbers
import re
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from typing import Any

from szkarpawa import typical_range_fields

from hydrolog.exceptions import InvalidParameterError

_NAMING_DETAILS = ("option", "options", "given", "groups", "missing")
"""The ``details`` of an error that name options, alone or in lists."""


def _with_names(value: Any, names: Mapping[str, str]) -> Any:
    """Return the names of ``value`` (a name, or lists of them) by ``names``."""
    if isinstance(value, str):
        return names.get(value, value)
    if isinstance(value, list | tuple):
        return [_with_names(item, names) for item in value]
    return value


def _text_with_names(text: str, names: Mapping[str, str]) -> str:
    """Return a message with its names by ``names``.

    A name of one word (``x``) is one only in quotation marks.
    """
    for argument, option in names.items():
        name = re.escape(argument)
        pattern = rf"\b{name}\b" if "_" in argument else rf"(?<='){name}(?=')"
        text = re.sub(pattern, option, text)
    return text


@contextmanager
def option_names(names: Mapping[str, str]) -> Iterator[None]:
    """Name the arguments of the library by the options of the command in the block.

    An :class:`~hydrolog.exceptions.InvalidParameterError` that names a key of
    ``names`` is raised again with the option instead, in its message, its hint and
    its ``details``, and an :class:`~hydrolog._warnings.OutsideApplicability` about
    such a parameter gets the option as its ``field``
    (:func:`~hydrolog._warnings.typical_range_fields`). An error about a file
    (``details.path``) names columns, not options, and stays.

    Parameters
    ----------
    names : Mapping of str to str
        Argument of the library to option of the command (``{"ct": "snyder_ct"}``).
    """
    with typical_range_fields(names):
        try:
            yield
        except InvalidParameterError as exc:
            details = {
                key: _with_names(value, names) if key in _NAMING_DETAILS else value
                for key, value in exc.details.items()
            }
            if details == exc.details or "path" in exc.details:
                raise
            raise InvalidParameterError(
                _text_with_names(str(exc), names),
                details=details,
                hint=None if exc.hint is None else _text_with_names(exc.hint, names),
            ) from exc


def option_error(
    option: str,
    reason: str,
    message: str,
    *,
    hint: str | None = None,
    **details: Any,
) -> InvalidParameterError:
    """Build a validation error about one option.

    Parameters
    ----------
    option : str
        Name of the offending option (``details["option"]``).
    reason : str
        Machine-readable reason (``missing_option``, ``one_of``, ``not_allowed``,
        ``not_applicable``, ``conflict``, ``wrong_type``...).
    message : str
        English message.
    hint : str, optional
        One-line remediation suggestion.
    **details
        Further JSON-compatible ``details`` entries.

    Returns
    -------
    InvalidParameterError
        The exception to ``raise``.
    """
    return InvalidParameterError(
        message,
        details={"option": option, "reason": reason, **details},
        hint=hint,
    )


def check_choice(option: str, value: object, allowed: Sequence[str]) -> str:
    """Return ``value`` when it is one of ``allowed``.

    Parameters
    ----------
    option : str
        Option name for the error.
    value : object
        Value to check.
    allowed : sequence of str
        Allowed values.

    Returns
    -------
    str
        The value.

    Raises
    ------
    InvalidParameterError
        With ``reason = "not_allowed"`` and the allowed values.
    """
    if not isinstance(value, str) or value not in allowed:
        raise option_error(
            option,
            "not_allowed",
            f"Option {option!r}: {value!r} is not one of {', '.join(allowed)}",
            allowed=list(allowed),
            value=value if isinstance(value, str | int | float | bool) else str(value),
        )
    return value


def require_option(option: str, value: Any, *, when: str) -> Any:
    """Return ``value``, or fail when it was not given.

    Parameters
    ----------
    option : str
        Option name for the error.
    value : object
        Value, ``None`` when not given.
    when : str
        Condition that makes the option necessary (``"hyetograph_type is beta"``).

    Returns
    -------
    object
        The value.

    Raises
    ------
    InvalidParameterError
        With ``reason = "missing_option"``.
    """
    if value is None:
        raise option_error(
            option,
            "missing_option",
            f"Option {option!r} is required when {when}",
        )
    return value


def forbid_options(
    given: Mapping[str, object], *, context: str, hint: str | None = None
) -> None:
    """Fail when an option that does not apply to the chosen variant is given.

    Parameters
    ----------
    given : Mapping[str, object]
        Option values that must be absent (``None``) in this variant.
    context : str
        The variant, for the message (``"hyetograph_type is block"``).
    hint : str, optional
        Remediation suggestion.

    Raises
    ------
    InvalidParameterError
        With ``reason = "not_applicable"`` naming the first option that is given.
    """
    for option, value in given.items():
        if value is not None:
            raise option_error(
                option,
                "not_applicable",
                f"Option {option!r} does not apply when {context}",
                hint=hint,
            )


def select_group(
    values: Mapping[str, object],
    groups: Mapping[str, Sequence[str]],
    *,
    extra: Mapping[str, str | Sequence[str]] | None = None,
) -> str:
    """Pick the one complete group of alternative options.

    Mirrors the ``one_of`` rule of the catalog and goes one step further: an option
    that belongs to another alternative than the chosen one is rejected instead of
    being ignored silently.

    Parameters
    ----------
    values : Mapping[str, object]
        Value of every option of every group and of ``extra`` (``None`` = not
        given).
    groups : Mapping[str, Sequence[str]]
        Alternative name -> the options that must all be given for it.
    extra : Mapping[str, str or sequence of str], optional
        Options that refine alternatives without selecting one (option -> the
        alternative name, or the names of all alternatives they may accompany).

    Returns
    -------
    str
        Name of the chosen alternative.

    Raises
    ------
    InvalidParameterError
        With ``reason = "one_of"`` when several groups are complete, ``reason =
        "missing_option"`` (and ``missing`` of the closest group) when none is, and
        ``reason = "not_applicable"`` for an option of another alternative.
    """
    group_options = {name: tuple(options) for name, options in groups.items()}
    owner: dict[str, set[str]] = {}
    for name, options in group_options.items():
        for option in options:
            owner.setdefault(option, set()).add(name)
    for option, names in (extra or {}).items():
        for name in [names] if isinstance(names, str) else names:
            owner.setdefault(option, set()).add(name)
    given = [option for option in owner if values.get(option) is not None]
    complete = [
        name
        for name, options in group_options.items()
        if all(values.get(option) is not None for option in options)
    ]
    if len(complete) != 1:
        pretty = " or ".join("+".join(options) for options in group_options.values())
        closest = max(
            group_options.values(),
            key=lambda options: sum(option in given for option in options),
        )
        facts: dict[str, Any] = (
            {}
            if complete
            else {"missing": [option for option in closest if option not in given]}
        )
        raise option_error(
            given[0] if given else next(iter(owner)),
            "one_of" if complete else "missing_option",
            f"Give exactly one complete group of options: {pretty}",
            groups=[list(options) for options in group_options.values()],
            given=given,
            **facts,
        )
    chosen = complete[0]
    chosen_options = "+".join(group_options[chosen])
    for option in given:
        if chosen not in owner[option]:
            raise option_error(
                option,
                "not_applicable",
                f"Option {option!r} does not apply with {chosen_options}",
                hint=f"{option!r} belongs to: {', '.join(sorted(owner[option]))}.",
            )
    return chosen


def real_number(option: str, value: object, *, index: int | None = None) -> float:
    """Return a finite real number, or fail with a ``wrong_type`` error.

    Parameters
    ----------
    option : str
        Option name for the error.
    value : object
        Value to convert (``bool`` and non-finite numbers are rejected).
    index : int, optional
        Position inside a list option, reported in the error.

    Returns
    -------
    float
        The value as ``float``.

    Raises
    ------
    InvalidParameterError
        With ``reason = "wrong_type"`` (``index`` for list items).
    """
    if (
        isinstance(value, bool)
        or not isinstance(value, numbers.Real)
        or not math.isfinite(value)
    ):
        label = option if index is None else f"{option}[{index}]"
        extra: dict[str, Any] = {} if index is None else {"index": index}
        raise option_error(
            option,
            "wrong_type",
            f"Option {label!r} must be a finite number, got {value!r}",
            **extra,
        )
    return float(value)
