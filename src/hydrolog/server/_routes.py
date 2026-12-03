"""The routes of ``hydrolog server``, read from the command catalog (AGI-6.1, ADR-0075).

Every command whose catalog entry has a ``rest`` is served at its path,
``/api/v1/<group>/<verb>``, with its method: a ``GET`` takes its options from the query
(each a scalar: a number, a whole number, ``true`` or ``false``, a text), a ``POST``
from a JSON object. An option with a ``path_role`` names a file on the computer that
runs the command: the server refuses it (``forbidden``, reason ``local_option``) and
takes the option's inline form, which the error names. A command whose ``rest`` is
``null`` (``gui serve``, and ``soil hsg`` and ``soil hsg-stats``, whose rasters have no
inline form) is not served: its path answers ``forbidden``, reason ``not_served``.
Nothing here imports Starlette.
"""

from __future__ import annotations

import functools
import math
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Final

from hydrolog.catalog import data_commands
from hydrolog.catalog.spec import API_BASE, Command, RestRoute
from hydrolog.exceptions import ForbiddenPathError, HydrologError, InvalidParameterError

__all__ = [
    "API_BASE",
    "Served",
    "not_served",
    "not_served_error",
    "query_options",
    "refuse_paths",
    "served_commands",
]

_INTEGER: Final = re.compile(r"[+-]?[0-9]+")
_TRUE: Final = frozenset({"true", "1"})
_FALSE: Final = frozenset({"false", "0"})


@dataclass(frozen=True)
class Served:
    """A command the server serves, with what its route needs of the declaration.

    Attributes
    ----------
    command : Command
        The declaration.
    rest : RestRoute
        Its route: ``method``, ``path`` and ``key``.
    types : Mapping
        The type of each option, also under each of its former names.
    paths : frozenset of str
        The options with a ``path_role`` (refused).
    """

    command: Command
    rest: RestRoute
    types: Mapping[str, str]
    paths: frozenset[str]


@functools.cache
def served_commands() -> tuple[Served, ...]:
    """Return the commands the server serves, in the order of the catalog."""
    served = []
    for command in data_commands():
        rest = command.rest
        if rest is None:
            continue
        served.append(
            Served(
                command=command,
                rest=rest,
                types={
                    name: option.type
                    for option in command.options
                    for name in (option.name, *option.deprecated_names)
                },
                paths=frozenset(
                    option.name
                    for option in command.options
                    if option.path_role is not None
                ),
            )
        )
    return tuple(served)


@functools.cache
def not_served() -> tuple[Command, ...]:
    """Return the commands of the catalog the server does not serve."""
    return tuple(command for command in data_commands() if command.rest is None)


def not_served_error(command: Command) -> HydrologError:
    """Return the ``forbidden`` error of a command the server does not serve."""
    if command.name == "gui serve":
        why = "it starts a server itself"
        hint = "Run 'hydrolog gui serve' on your computer."
    else:
        why = "its inputs are raster files, which have no inline form"
        hint = f"Run 'hydrolog {command.name}' or the Python API on your computer."
    return HydrologError(
        f"The server does not serve {command.name!r}: {why}",
        code="forbidden",
        details={"reason": "not_served", "command": command.name},
        hint=hint,
    )


def _inline_groups(command: Command, option: str) -> list[list[str]]:
    """Return the alternatives of ``option`` in ``one_of`` without a path option."""
    paths = {item.name for item in command.options if item.path_role is not None}
    if not any(option in group for group in command.one_of):
        return []
    return [
        list(group)
        for group in command.one_of
        if option not in group and not paths.intersection(group)
    ]


def refuse_paths(served: Served, options: Mapping[str, object]) -> None:
    """Refuse every option with a ``path_role`` among ``options`` (AGI-6.1).

    Raises
    ------
    ForbiddenPathError
        ``forbidden``, reason ``local_option``, with ``inline``: the alternatives
        that give the same data inline (input files), or the hint that the server
        answers inline (output files).
    """
    for name in served.command.options:
        if name.path_role is None or name.name not in options:
            continue
        if options[name.name] is None:
            continue
        details: dict[str, object] = {
            "reason": "local_option",
            "option": name.name,
            "path_role": name.path_role,
        }
        if name.path_role == "output":
            hint = (
                "Leave the option out: the server writes no file and answers the "
                "result inline."
            )
        else:
            groups = _inline_groups(served.command, name.name)
            details["inline"] = groups
            hint = (
                "Give the data inline instead: "
                + " or ".join(" + ".join(group) for group in groups)
                + "."
                if groups
                else "Give the data inline instead (see the options of "
                f"'{served.command.name}')."
            )
        raise ForbiddenPathError(
            f"The option {name.name!r} names a file on the computer that runs the "
            "command; the server takes no path",
            details=details,
            hint=hint,
        )


def query_options(
    served: Served, items: Sequence[tuple[str, str]]
) -> dict[str, object]:
    """Return the options of a ``GET`` from its query, in their JSON form.

    A number of a ``number`` option, a whole number of an ``integer`` one, ``true``
    or ``false`` (also ``1`` and ``0``) of a ``boolean`` one, the text of the others.
    A text that is not of its type stays a text, and a name that is no option stays
    too: the check of the call refuses both with the catalog's messages.

    Raises
    ------
    InvalidParameterError
        A name given more than once (reason ``repeated``).
    """
    counts = Counter(name for name, _ in items)
    options: dict[str, object] = {}
    for name, text in items:
        if counts[name] > 1:
            raise InvalidParameterError(
                f"The query gives {name!r} {counts[name]} times; give it once",
                details={"option": name, "reason": "repeated", "count": counts[name]},
            )
        options[name] = _query_value(served.types.get(name), text)
    return options


def _query_value(kind: str | None, text: str) -> object:
    """Return a value of the query in the JSON form of its type (see above)."""
    match kind:
        case "integer":
            return int(text) if _INTEGER.fullmatch(text.strip()) else text
        case "number":
            try:
                number = float(text.strip().replace(",", "."))
            except ValueError:
                return text
            if not math.isfinite(number):
                return text
            return int(number) if _INTEGER.fullmatch(text.strip()) else number
        case "boolean":
            word = text.strip().lower()
            return True if word in _TRUE else False if word in _FALSE else text
        case _:
            return text
