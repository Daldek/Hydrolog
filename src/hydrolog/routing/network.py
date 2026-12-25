"""Routing over a river network: a directed acyclic graph of routing elements.

A :class:`RoutingNetwork` composes the elements of this package along a stream. The
nodes are objects that **link by reference**: a node holds the nodes that flow into it
(``inflows``, the convention of ``StreamSegment.upstream_ids``), so a network is built
by handing the upstream objects to the node below them, and it is the outlet that
holds the whole of it. Water flows from node to node:

==============  ===========  ==========================================================
class           inflows      what the node does
==============  ===========  ==========================================================
Subcatchment    none         brings a source hydrograph into the network
Channel         one          routes its inflow through any :class:`Reach`
Reservoir       one          the same, with a :class:`LevelPoolReach`
Junction        one or more  adds the hydrographs that flow into it
Outlet          one          the end of the network; its hydrograph is the result
==============  ===========  ==========================================================

An id still names every node (it names the results and the files): the document
``hydrolog-network/1`` writes the same graph with ids, ``from`` listing the ids of the
inflows (``"type"`` of a ``Channel`` is ``"reach"``).
:meth:`RoutingNetwork.from_document` reads it and :meth:`RoutingNetwork.to_document`
writes it, so a network can be saved, sent and read again. Nodes are immutable: a node
that is not connected yet is fed by :meth:`Node.with_inflows`, which returns a copy.

A node can also carry a ``description``, plain text for people, and a ``position``, its
cell in the grid of the schematic (:class:`Position`), and the network a
``description`` of its own (ADR-0023). Both are copies of the node again
(:meth:`Node.with_description`, :meth:`Node.with_position`), the document keeps them,
and neither changes a calculation: the schematic draws the positions
(:meth:`RoutingNetwork.schematic`).

A network is checked when it is made, with the vocabulary of
:class:`~hydrolog.network.StreamNetwork`: the shapes that a lumped model cannot route
are errors: a node that flows into two nodes (``several_downstream``: a bifurcation
would count its water twice), no outlet or two (``no_outlet``, ``several_outlets``),
an outlet that something flows out of (``outlet_has_downstream``) and a node that does
not reach the outlet (``disconnected_node``). A document can also hold an id that is
listed but not in the network (``unknown_upstream``) or a cycle (``cycle``, the nodes
in flow order); objects cannot. The nodes are evaluated headwaters first, and among the
nodes that are ready the smallest id first, so neither the order of the nodes in a
list nor in a file changes anything. The checks of the graph are two functions,
:func:`check_links` (one node of a document) and :func:`check_graph` (the whole graph),
which the reader of a document's structure alone shares (ADR-0025): a draft whose
structure is wrong is refused there for the reason the network would give.

**Time axes.** One time step for the whole network: the source hydrographs must have the
same step and the same first time (``timestep_mismatch``, ``start_mismatch``); nothing
is resampled (ADR-0008). Their lengths may differ, and so do the lengths of the
hydrographs that come out of the reaches, which are extended until the outflow has
settled: where hydrographs of different lengths meet in a junction, the shorter ones are
held at their last value, as the inflow of a reach is held over its extension.

**Extending the network.** A node is a class with a ``kind`` that implements the
protocol of :class:`Node` (``evaluate``, ``describe``, ``read_document``...) and is
registered in :data:`NODE_TYPES`; the network and the document code have no list of the
kinds (ADR-0012).

Examples
--------
Two tributaries joining above a reach:

>>> from hydrolog.routing import (
...     Channel, Hydrograph, Junction, LagReach, Outlet, RoutingNetwork, Subcatchment
... )
>>> small = Hydrograph.from_step([1.0, 4.0, 1.0], timestep_min=10.0)
>>> large = Hydrograph.from_step([2.0, 8.0, 2.0], timestep_min=10.0)
>>> sources = [Subcatchment("A", small), Subcatchment("B", large)]
>>> junction = Junction("J", inflows=sources)
>>> reach = Channel("R", LagReach(lag_min=10.0), inflow=junction)
>>> network = RoutingNetwork(Outlet("OUT", inflow=reach))
>>> network.order
('A', 'B', 'J', 'R', 'OUT')
>>> network.route().hydrographs["OUT"].peak_discharge_m3s
12.0
"""

from __future__ import annotations

import copy
import numbers
import re
import unicodedata
import warnings
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Final, NamedTuple, NoReturn, Self

import numpy as np
from szkarpawa import JsonResultMixin, SzkarpawaWarning
from szkarpawa.nogat_formulas import FormulaSpec, Source, TierBSpec

from hydrolog._warnings import JunctionTailHeld
from hydrolog.exceptions import CalculationError, InvalidParameterError
from hydrolog.morphometry.watershed_params import WatershedParameters
from hydrolog.precipitation.hyetograph import HyetographResult
from hydrolog.routing._checks import in_range, positive, shown
from hydrolog.routing._order import ordered
from hydrolog.routing._reading import constructor_arguments, within, without_defaults
from hydrolog.routing._registry import Registry
from hydrolog.routing.hydrograph import STEP_TOLERANCE, Hydrograph
from hydrolog.routing.level_pool import LevelPoolReach
from hydrolog.routing.parameters import Parameter, parameter
from hydrolog.routing.rainfall import (
    RainfallSource,
    rainfall_from_document,
    rainfall_to_document,
)
from hydrolog.routing.reach import (
    REACH_METHODS,
    TAIL_TOLERANCE,
    Reach,
    RoutingNotice,
    RoutingResult,
)
from hydrolog.routing.runoff import (
    RunoffModel,
    runoff_from_document,
    runoff_to_document,
    watershed_from_document,
)

if TYPE_CHECKING:
    from hydrolog.routing.document import Prepare

__all__ = [
    "DEFAULT_TIMESTEP_MIN",
    "SPECS",
    "TIER_B",
    "MAX_DESCRIPTION_CHARS",
    "MAX_ID_CHARS",
    "MAX_POSITION",
    "NODE_TYPES",
    "Axis",
    "Channel",
    "Context",
    "Junction",
    "NetworkResult",
    "Node",
    "NodeEntry",
    "NodeOutput",
    "NodeSummary",
    "Outlet",
    "Position",
    "Reservoir",
    "RoutingNetwork",
    "Subcatchment",
    "node_table_name",
]

DEFAULT_TIMESTEP_MIN: Final = 5.0
"""The time step of a network whose sources have none and none was given [min]: that
of the command ``hydrograph generate``."""

MAX_ID_CHARS: Final = 64
"""Longest node id; an id names the file of its node (:func:`node_table_name`)."""


def node_table_name(node_id: str) -> str:
    """Return the name of the file of the hydrograph of a node.

    ``route network --output-dir`` writes the hydrograph that leaves each node in the
    table ``hydrolog_node-hydrograph_<id>.csv``, the id exactly as it is: a file a tool
    names is ``<tool>_<content>_<qualifiers>.<extension>`` (Nogat DEV-19.21).

    Parameters
    ----------
    node_id : str
        Id of the node.

    Returns
    -------
    str
        The file name, e.g. ``hydrolog_node-hydrograph_W3.csv`` for the node ``W3``.

    Examples
    --------
    >>> node_table_name("W3")
    'hydrolog_node-hydrograph_W3.csv'
    """
    return f"hydrolog_node-hydrograph_{node_id}.csv"


MAX_DESCRIPTION_CHARS: Final = 500
"""Longest description of a node or of a network [characters] (ADR-0023)."""

MAX_POSITION: Final = 1000
"""Largest ``|x|`` and ``|y|`` of the position of a node [grid cells] (ADR-0023)."""

_ID = re.compile(r"\w[\w.-]*")
_COMMON: Final = ("id", "type", "from", "description", "position")
"""The fields of every node, read and written by :class:`Node` whatever its kind."""
_RUN_FIELDS: Final = ("initial_outflow_m3s", "extend_min")
_RESERVED = re.compile(
    r"(?:con|prn|aux|nul|(?:com|lpt)[1-9\u00b9\u00b2\u00b3])(?:\..*)?",
    re.IGNORECASE | re.DOTALL,
)
"""Device names of Windows: a file so named, with any extension, is the device."""
_POSITION_HINT: Final = (
    "A position is the cell of the node in the grid of the schematic: "
    '{"x": ..., "y": ...}, whole numbers from '
    f"{-MAX_POSITION} to {MAX_POSITION}, x downstream and y sideways."
)


class Position(NamedTuple):
    """The cell of a node in the grid of the schematic (ADR-0013, ADR-0023).

    The grid is that of the computed picture: ``x`` grows downstream and ``y``
    sideways (downwards on a screen), in whole cells from ``-MAX_POSITION`` to
    :data:`MAX_POSITION`. A network whose every node has a cell of its own is drawn
    where its nodes are (:meth:`RoutingNetwork.schematic`).

    Attributes
    ----------
    x : int
        The column; it grows downstream.
    y : int
        The row; it grows sideways.
    """

    x: int
    y: int


def check_description(value: object, node_id: str | None = None) -> str:
    """Return ``value`` when it can be a description: plain text for people.

    A description is a string of 1 to :data:`MAX_DESCRIPTION_CHARS` characters (code
    points) that is not blank and holds no control character but the line feed. It is
    shown as text, never read as HTML or Markdown, and changes no calculation
    (ADR-0023).

    Parameters
    ----------
    value : object
        The description.
    node_id : str, optional
        The id of the node it describes; ``None`` for the description of the network.

    Returns
    -------
    str
        The description, unchanged.

    Raises
    ------
    InvalidParameterError
        With ``details.field`` ``description``, the ``node_id`` of a node and
        ``details.reason`` ``wrong_type`` (not a string), ``empty`` (blank),
        ``too_long`` (``details.max_length``, ``details.length``) or
        ``control_character`` (``details.character``, e.g. ``U+0009`` for a tab).
    """
    subject = (
        "The description of the network"
        if node_id is None
        else f"Node {node_id!r}: the description"
    )

    def refuse(message: str, reason: str, hint: str, **facts: object) -> NoReturn:
        details: dict[str, object] = {"reason": reason, "field": "description"}
        if node_id is not None:
            details["node_id"] = node_id
        raise InvalidParameterError(
            f"{subject} {message}", details={**details, **facts}, hint=hint
        )

    if not isinstance(value, str):
        refuse(
            f"must be text, not {type(value).__name__}",
            "wrong_type",
            "A description is plain text: a string.",
        )
    if not value.strip():
        refuse(
            "is blank",
            "empty",
            "Leave the description out rather than give a blank one.",
        )
    if len(value) > MAX_DESCRIPTION_CHARS:
        refuse(
            f"has {len(value)} characters, more than {MAX_DESCRIPTION_CHARS}",
            "too_long",
            f"A description has at most {MAX_DESCRIPTION_CHARS} characters.",
            max_length=MAX_DESCRIPTION_CHARS,
            length=len(value),
        )
    for char in value:
        if char != "\n" and unicodedata.category(char) == "Cc":
            code = f"U+{ord(char):04X}"
            refuse(
                f"holds the control character {code}",
                "control_character",
                "A description breaks its lines with a line feed and holds no other "
                "control character (a tab, a carriage return...).",
                character=code,
            )
    return value


def _coordinate(value: object, axis: str, node_id: str) -> int:
    """Return a coordinate of a position: a whole number of cells within the grid."""
    field = f"position.{axis}"
    number: int | None = None
    if not isinstance(value, bool):
        if isinstance(value, numbers.Integral):
            number = int(value)
        elif isinstance(value, numbers.Real) and float(value).is_integer():
            number = int(float(value))
    if number is None:
        raise InvalidParameterError(
            f"Node {node_id!r}: {field} must be a whole number of cells, got "
            f"{shown(value)}",
            details={
                "reason": "wrong_type",
                "node_id": node_id,
                "field": field,
                "value": shown(value),
            },
            hint=_POSITION_HINT,
        )
    for key, bound, beyond in (
        ("minimum", -MAX_POSITION, number < -MAX_POSITION),
        ("maximum", MAX_POSITION, number > MAX_POSITION),
    ):
        if beyond:
            raise InvalidParameterError(
                f"Node {node_id!r}: {field} is {number}, beyond the {key} {bound}",
                details={
                    "reason": "out_of_range",
                    "node_id": node_id,
                    "field": field,
                    key: bound,
                    "value": number,
                },
                hint=_POSITION_HINT,
            )
    return number


def _position_type(node_id: str, what: str) -> InvalidParameterError:
    """Return the error of a position that is not a pair of coordinates."""
    return InvalidParameterError(
        f"Node {node_id!r}: the position must be {what}",
        details={"reason": "wrong_type", "node_id": node_id, "field": "position"},
        hint=_POSITION_HINT,
    )


def check_position(value: object, node_id: str) -> Position:
    """Return ``value`` as a :class:`Position` when it is a cell of the grid.

    Parameters
    ----------
    value : object
        ``(x, y)``: a :class:`Position`, a tuple or a list of two whole numbers from
        ``-MAX_POSITION`` to :data:`MAX_POSITION`.
    node_id : str
        The id of the node, for the error.

    Returns
    -------
    Position
        The cell.

    Raises
    ------
    InvalidParameterError
        With ``details.node_id``, ``details.field`` (``position`` or ``position.x``...)
        and ``details.reason`` ``wrong_type`` (not a pair of whole numbers)
        or ``out_of_range``.
    """
    if not isinstance(value, tuple | list) or len(value) != 2:
        raise _position_type(node_id, "a pair (x, y)")
    return Position(
        _coordinate(value[0], "x", node_id), _coordinate(value[1], "y", node_id)
    )


def position_from_document(value: object, node_id: str) -> Position:
    """Read the ``position`` of a node of a document: ``{"x": ..., "y": ...}``.

    Parameters
    ----------
    value : object
        The field as the document has it.
    node_id : str
        The id of the node.

    Returns
    -------
    Position
        The cell.

    Raises
    ------
    InvalidParameterError
        With ``details.node_id``, ``details.field`` (``position`` or
        ``position.x``...) and ``details.reason`` ``wrong_type`` (not an object, or a
        coordinate that is not a whole number), ``unknown_field`` (a key but ``x`` and
        ``y``), ``missing_field`` or ``out_of_range`` (beyond
        :data:`MAX_POSITION`).
    """
    if not isinstance(value, Mapping):
        raise _position_type(node_id, f"an object, not {type(value).__name__}")
    for key in value:
        if key not in ("x", "y"):
            raise InvalidParameterError(
                f"Node {node_id!r}: a position takes no {shown(key)}",
                details={
                    "reason": "unknown_field",
                    "node_id": node_id,
                    "field": f"position.{shown(key)}",
                    "allowed": ["x", "y"],
                },
                hint=_POSITION_HINT,
            )
    for axis in ("x", "y"):
        if value.get(axis) is None:
            raise InvalidParameterError(
                f"Node {node_id!r}: the position has no {axis!r}",
                details={
                    "reason": "missing_field",
                    "node_id": node_id,
                    "field": f"position.{axis}",
                },
                hint=_POSITION_HINT,
            )
    return Position(
        _coordinate(value["x"], "x", node_id), _coordinate(value["y"], "y", node_id)
    )


def position_to_document(position: Position) -> dict[str, int]:
    """Return a position as the document writes it: ``{"x": ..., "y": ...}``."""
    return {"x": position.x, "y": position.y}


class NodeEntry(NamedTuple):
    """A node of a document as :meth:`Node.read_entry` reads it, for :meth:`Node.build`.

    Attributes
    ----------
    upstream : tuple of str
        The ids in ``from``.
    arguments : dict
        The keyword arguments of the constructor (:meth:`Node.read_document`).
    description : str or None
        The ``description`` of the node.
    position : Position or None
        The ``position`` of the node.
    """

    upstream: tuple[str, ...]
    arguments: dict[str, Any]
    description: str | None = None
    position: Position | None = None


def _check_id(value: object, *, role: str = "id") -> str:
    """Return ``value`` when it can be a node id: it names a file, so it is plain."""
    if (
        not isinstance(value, str)
        or len(value) > MAX_ID_CHARS
        or _ID.fullmatch(value) is None
        or value.endswith(".")
    ):
        text = shown(value)
        raise InvalidParameterError(
            f"Node {role} {text[:MAX_ID_CHARS]!r} is not valid",
            details={"reason": "invalid_id", "node_id": text[:MAX_ID_CHARS]},
            hint=(
                "An id starts with a letter, a digit or an underscore, goes on with "
                "letters, digits, underscores, dots and hyphens, does not end with a "
                f"dot and has at most {MAX_ID_CHARS} characters: the file of the node "
                "is named after it."
            ),
        )
    if _RESERVED.fullmatch(value):
        raise InvalidParameterError(
            f"Node {role} {value!r} is a reserved name",
            details={"reason": "reserved_name", "node_id": value},
            hint=(
                "The file of the node is named after its id, and Windows reserves "
                "the names con, prn, aux, nul, com1 to com9 and lpt1 to lpt9, with "
                "any extension, whatever the case. Choose another id."
            ),
        )
    return value


def _of_node(exc: InvalidParameterError, node_id: str) -> InvalidParameterError:
    """Return ``exc`` as the error of a node: named in its message and ``details``."""
    return InvalidParameterError(
        f"Node {node_id!r}: {exc}",
        details={**exc.details, "node_id": node_id},
        hint=exc.hint,
    )


def _rule(fewest: int, most: int | None) -> str:
    """Return the number of inflows a node takes, in words."""
    if most == 0:
        return "no upstream node"
    if most is None:
        return "at least one upstream node" if fewest == 1 else f"{fewest} or more"
    if fewest == most:
        return "exactly one upstream node" if most == 1 else f"exactly {most} nodes"
    return f"{fewest} to {most} upstream nodes"


def _count_error(
    node_id: str, kind: str, found: int, rule: str
) -> InvalidParameterError:
    """Return the error of a node with the wrong number of inflows."""
    return InvalidParameterError(
        f"Node {node_id!r} is a {kind} and takes {rule}, but lists {found}",
        details={
            "reason": "upstream_count",
            "node_id": node_id,
            "type": kind,
            "found": found,
        },
        hint=f"A {kind} takes {rule}.",
    )


def _check_fields(
    node_id: str, kind: str, fields: Mapping[str, Any], allowed: Sequence[str]
) -> None:
    """Refuse a field that the type of the node does not take."""
    every = (*_COMMON, *allowed)
    for key in fields:
        if key not in every:
            raise InvalidParameterError(
                f"Node {node_id!r} is a {kind} and takes no {shown(key)}",
                details={
                    "reason": "unknown_field",
                    "node_id": node_id,
                    "field": shown(key),
                    "allowed": list(every),
                },
                hint=f"A {kind} takes {', '.join(every)}.",
            )


@contextmanager
def _observed() -> Iterator[list[RoutingNotice]]:
    """Collect the warnings that the library issues inside the block as notices.

    A ``UserWarning`` (a value outside the usual range of a formula) becomes a notice
    whose code is its class's name in snake_case (``outside_applicability`` for
    :class:`szkarpawa.OutsideApplicability`, ``user_warning`` for a plain
    ``UserWarning``), once for the same text, of the level of a
    :class:`~szkarpawa.SzkarpawaWarning`, Hydrolog's own included (``uh_substeps`` is
    ``"info"``), else ``"warning"``. A :class:`~szkarpawa.SzkarpawaWarning` keeps its
    details, the method, the parameter, the value and the range of
    ``outside_applicability`` included. A warning of another category is issued again
    when the block ends. The list is filled then.
    """
    notices: list[RoutingNotice] = []
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        yield notices
    seen: set[str] = set()
    for item in caught:
        if issubclass(item.category, UserWarning):
            text = str(item.message).strip() or item.category.__name__
            if text not in seen:
                seen.add(text)
                code = re.sub(r"(?<!^)(?=[A-Z])", "_", item.category.__name__).lower()
                level = (
                    item.category.level
                    if issubclass(item.category, SzkarpawaWarning)
                    else "warning"
                )
                details = (
                    item.message.details or None
                    if isinstance(item.message, SzkarpawaWarning)
                    else None
                )
                notices.append(RoutingNotice(code, text, level, details))
        else:
            warnings.warn_explicit(
                item.message, item.category, item.filename, item.lineno
            )


@dataclass(frozen=True)
class Axis:
    """The time axis that a source node brings into the network.

    Attributes
    ----------
    timestep_min : float or None
        The step of the hydrograph [min]; ``None`` when the node takes the step of the
        network.
    start_min : float
        The first time of the hydrograph [min].
    """

    timestep_min: float | None
    start_min: float


@dataclass(frozen=True)
class Context:
    """What a node needs to know of the run that it is evaluated in.

    Attributes
    ----------
    timestep_min : float
        The time step of the network [min].
    rainfall : RainfallSource or None
        The rainfall that the network gives a subcatchment that has none of its own
        (``RoutingNetwork(..., rainfall=...)``); ``None`` when it has no default.
    """

    timestep_min: float
    rainfall: RainfallSource | None = None


@dataclass
class NodeOutput:
    """What a node gives when it is evaluated.

    Attributes
    ----------
    hydrograph : Hydrograph
        The hydrograph that leaves the node.
    run : RoutingResult or None
        The run of the routing element of a ``Channel`` or a ``Reservoir``.
    rainfall : HyetographResult or None
        The rain that a ``Subcatchment`` that makes its own hydrograph took, at the
        time step of the network.
    source : RainfallSource or None
        The source of that rain: the rainfall of the subcatchment or the default of
        the network.
    notices : tuple of RoutingNotice
        What the calculation observed: the notices of the run of a reach, the warnings
        of the library and the notices of the rain of a subcatchment.
    """

    hydrograph: Hydrograph
    run: RoutingResult | None = None
    rainfall: HyetographResult | None = None
    source: RainfallSource | None = None
    notices: tuple[RoutingNotice, ...] = ()


NODE_TYPES: Registry[Node] = Registry("type", key="kind", reason="unknown_type")
"""The kinds of node by name, the ``type`` of a node in a document: a new kind is a new
:class:`Node` that is registered here (``@NODE_TYPES.register``)."""


class Node(ABC):
    """A node of a :class:`RoutingNetwork`: a source, an element, a sum or the end.

    The base of the node classes. It holds the ``id`` and the nodes that flow into the
    node (``inflows``) and is immutable: :meth:`with_inflows` returns a copy. A
    subclass sets the class attributes below, implements :meth:`evaluate`,
    :meth:`describe`, :meth:`read_document` and :meth:`document_fields` (what a
    document says of it, read and written), and is registered in :data:`NODE_TYPES`.
    Every node, whatever its kind, can also carry a :attr:`description` and a
    :attr:`position` (ADR-0023): the copies :meth:`with_description` and
    :meth:`with_position` give them, the base class reads and writes them in a document
    (:meth:`read_entry`, :meth:`to_document`), and they change no calculation.

    Parameters
    ----------
    id : str
        The name of the node, unique in the network without regard to case; it names
        the file of the node, so it is plain: letters, digits, ``_``, ``.`` and ``-``,
        at most :data:`MAX_ID_CHARS` characters, and not a device name of Windows
        (``con``, ``prn``, ``aux``, ``nul``, ``com1`` to ``com9``, ``lpt1`` to
        ``lpt9``, in any case and with any extension).
    inflows : iterable of Node, optional
        The nodes that flow into this one. A node of a kind that takes fewer is refused
        when more are given; one that takes more is refused by the network when it has
        fewer (:meth:`with_inflows` connects a node afterwards).

    Attributes
    ----------
    kind : str
        The ``type`` of the node in a document.
    inflow_count : tuple of (int, int or None)
        The fewest and the most nodes that flow into a node of this kind (``None``: no
        limit).
    terminal : bool
        Whether the node is the end of the network: a network has exactly one.

    Raises
    ------
    InvalidParameterError
        With ``details.reason`` ``invalid_id`` or ``reserved_name``; ``type``,
        ``upstream_count`` or ``duplicate_upstream`` for the inflows (and
        ``details.node_id``).
    """

    kind: ClassVar[str]
    inflow_count: ClassVar[tuple[int, int | None]] = (1, 1)
    terminal: ClassVar[bool] = False
    _description: str | None = None
    _position: Position | None = None

    def __init__(self, id: str, inflows: Iterable[Node] = ()) -> None:
        """Check the id and the inflows."""
        self._id = _check_id(id)
        self._inflows = self._checked(tuple(inflows))

    def _checked(self, inflows: tuple[Node, ...]) -> tuple[Node, ...]:
        """Return ``inflows`` when they are nodes, at most as many as the kind takes."""
        for item in inflows:
            if not isinstance(item, Node):
                raise InvalidParameterError(
                    f"Node {self._id!r}: an inflow must be a node, not "
                    f"{type(item).__name__}",
                    details={
                        "reason": "wrong_type",
                        "node_id": self._id,
                        "field": "inflows",
                    },
                )
        fewest, most = self.inflow_count
        if most is not None and len(inflows) > most:
            raise _count_error(self._id, self.kind, len(inflows), _rule(fewest, most))
        if len({id(item) for item in inflows}) != len(inflows):
            raise InvalidParameterError(
                f"Node {self._id!r} lists an upstream node twice: its water would be "
                "counted twice",
                details={"reason": "duplicate_upstream", "node_id": self._id},
            )
        return inflows

    @property
    def id(self) -> str:
        """Str: the name of the node."""
        return self._id

    @property
    def inflows(self) -> tuple[Node, ...]:
        """Tuple of Node: the nodes that flow into this one, in the order given."""
        return self._inflows

    @property
    def upstream(self) -> tuple[str, ...]:
        """Tuple of str: the ids of the nodes that flow into this one (``from``)."""
        return tuple(node.id for node in self._inflows)

    def with_inflows(self, *inflows: Node) -> Self:
        """Return a copy of the node that the given nodes flow into.

        Parameters
        ----------
        *inflows : Node
            The nodes that flow into the copy; they replace those of this node.

        Returns
        -------
        Node
            A node of the same class with the same fields.

        Raises
        ------
        InvalidParameterError
            If an inflow is not a node, is given twice or the kind takes fewer.
        """
        clone = copy.copy(self)
        clone._inflows = self._checked(tuple(inflows))
        return clone

    @property
    def description(self) -> str | None:
        """Str or None: plain text that describes the node, for people (ADR-0023)."""
        return self._description

    @property
    def position(self) -> Position | None:
        """Position or None: the cell of the node in the grid of the schematic."""
        return self._position

    def with_description(self, description: str | None) -> Self:
        """Return a copy of the node with a description.

        Parameters
        ----------
        description : str or None
            Plain text of 1 to :data:`MAX_DESCRIPTION_CHARS` characters that is not
            blank, its lines broken by line feeds (:func:`check_description`);
            ``None`` removes the description.

        Returns
        -------
        Node
            A node of the same class with the same fields and inflows.

        Raises
        ------
        InvalidParameterError
            With ``details.node_id``, ``details.field`` ``description`` and
            ``details.reason`` ``wrong_type``, ``empty``, ``too_long`` or
            ``control_character``.
        """
        clone = copy.copy(self)
        clone._description = (
            None if description is None else check_description(description, self._id)
        )
        return clone

    def with_position(self, position: Position | tuple[int, int] | None) -> Self:
        """Return a copy of the node at a cell of the grid of the schematic.

        Parameters
        ----------
        position : Position, tuple of int or None
            ``(x, y)``: whole numbers from ``-MAX_POSITION`` to :data:`MAX_POSITION`,
            ``x`` downstream and ``y`` sideways; ``None`` removes the position.

        Returns
        -------
        Node
            A node of the same class with the same fields and inflows.

        Raises
        ------
        InvalidParameterError
            With ``details.node_id``, ``details.field`` (``position`` or
            ``position.x``...) and ``details.reason`` ``wrong_type`` (not a pair of
            whole numbers) or ``out_of_range``.
        """
        clone = copy.copy(self)
        clone._position = (
            None if position is None else check_position(position, self._id)
        )
        return clone

    def __repr__(self) -> str:
        """Return the class, the id and the ids of the inflows."""
        return f"{type(self).__name__}({self._id!r}, inflows={list(self.upstream)})"

    def axis(self, rainfall: RainfallSource | None = None) -> Axis | None:
        """Return the time axis of the source that the node brings, if it is one.

        Parameters
        ----------
        rainfall : RainfallSource, optional
            The default rainfall of the network, which a node that makes its own
            hydrograph takes when it has none.

        Returns
        -------
        Axis or None
            The step and the first time of the node's own hydrograph; ``None`` for a
            node that only works on its inflows.

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``missing_field`` if the node needs a rainfall and
            there is none.
        """
        return None

    @abstractmethod
    def evaluate(self, inflows: Sequence[Hydrograph], context: Context) -> NodeOutput:
        """Return the hydrograph that leaves the node.

        Parameters
        ----------
        inflows : sequence of Hydrograph
            The hydrographs that leave the nodes upstream, in the order of
            :attr:`inflows`.
        context : Context
            The run: the time step of the network.

        Returns
        -------
        NodeOutput
            The hydrograph and, for an element that routes, its run.
        """

    @abstractmethod
    def describe(self, output: NodeOutput | None = None) -> list[Parameter]:
        """List the parameters of the node, and what an evaluation used.

        Parameters
        ----------
        output : NodeOutput, optional
            What :meth:`evaluate` returned. With it the list holds the values that the
            calculation used, the derived ones too; without it, what is given.

        Returns
        -------
        list of Parameter
            Name, value, unit and source (``given``, ``computed`` or ``default``) of
            every value; empty for a node that has none.
        """

    @classmethod
    @abstractmethod
    def read_document(cls, node_id: str, fields: Mapping[str, Any]) -> dict[str, Any]:
        """Read the fields of a node of a document.

        Parameters
        ----------
        node_id : str
            The id of the node.
        fields : mapping
            The node as the document has it: ``id``, ``type``, ``from``, the
            ``description`` and ``position`` that every node may have (the base class
            reads them: the kind takes no field of these names) and the fields of this
            kind. A value of ``None`` is a field that is not given.

        Returns
        -------
        dict
            The keyword arguments of the constructor (without the id and the inflows).

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``unknown_field``, ``missing_field``,
            ``wrong_type``... and ``details.node_id`` and ``details.field``.
        """

    @abstractmethod
    def document_fields(self) -> dict[str, Any]:
        """Return the fields of the node in a document, besides its id and links.

        The fields that every node has (``description``, ``position``) are the base
        class's (:meth:`to_document`), not the kind's.

        The counterpart of :meth:`read_document`: what that reads from the fields of a
        node, this writes, so that the document of a node, read, gives an equal node.
        The values are JSON-native; a field that has its default, or was not given, is
        left out.

        Returns
        -------
        dict
            The fields of the kind, in the order a document has them.
        """

    def to_document(self) -> dict[str, Any]:
        """Return the node as an entry of a ``hydrolog-network/1`` document.

        Returns
        -------
        dict
            ``id``, ``type``, ``from`` (the ids of the inflows; not there for a node
            that has none), the fields of the kind (:meth:`document_fields`) and then
            ``description`` and ``position`` (``{"x": ..., "y": ...}``) when the node
            has them.

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``unregistered`` if the class of the node is not in
            :data:`NODE_TYPES`: a document cannot name it.
        """
        entry: dict[str, Any] = {"id": self._id, "type": NODE_TYPES.name_of(self)}
        if self._inflows:
            entry["from"] = list(self.upstream)
        entry.update(self.document_fields())
        if self._description is not None:
            entry["description"] = self._description
        if self._position is not None:
            entry["position"] = position_to_document(self._position)
        return entry

    @classmethod
    def read_entry(cls, node_id: str, fields: Mapping[str, Any]) -> NodeEntry:
        """Read a node of a document: the ids of its inflows, its arguments, the rest.

        Parameters
        ----------
        node_id : str
            The id of the node.
        fields : mapping
            The node as the document has it (see :meth:`read_document`).

        Returns
        -------
        NodeEntry
            The ids in ``from``, the arguments of the constructor
            (:meth:`read_document`) and the ``description`` and ``position`` of the
            node.

        Raises
        ------
        InvalidParameterError
            If a field is not valid (:meth:`read_document`, and for ``description``
            and ``position`` the reasons of :func:`check_description` and
            :func:`position_from_document`), an id is not (``invalid_id``,
            ``reserved_name``), ``from`` is not a list of ids (``wrong_type``), the kind
            takes another number of them (``upstream_count``) or an id is listed twice
            (``duplicate_upstream``).
        """
        upstream = upstream_from_document(fields.get("from"), node_id)
        arguments = cls.read_document(node_id, fields)
        description = fields.get("description")
        position = fields.get("position")
        entry = NodeEntry(
            upstream,
            arguments,
            None if description is None else check_description(description, node_id),
            None if position is None else position_from_document(position, node_id),
        )
        check_links(node_id, cls, upstream)
        return entry

    @classmethod
    def build(cls, node_id: str, entry: NodeEntry, inflows: Sequence[Node]) -> Node:
        """Make a node from what :meth:`read_entry` read and the nodes that flow in.

        Parameters
        ----------
        node_id : str
            The id of the node.
        entry : NodeEntry
            What the document says of the node: the keyword arguments of the
            constructor, its description and its position.
        inflows : sequence of Node
            The nodes that flow into it.

        Returns
        -------
        Node
            The node.

        Raises
        ------
        InvalidParameterError
            If the constructor refuses a value; ``details.node_id`` names the node.
        """
        try:
            node = cls(node_id, **entry.arguments).with_inflows(*inflows)
        except InvalidParameterError as exc:
            if exc.details.get("node_id") == node_id:
                raise
            raise _of_node(exc, node_id) from exc
        # a new node, and the values were checked when they were read
        node._description = entry.description
        node._position = entry.position
        return node


@NODE_TYPES.register
class Subcatchment(Node):
    """A source: the hydrograph that a lumped catchment brings into the network.

    A subcatchment is one lumped, homogeneous area; it has no flow paths inside. It
    brings its hydrograph in one of two ways:

    * *given*: ``hydrograph`` is the discharge that leaves the area, computed or
      measured elsewhere;
    * *made*: the ``watershed`` is the area, ``runoff`` the model that turns rain into
      discharge and ``rainfall`` the rain of this subcatchment. The rainfall belongs to
      the subcatchment: two of them can take it from different sources. One that has
      none takes the default of the network (``RoutingNetwork(..., rainfall=...)``), and
      is refused by the network when that does not exist either.

    Parameters
    ----------
    id : str
        The id of the node (see :class:`Node`).
    hydrograph : Hydrograph, optional
        The discharge that leaves the catchment [m3/s]. Not with the rest.
    watershed : WatershedParameters, optional
        The area, with ``runoff``.
    runoff : RunoffModel, optional
        The model of the runoff, for example
        :class:`~hydrolog.routing.CurveNumberRunoff`; it validates the watershed.
    rainfall : RainfallSource, optional
        The rain of the subcatchment, for example :class:`~hydrolog.routing.DesignStorm`
        or :class:`~hydrolog.routing.RainfallSeries`.

    Raises
    ------
    InvalidParameterError
        If the id is not valid (see :class:`Node`), the source is not one of the two
        (``details.reason`` ``missing_field`` or ``conflict``, ``details.field``), an
        argument is of the wrong class (``wrong_type``) or the model refuses the
        watershed (``missing_field`` of ``cn``...).

    Examples
    --------
    >>> from hydrolog.routing import Hydrograph, Subcatchment
    >>> source = Subcatchment("A", Hydrograph.from_step([0.0, 2.0, 1.0], 10.0))
    >>> source.hydrograph.peak_discharge_m3s
    2.0
    """

    kind = "subcatchment"
    inflow_count = (0, 0)
    _MADE: ClassVar[tuple[str, ...]] = ("watershed", "runoff", "rainfall")

    def __init__(
        self,
        id: str,
        hydrograph: Hydrograph | None = None,
        *,
        watershed: WatershedParameters | None = None,
        runoff: RunoffModel | None = None,
        rainfall: RainfallSource | None = None,
    ) -> None:
        """Create the node."""
        super().__init__(id)
        if hydrograph is not None:
            self._check_given(hydrograph, watershed, runoff, rainfall)
        else:
            self._check_made(watershed, runoff, rainfall)
        self._hydrograph = hydrograph
        self._watershed = watershed
        self._runoff = runoff
        self._rainfall = rainfall

    def _fail(
        self, message: str, reason: str, field: str, hint: str | None = None
    ) -> NoReturn:
        """Raise the error of the source of the node."""
        raise InvalidParameterError(
            f"Node {self._id!r}: {message}",
            details={"reason": reason, "node_id": self._id, "field": field},
            hint=hint,
        )

    def _check_given(
        self,
        hydrograph: object,
        watershed: object,
        runoff: object,
        rainfall: object,
    ) -> None:
        """Check a node that is given its hydrograph: nothing makes another one."""
        if not isinstance(hydrograph, Hydrograph):
            self._fail(
                f"the hydrograph must be a Hydrograph, not {type(hydrograph).__name__}",
                "wrong_type",
                "hydrograph",
            )
        for name, value in (
            ("watershed", watershed),
            ("runoff", runoff),
            ("rainfall", rainfall),
        ):
            if value is not None:
                self._fail(
                    f"it has a hydrograph and a {name}, a subcatchment has one source",
                    "conflict",
                    name,
                    "Give a hydrograph, or a watershed with a runoff model and a "
                    "rainfall.",
                )

    def _check_made(self, watershed: object, runoff: object, rainfall: object) -> None:
        """Check a node that makes its hydrograph: the area, the model, the rain."""
        if watershed is None and runoff is None:
            self._fail(
                "it needs a hydrograph, or a watershed with a runoff model",
                "missing_field",
                "hydrograph",
                "Give 'hydrograph', or 'watershed' and 'runoff'.",
            )
        for name, value, expected in (
            ("watershed", watershed, WatershedParameters),
            ("runoff", runoff, RunoffModel),
            ("rainfall", rainfall, RainfallSource),
        ):
            if value is None:
                if name != "rainfall":
                    self._fail(
                        f"it has no {name}: the runoff model and the watershed go "
                        "together",
                        "missing_field",
                        name,
                        "Give 'hydrograph', or 'watershed' and 'runoff'.",
                    )
            elif not isinstance(value, expected):
                self._fail(
                    f"{name} must be a {expected.__name__}, not {type(value).__name__}",
                    "wrong_type",
                    name,
                )
        assert isinstance(watershed, WatershedParameters)
        assert isinstance(runoff, RunoffModel)
        try:
            with within("watershed"):
                runoff.validate(watershed)
        except InvalidParameterError as exc:
            raise _of_node(exc, self._id) from exc

    @property
    def hydrograph(self) -> Hydrograph | None:
        """Hydrograph or None: the discharge that the node was given."""
        return self._hydrograph

    @property
    def watershed(self) -> WatershedParameters | None:
        """WatershedParameters or None: the area of a node that makes its hydrograph."""
        return self._watershed

    @property
    def runoff(self) -> RunoffModel | None:
        """RunoffModel or None: the model that makes the hydrograph of the node."""
        return self._runoff

    @property
    def rainfall(self) -> RainfallSource | None:
        """RainfallSource or None: the rain of the node, none for the network's."""
        return self._rainfall

    def axis(self, rainfall: RainfallSource | None = None) -> Axis:
        """Return the step and the first time of the hydrograph.

        A node that makes its hydrograph starts at 0 and has the step of its rainfall:
        the step of a series, or none (the network's) for a design storm.

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``missing_field`` and ``details.field``
            ``rainfall`` if the node has no rainfall and the network has no default.
        """
        if self._hydrograph is not None:
            return Axis(self._hydrograph.timestep_min, self._hydrograph.start_min)
        source = self._rainfall if self._rainfall is not None else rainfall
        if source is None:
            self._fail(
                "it makes its own hydrograph and has no rainfall",
                "missing_field",
                "rainfall",
                "Give the subcatchment a rainfall, or the network one for all the "
                "subcatchments that have none (RoutingNetwork(..., rainfall=...), "
                "'rainfall' of the document).",
            )
        return Axis(source.timestep_min, 0.0)

    def evaluate(self, inflows: Sequence[Hydrograph], context: Context) -> NodeOutput:
        """Return the hydrograph of the node: the given one, or the one it makes.

        The rain is cut at the time step of the network and handed to the model with
        the watershed. The warnings that the library issues on the way are notices of
        the output; a design storm whose duration is not a whole number of steps is
        refused (``details.reason`` ``not_multiple``).
        """
        if self._hydrograph is not None:
            return NodeOutput(self._hydrograph)
        source = self._rainfall if self._rainfall is not None else context.rainfall
        assert source is not None  # axis() refused the node without a rainfall
        assert self._runoff is not None and self._watershed is not None
        step = context.timestep_min
        with _observed() as notices:
            hyetograph = source.hyetograph(step)
            hydrograph = self._runoff.hydrograph(hyetograph, self._watershed, step)
        return NodeOutput(
            hydrograph,
            rainfall=hyetograph,
            source=source,
            notices=tuple(notices),
        )

    def describe(self, output: NodeOutput | None = None) -> list[Parameter]:
        """List what the rain and the runoff model used.

        Nothing for a node that was given its hydrograph: the hydrograph is the whole
        of it. For one that makes it, the parameters of the rainfall, then those of the
        runoff model, with the values that the run derived when there is an ``output``.
        The rainfall is the one of the node, or the default of the network that the
        output tells.
        """
        if self._runoff is None or self._watershed is None:
            return []
        hyetograph = None if output is None else output.rainfall
        source = self._rainfall
        if source is None and output is not None:
            source = output.source
        listed = [] if source is None else source.describe(hyetograph)
        return [*listed, *self._runoff.describe(self._watershed, hyetograph)]

    def document_fields(self) -> dict[str, Any]:
        """Return the hydrograph, or the ``watershed``, ``runoff`` and ``rainfall``.

        A node that was given its hydrograph writes it as ``times_min`` with
        ``discharge_m3s``; one that makes it writes the objects that make it, the
        rainfall only when the node has its own.
        """
        if self._hydrograph is not None:
            return {
                "times_min": self._hydrograph.times_min.tolist(),
                "discharge_m3s": self._hydrograph.discharge_m3s.tolist(),
            }
        assert self._watershed is not None and self._runoff is not None
        fields: dict[str, Any] = {
            "watershed": self._watershed.to_dict(),
            "runoff": runoff_to_document(self._runoff),
        }
        if self._rainfall is not None:
            fields["rainfall"] = rainfall_to_document(self._rainfall)
        return fields

    @classmethod
    def read_document(cls, node_id: str, fields: Mapping[str, Any]) -> dict[str, Any]:
        """Read ``times_min`` with ``discharge_m3s``, or ``watershed`` with ``runoff``.

        A node that makes its hydrograph has ``watershed``, ``runoff`` and, unless the
        network has one for it, ``rainfall`` (see :class:`Subcatchment`); one that is
        given it has the hydrograph inline.
        """
        _check_fields(
            node_id, cls.kind, fields, ("times_min", "discharge_m3s", *cls._MADE)
        )
        times, values = fields.get("times_min"), fields.get("discharge_m3s")
        made = [name for name in cls._MADE if fields.get(name) is not None]
        if made:
            for name, value in (("times_min", times), ("discharge_m3s", values)):
                if value is not None:
                    raise InvalidParameterError(
                        f"Node {node_id!r} has {name!r} and {made[0]!r}: a "
                        "subcatchment has one source",
                        details={
                            "reason": "conflict",
                            "node_id": node_id,
                            "field": name,
                        },
                        hint="Give a hydrograph, or a watershed with a runoff model.",
                    )
            readers = {
                "watershed": watershed_from_document,
                "runoff": runoff_from_document,
                "rainfall": rainfall_from_document,
            }
            arguments: dict[str, Any] = {}
            try:
                for name in made:
                    with within(name):
                        arguments[name] = readers[name](fields[name])
            except InvalidParameterError as exc:
                raise _of_node(exc, node_id) from exc
            return arguments
        if times is None or values is None:
            absent = "discharge_m3s" if values is None else "times_min"
            raise InvalidParameterError(
                f"Node {node_id!r} is a subcatchment and needs {absent!r}",
                details={
                    "reason": "missing_field",
                    "node_id": node_id,
                    "field": absent,
                },
                hint="Give 'times_min' with 'discharge_m3s', or a 'watershed' with a "
                "'runoff' model.",
            )
        try:
            return {"hydrograph": Hydrograph(times, values)}
        except InvalidParameterError as exc:
            raise _of_node(exc, node_id) from exc


@NODE_TYPES.register
class Channel(Node):
    """A reach of the stream: it routes its inflow through a routing element.

    Parameters
    ----------
    id : str
        The id of the node (see :class:`Node`).
    reach : Reach
        The element that routes: a :class:`LagReach`, a :class:`MuskingumReach`, any
        other :class:`Reach`. A reach in the document is called ``"reach"``.
    inflow : Node, optional
        The node that flows into the channel; it can be given later
        (:meth:`Node.with_inflows`).
    initial_outflow_m3s : float, optional
        Outflow at the first ordinate [m3/s], >= 0; default the first inflow ordinate
        (:meth:`Reach.route`).
    extend_min : float, optional
        Time added after the last inflow ordinate [min], >= 0; default until the
        outflow has settled (:meth:`Reach.route`).

    Raises
    ------
    InvalidParameterError
        If the id, the element or a run option is not valid (``details.node_id``).

    Examples
    --------
    >>> from hydrolog.routing import Channel, Hydrograph, LagReach, Subcatchment
    >>> source = Subcatchment("A", Hydrograph.from_step([0.0, 2.0, 1.0], 10.0))
    >>> channel = Channel("R", LagReach(lag_min=20.0), inflow=source)
    >>> channel.upstream
    ('A',)
    """

    kind = "reach"
    _method_fields: ClassVar[tuple[str, ...]] = ("method",)

    def __init__(
        self,
        id: str,
        reach: Reach,
        *,
        inflow: Node | None = None,
        initial_outflow_m3s: float | None = None,
        extend_min: float | None = None,
    ) -> None:
        """Create the node."""
        super().__init__(id, () if inflow is None else (inflow,))
        self._check_reach(reach)
        self._reach = reach
        try:
            self._initial_outflow_m3s = (
                None
                if initial_outflow_m3s is None
                else in_range(initial_outflow_m3s, "initial_outflow_m3s", minimum=0.0)
            )
            self._extend_min = (
                None
                if extend_min is None
                else in_range(extend_min, "extend_min", minimum=0.0)
            )
        except InvalidParameterError as exc:
            raise _of_node(exc, id) from exc

    def _check_reach(self, reach: Reach) -> None:
        """Refuse an element that this kind of node does not route with."""
        if not isinstance(reach, Reach):
            raise InvalidParameterError(
                f"Node {self._id!r} routes with a Reach, not {type(reach).__name__}",
                details={"reason": "wrong_type", "node_id": self._id, "field": "reach"},
            )

    @property
    def reach(self) -> Reach:
        """Reach: the element that routes."""
        return self._reach

    @property
    def initial_outflow_m3s(self) -> float | None:
        """Float or None: the outflow at the first ordinate [m3/s], if it was given."""
        return self._initial_outflow_m3s

    @property
    def extend_min(self) -> float | None:
        """Float or None: the time added after the last ordinate [min], if given."""
        return self._extend_min

    def evaluate(self, inflows: Sequence[Hydrograph], context: Context) -> NodeOutput:
        """Route the inflow through the element."""
        run = self._reach.route(
            inflows[0],
            initial_outflow_m3s=self._initial_outflow_m3s,
            extend_min=self._extend_min,
        )
        return NodeOutput(run.outflow, run=run, notices=tuple(run.notices))

    def describe(self, output: NodeOutput | None = None) -> list[Parameter]:
        """List the parameters of the element and the run options.

        The initial outflow and the extension are ``"default"`` when they were not
        given: with a run, the values that the run used.
        """
        run = None if output is None else output.run
        listed = self._reach.describe(run)
        if self._initial_outflow_m3s is not None:
            listed.append(
                parameter("initial_outflow_m3s", self._initial_outflow_m3s, "given")
            )
        elif run is not None:
            listed.append(
                parameter(
                    "initial_outflow_m3s", float(run.inflow.discharge_m3s[0]), "default"
                )
            )
        if self._extend_min is not None:
            listed.append(parameter("extend_min", self._extend_min, "given"))
        elif run is not None:
            listed.append(parameter("extend_min", run.extension_min, "default"))
        return listed

    def document_fields(self) -> dict[str, Any]:
        """Return the ``method``, the options of the element and the run options.

        An option that has the default of the constructor is left out, and so is a run
        option that was not given. A reservoir has no ``method``: its element is a level
        pool.

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``unregistered`` if the element is of a class that
            :data:`~hydrolog.routing.REACH_METHODS` does not know.
        """
        name = REACH_METHODS.name_of(self._reach)
        fields: dict[str, Any] = {"method": name} if self._method_fields else {}
        fields.update(without_defaults(type(self._reach), self._reach.options()))
        if self._initial_outflow_m3s is not None:
            fields["initial_outflow_m3s"] = self._initial_outflow_m3s
        if self._extend_min is not None:
            fields["extend_min"] = self._extend_min
        return fields

    @classmethod
    def _method(cls, node_id: str, fields: Mapping[str, Any]) -> str:
        """Return the ``method`` of the node: a reach names it."""
        method = fields.get("method")
        if method is None:
            raise InvalidParameterError(
                f"Node {node_id!r} is a reach and needs a 'method'",
                details={
                    "reason": "missing_field",
                    "node_id": node_id,
                    "field": "method",
                },
                hint=f"The methods are {', '.join(REACH_METHODS.names)}.",
            )
        REACH_METHODS.resolve(method, f"Node {node_id!r}", node_id=node_id)
        return str(method)

    @classmethod
    def read_document(cls, node_id: str, fields: Mapping[str, Any]) -> dict[str, Any]:
        """Read ``method`` and the options of that method, and the run options."""
        method = cls._method(node_id, fields)
        element = REACH_METHODS[method]
        names, required = constructor_arguments(element)
        _check_fields(
            node_id, cls.kind, fields, (*cls._method_fields, *_RUN_FIELDS, *names)
        )
        options = {name: fields[name] for name in names if fields.get(name) is not None}
        for name in required:
            if name not in options:
                raise InvalidParameterError(
                    f"Node {node_id!r} routes by {method} and needs {name!r}",
                    details={
                        "reason": "missing_field",
                        "node_id": node_id,
                        "field": name,
                    },
                )
        try:
            reach = element(**options)
        except InvalidParameterError as exc:
            raise _of_node(exc, node_id) from exc
        return {
            "reach": reach,
            "initial_outflow_m3s": fields.get("initial_outflow_m3s"),
            "extend_min": fields.get("extend_min"),
        }


@NODE_TYPES.register
class Reservoir(Channel):
    """A reservoir: a :class:`Channel` that routes by level pool.

    Parameters
    ----------
    id : str
        The id of the node (see :class:`Node`).
    reach : LevelPoolReach
        The storage-outflow table of the reservoir.
    inflow, initial_outflow_m3s, extend_min
        As in :class:`Channel`.

    Raises
    ------
    InvalidParameterError
        With ``details.reason`` ``reservoir_model`` if ``reach`` is another element.
    """

    kind = "reservoir"
    _method_fields = ()

    def _check_reach(self, reach: Reach) -> None:
        """Refuse an element that is not a level pool."""
        if not isinstance(reach, LevelPoolReach):
            raise InvalidParameterError(
                f"Node {self._id!r} is a reservoir and routes with a LevelPoolReach",
                details={
                    "reason": "reservoir_model",
                    "node_id": self._id,
                    "model": type(reach).__name__,
                },
                hint="A reach with another model is a node of type reach.",
            )

    @classmethod
    def _method(cls, node_id: str, fields: Mapping[str, Any]) -> str:
        """Return ``level-pool``: a reservoir has no ``method``."""
        return LevelPoolReach.model


@NODE_TYPES.register
class Junction(Node):
    """A confluence: it adds the hydrographs that flow into it.

    Hydrographs of different lengths are added on the longest axis; the shorter ones are
    held at their last value, as the inflow of a reach is held over its extension.

    Parameters
    ----------
    id : str
        The id of the node (see :class:`Node`).
    inflows : iterable of Node
        The nodes that flow into the junction, at least one by the time the network is
        made.

    Raises
    ------
    InvalidParameterError
        If the id or an inflow is not valid (see :class:`Node`).
    """

    kind = "junction"
    inflow_count = (1, None)

    def evaluate(self, inflows: Sequence[Hydrograph], context: Context) -> NodeOutput:
        """Add the hydrographs; a notice gives the water that holding them adds."""
        held = _held_tails(self.upstream, inflows)
        return NodeOutput(_sum(inflows), notices=() if held is None else (held,))

    def describe(self, output: NodeOutput | None = None) -> list[Parameter]:
        """Return no parameters: a junction only adds."""
        return []

    def document_fields(self) -> dict[str, Any]:
        """Return nothing: a junction has no field of its own."""
        return {}

    @classmethod
    def read_document(cls, node_id: str, fields: Mapping[str, Any]) -> dict[str, Any]:
        """Read nothing: a junction has no field of its own."""
        _check_fields(node_id, cls.kind, fields, ())
        return {}


@NODE_TYPES.register
class Outlet(Node):
    """The end of the network: its hydrograph is the result.

    Parameters
    ----------
    id : str
        The id of the node (see :class:`Node`).
    inflow : Node, optional
        The node that flows into the outlet; it can be given later
        (:meth:`Node.with_inflows`).

    Raises
    ------
    InvalidParameterError
        If the id or the inflow is not valid (see :class:`Node`).
    """

    kind = "outlet"
    terminal = True

    def __init__(self, id: str, inflow: Node | None = None) -> None:
        """Create the node."""
        super().__init__(id, () if inflow is None else (inflow,))

    def evaluate(self, inflows: Sequence[Hydrograph], context: Context) -> NodeOutput:
        """Return the hydrograph that reaches the outlet."""
        return NodeOutput(inflows[0])

    def describe(self, output: NodeOutput | None = None) -> list[Parameter]:
        """Return no parameters: the outlet only ends the network."""
        return []

    def document_fields(self) -> dict[str, Any]:
        """Return nothing: the outlet has no field of its own."""
        return {}

    @classmethod
    def read_document(cls, node_id: str, fields: Mapping[str, Any]) -> dict[str, Any]:
        """Read nothing: the outlet has no field of its own."""
        _check_fields(node_id, cls.kind, fields, ())
        return {}


@dataclass
class NodeSummary(JsonResultMixin):
    """What a result says of one node: its place, its figures and its parameters.

    Attributes
    ----------
    id : str
        The id of the node.
    type : str
        The kind of the node (``"subcatchment"``, ``"reach"``, ``"reservoir"``,
        ``"junction"``, ``"outlet"``, or the ``kind`` of a class added to
        :data:`NODE_TYPES`).
    inflows : tuple of str
        The ids of the nodes that flow into it.
    peak_m3s : float
        Peak of the hydrograph that leaves the node [m3/s].
    time_to_peak_min : float
        Time of the peak [min].
    volume_m3 : float
        Volume under the hydrograph (trapezoid sum) [m3].
    parameters : list of Parameter
        The values that the calculation of the node used (:meth:`Node.describe`): the
        ones given, the defaults and the ones derived by the run.
    notices : list of RoutingNotice
        What the calculation observed: the notices of the run of a reach, the warnings
        of the library and the notices of the rain of a subcatchment.
    """

    id: str
    type: str
    inflows: tuple[str, ...]
    peak_m3s: float
    time_to_peak_min: float
    volume_m3: float
    parameters: list[Parameter]
    notices: list[RoutingNotice]


@dataclass
class NetworkResult(JsonResultMixin):
    """The outcome of routing a network.

    Attributes
    ----------
    name : str or None
        The name of the network.
    order : tuple of str
        The ids in the order they were evaluated: headwaters first.
    outlet : str
        The id of the outlet node.
    timestep_min : float
        The time step of every hydrograph [min].
    hydrographs : dict of str to Hydrograph
        The hydrograph that leaves each node: the source of a ``Subcatchment``, the
        outflow of a ``Channel`` or ``Reservoir`` (extended until it settled), the sum
        of a ``Junction`` and, for the ``Outlet``, the hydrograph that reaches it.
    runs : dict of str to RoutingResult
        The result of each ``Channel`` and ``Reservoir``: parameters, storage at both
        ends, volume balance and notices.
    rainfall : dict of str to HyetographResult
        The rain of each ``Subcatchment`` that made its own hydrograph, at the time
        step of the network.
    nodes : dict of str to NodeSummary
        For each node its inflows, peak, time to peak, volume, the parameters of its
        calculation and the notices.
    """

    name: str | None
    order: tuple[str, ...]
    outlet: str
    timestep_min: float
    hydrographs: dict[str, Hydrograph]
    runs: dict[str, RoutingResult]
    rainfall: dict[str, HyetographResult]
    nodes: dict[str, NodeSummary]


def _sum(hydrographs: Sequence[Hydrograph]) -> Hydrograph:
    """Add hydrographs on one time axis; shorter ones are held at their last value."""
    longest = max(hydrographs, key=len)
    total = np.zeros(len(longest))
    for hydrograph in hydrographs:
        total += hydrograph.extended(len(longest) - len(hydrograph)).discharge_m3s
    return Hydrograph(longest.times_min, total)


def _held_tails(
    ids: Sequence[str], hydrographs: Sequence[Hydrograph]
) -> RoutingNotice | None:
    """Return the notice of the water that :func:`_sum` adds by holding tails.

    A hydrograph that ends above zero before the longest one is held at its last value
    to the end of that one. ``None`` when the water so added is at most
    ``TAIL_TOLERANCE`` of the volume of the hydrographs.
    """
    longest = max(len(hydrograph) for hydrograph in hydrographs)
    added = {
        name: hydrograph.extended(longest - len(hydrograph)).volume_m3
        - hydrograph.volume_m3
        for name, hydrograph in zip(ids, hydrographs, strict=True)
        if len(hydrograph) < longest and hydrograph.discharge_m3s[-1] > 0.0
    }
    total = sum(added.values())
    volume = sum(hydrograph.volume_m3 for hydrograph in hydrographs)
    if total <= TAIL_TOLERANCE * volume:
        return None
    share = 100.0 * total / volume
    names = list(added)
    return RoutingNotice.of(
        JunctionTailHeld(inflows=names, added_volume_m3=total, added_pct=share)
    )


def _reachable(roots: Sequence[Node]) -> list[Node]:
    """Return the roots and every node upstream of them, each once, roots first."""
    found: dict[int, Node] = {}
    for root in roots:
        found.setdefault(id(root), root)
    queue = list(found.values())
    position = 0
    while position < len(queue):
        for node in queue[position].inflows:
            if id(node) not in found:
                found[id(node)] = node
                queue.append(node)
        position += 1
    return queue


def upstream_from_document(value: object, node_id: str) -> tuple[str, ...]:
    """Read the ``from`` of a node of a document: the ids that flow into it.

    Parameters
    ----------
    value : object
        The value of ``from``; ``None`` for a node that lists none.
    node_id : str
        The id of the node, for the error.

    Returns
    -------
    tuple of str
        The ids in the order listed; empty without ``from``.

    Raises
    ------
    InvalidParameterError
        With ``details.reason`` ``wrong_type`` (``details.field`` ``from``) if the value
        is not a list of strings.
    """
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
        raise InvalidParameterError(
            f"Node {node_id!r}: 'from' must be a list of node ids",
            details={"reason": "wrong_type", "node_id": node_id, "field": "from"},
            hint='Write the ids that flow into the node as a list: ["A", "B"].',
        )
    return tuple(value)


def check_links(node_id: str, kind: type[Node], upstream: Sequence[str]) -> None:
    """Refuse the links of one node of a document that no network can have.

    The first part of the one check of a network's structure, shared by the reader of
    the network (:meth:`Node.read_entry`) and the reader of its structure alone
    (:func:`~hydrolog.routing.document.read_structure`, ADR-0025), so the two give the
    same reasons; :func:`check_graph` is the second part.

    Parameters
    ----------
    node_id : str
        The id of the node.
    kind : type
        The class of the node (its ``kind`` and ``inflow_count``).
    upstream : sequence of str
        The ids that flow into it (its ``from``).

    Raises
    ------
    InvalidParameterError
        With ``details.reason`` ``invalid_id`` or ``reserved_name`` (the node's id, or
        an id it lists), ``upstream_count`` (``type``, ``found``: the kind takes
        another number of inflows) or ``duplicate_upstream`` (an id listed twice);
        always ``details.node_id``.
    """
    _check_id(node_id)
    for item in upstream:
        _check_id(item, role="upstream id")
    fewest, most = kind.inflow_count
    if len(upstream) < fewest or (most is not None and len(upstream) > most):
        raise _count_error(node_id, kind.kind, len(upstream), _rule(fewest, most))
    if len(set(upstream)) != len(upstream):
        raise InvalidParameterError(
            f"Node {node_id!r} lists an upstream node twice: its water would be "
            "counted twice",
            details={"reason": "duplicate_upstream", "node_id": node_id},
        )


def check_unique(ids: Iterable[str]) -> None:
    """Refuse two ids that are equal without regard to case: an id names a file.

    Parameters
    ----------
    ids : iterable of str
        The ids of the nodes, the earlier first.

    Raises
    ------
    InvalidParameterError
        With ``details.reason`` ``duplicate_node`` (``node_id`` is the later of the two
        ids, ``other_id`` the earlier).
    """
    folded: dict[str, str] = {}
    for node_id in ids:
        earlier = folded.get(node_id.casefold())
        if earlier is not None:
            raise InvalidParameterError(
                f"Node {node_id!r} repeats the id of node {earlier!r} (ids are "
                "compared without regard to case)",
                details={
                    "reason": "duplicate_node",
                    "node_id": node_id,
                    "other_id": earlier,
                },
                hint="Every node needs its own id: it names the file of the node.",
            )
        folded[node_id.casefold()] = node_id


def _no_nodes() -> InvalidParameterError:
    """Return the error of a network without nodes (``empty``)."""
    return InvalidParameterError(
        "A network needs at least one node", details={"reason": "empty"}
    )


def check_graph(
    nodes: Sequence[tuple[str, type[Node], Sequence[str]]],
) -> tuple[list[str], str]:
    """Check the graph of a network; return its order of evaluation and its outlet.

    The second part of the one check of a network's structure, shared by
    :class:`RoutingNetwork` and the reader of a document's structure alone
    (:func:`~hydrolog.routing.document.read_structure`, ADR-0025), so the two give the
    same reasons for the same graph; :func:`check_links` is the first part.

    Parameters
    ----------
    nodes : sequence of tuple
        Every node as ``(id, kind, upstream)``: its id, its class (``kind``,
        ``inflow_count`` and ``terminal``) and the ids that flow into it.

    Returns
    -------
    order : list of str
        The ids in the order of evaluation: headwaters first, and among the nodes
        that are ready the smallest id first.
    outlet : str
        The id of the outlet.

    Raises
    ------
    InvalidParameterError
        The first problem, with ``details.reason`` and its facts: ``empty``;
        ``duplicate_node`` (``node_id``, ``other_id``); ``upstream_count``
        (``node_id``, ``type``, ``found``); ``unknown_upstream`` (``node_id``,
        ``upstream_id``, ``n_unknown``) or ``cycle`` (``nodes``, in flow order);
        ``several_downstream`` (``node_id``, ``downstream``); ``no_outlet``;
        ``several_outlets`` (``nodes``); ``outlet_has_downstream`` (``node_id``,
        ``downstream``); ``disconnected_node`` (``node_id``: a node that feeds
        nothing and is not the outlet, ``n_disconnected``: the nodes that do not
        reach the outlet).
    """
    if not nodes:
        raise _no_nodes()
    check_unique([node_id for node_id, _, _ in nodes])
    for node_id, kind, listed in nodes:
        fewest, most = kind.inflow_count
        if len(listed) < fewest or (most is not None and len(listed) > most):
            raise _count_error(node_id, kind.kind, len(listed), _rule(fewest, most))
    upstream = {node_id: tuple(listed) for node_id, _, listed in nodes}
    order = ordered(upstream)
    kinds = {node_id: kind for node_id, kind, _ in nodes}
    terminal = [node_id for node_id in order if kinds[node_id].terminal]
    return order, _outlet(order, upstream, terminal)


def _outlet(
    order: Sequence[str],
    upstream: Mapping[str, Sequence[str]],
    terminal: Sequence[str],
) -> str:
    """Check what a lumped model needs of the shape of a graph; return its outlet.

    ``order`` is the order of evaluation, ``upstream`` the ids that flow into each node
    and ``terminal`` the nodes of a kind that ends a network, in that order.
    """
    downstream: dict[str, list[str]] = {node_id: [] for node_id in order}
    for node_id in order:
        for listed in upstream[node_id]:
            downstream[listed].append(node_id)
    for node_id, receivers in downstream.items():
        if len(receivers) > 1:
            raise InvalidParameterError(
                f"Node {node_id!r} flows into {len(receivers)} nodes "
                f"({', '.join(map(repr, receivers))}): a bifurcation would count "
                "its water twice",
                details={
                    "reason": "several_downstream",
                    "node_id": node_id,
                    "downstream": receivers,
                },
                hint="A node flows into one node; bifurcations are not routed.",
            )
    if not terminal:
        raise InvalidParameterError(
            "The network has no outlet",
            details={"reason": "no_outlet"},
            hint="Add a node of type outlet that lists the last node.",
        )
    if len(terminal) > 1:
        raise InvalidParameterError(
            f"The network has {len(terminal)} outlets "
            f"({', '.join(map(repr, terminal))}), it needs one",
            details={"reason": "several_outlets", "nodes": list(terminal)},
            hint="Join the streams in a junction above a single outlet.",
        )
    outlet = terminal[0]
    if downstream[outlet]:
        raise InvalidParameterError(
            f"The outlet {outlet!r} is listed as upstream by "
            f"{', '.join(map(repr, downstream[outlet]))}",
            details={
                "reason": "outlet_has_downstream",
                "node_id": outlet,
                "downstream": downstream[outlet],
            },
            hint="Nothing flows out of the outlet.",
        )
    reached = {outlet}
    pending = [outlet]
    while pending:
        for listed in upstream[pending.pop()]:
            if listed not in reached:
                reached.add(listed)
                pending.append(listed)
    disconnected = [node_id for node_id in order if node_id not in reached]
    if disconnected:
        # every node that does not reach the outlet ends in a node that feeds nothing
        # and is not the outlet: that is the one to name
        dead_end = next(node_id for node_id in disconnected if not downstream[node_id])
        raise InvalidParameterError(
            f"Node {dead_end!r} flows nowhere: it is not listed by any node and is "
            f"not the outlet ({len(disconnected)} nodes do not reach the outlet "
            f"{outlet!r})",
            details={
                "reason": "disconnected_node",
                "node_id": dead_end,
                "n_disconnected": len(disconnected),
            },
            hint="Make the node an inflow of the node it flows into (the `from` "
            "of that node in a document).",
        )
    return outlet


class RoutingNetwork:
    """A directed acyclic network of routing elements, ready to route.

    The network is the nodes that its roots reach by their inflows: give the
    :class:`Outlet` and everything upstream of it is in the network.

    Parameters
    ----------
    nodes : Node or iterable of Node
        The outlet, or the nodes to start from (several roots are refused when they do
        not end in one outlet). Every node upstream of them belongs to the network,
        listed or not.
    name : str, optional
        A name for the network, reported in the result.
    description : str, optional
        Plain text that describes the network, for people (:func:`check_description`,
        ADR-0023); it is kept in the document and changes no calculation.
    rainfall : RainfallSource, optional
        The rainfall of every subcatchment that makes its own hydrograph and has none of
        its own. A convenience: the rainfall belongs to the subcatchment, and a network
        in which every such subcatchment has its own needs none.
    timestep_min : float, optional
        The time step of the network [min], > 0. Without it the step is that of the
        source hydrographs and of the rainfall series (they must agree), or
        :data:`DEFAULT_TIMESTEP_MIN` for a network whose subcatchments all make their
        own hydrographs from design storms.

    Attributes
    ----------
    name : str or None
        The name of the network.
    description : str or None
        The description of the network.
    rainfall : RainfallSource or None
        The default rainfall of the network.
    given_timestep_min : float or None
        The time step that was given, if any.
    order : tuple of str
        The ids in the order of evaluation: headwaters first, the smallest id first
        among the nodes that are ready, whatever the order of ``nodes``.
    outlet : str
        The id of the outlet.
    timestep_min : float
        The time step of the network [min]: that of every hydrograph.

    Raises
    ------
    InvalidParameterError
        If the nodes do not make a network. ``details.reason`` and the facts that come
        with it: ``empty``; ``duplicate_node`` (``node_id``, ``other_id``: two ids
        equal without regard to case); ``upstream_count`` (``node_id``, ``type``,
        ``found``: a node that has fewer inflows than its kind takes);
        ``unknown_upstream`` and ``cycle`` (only from a node that is not immutable);
        ``several_downstream`` (``node_id``, ``downstream``); ``no_outlet``;
        ``several_outlets`` (``nodes``); ``outlet_has_downstream`` (``node_id``,
        ``downstream``); ``disconnected_node`` (``node_id``: a node that feeds nothing
        and is not the outlet, ``n_disconnected``: the nodes that do not reach the
        outlet); ``missing_field`` (``node_id``, ``field`` ``rainfall``: a subcatchment
        that makes its hydrograph has no rainfall and the network has none);
        ``timestep_mismatch`` (``nodes``, ``timesteps_min``: two sources, or a source
        and the given step, have different time steps) and ``start_mismatch``
        (``nodes``, ``starts_min``); ``details.field`` ``description`` with the reasons
        of :func:`check_description` for the description of the network.
    """

    def __init__(
        self,
        nodes: Node | Iterable[Node],
        *,
        name: str | None = None,
        description: str | None = None,
        rainfall: RainfallSource | None = None,
        timestep_min: float | None = None,
    ) -> None:
        """Check the network and put the nodes in the order of evaluation."""
        roots = [nodes] if isinstance(nodes, Node) else list(nodes)
        if not roots:
            raise _no_nodes()
        for root in roots:
            if not isinstance(root, Node):
                raise InvalidParameterError(
                    f"A network is made of nodes, not {type(root).__name__}",
                    details={"reason": "wrong_type", "value": type(root).__name__},
                )
        if rainfall is not None and not isinstance(rainfall, RainfallSource):
            raise InvalidParameterError(
                "The rainfall of a network must be a RainfallSource, not "
                f"{type(rainfall).__name__}",
                details={"reason": "wrong_type", "field": "rainfall"},
            )
        self.description = (
            None if description is None else check_description(description)
        )
        self.given_timestep_min = (
            None if timestep_min is None else positive(timestep_min, "timestep_min")
        )
        listed = _reachable(roots)
        order, outlet = check_graph(
            [(node.id, type(node), node.upstream) for node in listed]
        )
        by_id = {node.id: node for node in listed}
        self.name = name
        self.rainfall = rainfall
        self._nodes: dict[str, Node] = {node_id: by_id[node_id] for node_id in order}
        self.order: tuple[str, ...] = tuple(order)
        self.outlet = outlet
        self.timestep_min = self._check_time_axes()

    @classmethod
    def from_document(
        cls, document: object, *, prepare: Prepare | None = None
    ) -> RoutingNetwork:
        """Read a network from a ``hydrolog-network/1`` document.

        Parameters
        ----------
        document : mapping
            The document: ``schema`` (``"hydrolog-network/1"``), optionally ``name``,
            ``description``, ``timestep_min`` and ``rainfall`` (the default rainfall of
            the network), and ``nodes``, each with ``id``, ``type``, ``from`` (the ids
            of the inflows), the fields of its kind and, optionally, ``description``
            and ``position``. Values are JSON-native.
        prepare : callable, optional
            Called as ``prepare(node_id, type, entry)`` for every node before it is
            read, to return the entry that is read instead (a front door that takes
            values from files uses it); an error that it raises is not changed.

        Returns
        -------
        RoutingNetwork
            The network.

        Raises
        ------
        InvalidParameterError
            If the document is not valid: ``details.reason`` ``shape``,
            ``unknown_field``, ``missing_field``, ``unknown_schema``, ``wrong_type``,
            ``unknown_type``, ``invalid_id``, ``upstream_count`` and the reasons of
            the nodes and of the network (see :class:`RoutingNetwork`), with
            ``details.node_id`` and ``details.field``.
        """
        from hydrolog.routing.document import read_network

        return read_network(document, prepare=prepare)

    def to_document(self) -> dict[str, Any]:
        """Return the network as a ``hydrolog-network/1`` document.

        The document is JSON-native and :meth:`from_document` reads it back into a
        network that routes the same way. The nodes are listed in the order of
        evaluation; a field that has its default or was not given is left out, and so
        is the ``timestep_min`` that the network took from its sources.

        Returns
        -------
        dict
            ``schema``, ``name``, ``description``, ``timestep_min`` (when it was
            given), ``rainfall`` (the default of the network, if it has one) and
            ``nodes``.

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``unregistered`` if a node, a reach, a rainfall or
            the shape of a storm is of a class that no registry names: a document
            cannot write it.
        """
        from hydrolog.routing.document import write_network

        return write_network(self)

    def schematic(
        self,
        result: NetworkResult | None = None,
        *,
        main_stem: str | Sequence[str] | None = None,
    ) -> dict[str, Any]:
        """Return the schematic of the network, a drawing in the style of a metro map.

        The picture is computed here, so that every consumer draws the same one: the
        document ``hydrolog-network-schematic/1`` holds the nodes with their places on
        an integer grid, the polylines of the edges (every segment at 0, 45 or 90
        degrees), the places of the labels and, per node, its description, the
        parameters of its calculation and, with a ``result``, its peak, time to peak
        and volume. When every node has a :attr:`~Node.position` and no two share a
        cell, the nodes are where their positions put them and the edges follow rule D
        (``layout`` ``given``, ADR-0023). Otherwise the layout is computed (``layout``
        ``computed``, ADR-0013): the main stem is a straight line, the tributaries join
        it at 45 degrees on alternating sides, and no edges cross; positions on some
        nodes only, or two nodes on one cell, give the warning
        :class:`~hydrolog._warnings.PositionsIgnored` (``positions_ignored``).
        :func:`~hydrolog.routing.schematic.schematic_svg` draws the document as SVG.

        Parameters
        ----------
        result : NetworkResult, optional
            The result of :meth:`route` of this network; the nodes then carry its
            values. The layout does not depend on it.
        main_stem : str or sequence of str, optional
            Ids of nodes that the main stem must pass (the head of the main river, or
            the points along it); by default the stem follows the branch with the
            larger drained area at every node, or with more nodes when a headwater has
            no area. It ranks the lines (their colours) of a given layout too.

        Returns
        -------
        dict
            The document, JSON-native (see :mod:`hydrolog.routing.schematic`).

        Raises
        ------
        InvalidParameterError
            With ``details.reason`` ``result_mismatch`` (the result is of another
            network), ``unknown_node`` or ``main_stem_not_a_path`` (``main_stem`` names
            a node that is not in the network, or nodes that are not on one path to the
            outlet; ``details.node_id``).

        Warns
        -----
        PositionsIgnored
            When some nodes have a position and another has none (``reason``
            ``partial``) or two nodes share a cell (``shared_cell``); ``node_id`` names
            the first node at fault in the order of evaluation, and the layout is
            computed.
        """
        from hydrolog.routing.schematic import network_schematic

        return network_schematic(self, result, main_stem=main_stem)

    @property
    def nodes(self) -> tuple[Node, ...]:
        """Tuple of Node: the nodes in the order of evaluation."""
        return tuple(self._nodes.values())

    def node(self, node_id: str) -> Node:
        """Return the node called ``node_id``.

        Parameters
        ----------
        node_id : str
            The id of a node of the network.

        Returns
        -------
        Node
            The node.

        Raises
        ------
        KeyError
            If the network has no such node.
        """
        return self._nodes[node_id]

    def _check_time_axes(self) -> float:
        """Check that the sources share one time axis and return its step [min].

        The step is the one that was given to the network, else that of the first source
        that has one, else :data:`DEFAULT_TIMESTEP_MIN`. A source that has a step must
        agree with it, and every source must start at the same time.
        """
        sources = [
            (node, axis)
            for node in self._nodes.values()
            if (axis := node.axis(self.rainfall)) is not None
        ]
        step = self.given_timestep_min
        keeper: Node | None = None
        if step is None:
            for node, axis in sources:
                if axis.timestep_min is not None:
                    step, keeper = axis.timestep_min, node
                    break
        if step is None:
            step = DEFAULT_TIMESTEP_MIN
        if not sources:
            return step
        first, first_axis = sources[0]
        for other, axis in sources:
            found = axis.timestep_min
            if (
                found is not None
                and other is not keeper
                and abs(found - step) > STEP_TOLERANCE * step
            ):
                if keeper is None:
                    raise InvalidParameterError(
                        f"Node {other.id!r} has a time step of {found:g} min, not the "
                        f"{step:g} min of the network",
                        details={
                            "reason": "timestep_mismatch",
                            "nodes": [other.id],
                            "timesteps_min": [step, found],
                        },
                        hint="Give the network the time step of its sources, or none; "
                        "nothing is resampled.",
                    )
                raise InvalidParameterError(
                    f"Nodes {keeper.id!r} and {other.id!r} have different time steps "
                    f"({step:g} and {found:g} min)",
                    details={
                        "reason": "timestep_mismatch",
                        "nodes": [keeper.id, other.id],
                        "timesteps_min": [step, found],
                    },
                    hint="Give every source hydrograph the same time step; nothing is "
                    "resampled.",
                )
            start, begun = first_axis.start_min, axis.start_min
            if other is not first and abs(begun - start) > STEP_TOLERANCE * step:
                raise InvalidParameterError(
                    f"Nodes {first.id!r} and {other.id!r} start at different times "
                    f"({start:g} and {begun:g} min)",
                    details={
                        "reason": "start_mismatch",
                        "nodes": [first.id, other.id],
                        "starts_min": [start, begun],
                    },
                    hint="Give every source hydrograph the same first time.",
                )
        return step

    def route(self) -> NetworkResult:
        """Route the sources down the network.

        Returns
        -------
        NetworkResult
            The hydrograph that leaves every node, the run of every reach and the
            figures and parameters of every node.

        Raises
        ------
        InvalidParameterError
            From a reach (an initial outflow outside a table, a step that no division
            keeps stable...), with ``details.node_id`` and the message naming the node.
        CalculationError
            From a reach (a flood beyond a table...), with ``details.node_id``.
        """
        context = Context(self.timestep_min, self.rainfall)
        hydrographs: dict[str, Hydrograph] = {}
        runs: dict[str, RoutingResult] = {}
        rainfall: dict[str, HyetographResult] = {}
        summaries: dict[str, NodeSummary] = {}
        for node in self._nodes.values():
            inflows = [hydrographs[up.id] for up in node.inflows]
            try:
                output = node.evaluate(inflows, context)
            except (InvalidParameterError, CalculationError) as exc:
                raise type(exc)(
                    f"Node {node.id!r}: {exc}",
                    details={**exc.details, "node_id": node.id},
                    hint=exc.hint,
                ) from exc
            hydrograph = output.hydrograph
            hydrographs[node.id] = hydrograph
            if output.run is not None:
                runs[node.id] = output.run
            if output.rainfall is not None:
                rainfall[node.id] = output.rainfall
            summaries[node.id] = NodeSummary(
                id=node.id,
                type=node.kind,
                inflows=node.upstream,
                peak_m3s=hydrograph.peak_discharge_m3s,
                time_to_peak_min=hydrograph.time_to_peak_min,
                volume_m3=hydrograph.volume_m3,
                parameters=node.describe(output),
                notices=list(output.notices),
            )
        return NetworkResult(
            name=self.name,
            order=self.order,
            outlet=self.outlet,
            timestep_min=self.timestep_min,
            hydrographs=hydrographs,
            runs=runs,
            rainfall=rainfall,
            nodes=summaries,
        )


SPECS: Final[tuple[FormulaSpec, ...]] = ()
"""The routing formulas are declared in :mod:`hydrolog.routing.formulas`."""

TIER_B: Final = (
    TierBSpec(
        name="junction_sum",
        function="hydrolog.routing.network._sum",
        definition="the hydrograph of a junction: the sum of its inflows ordinate by "
        "ordinate on the longest of their axes, a shorter one held at its last value",
        convention="one time step and one start for every source of a network, no "
        "resampling; a hydrograph that ends above zero (a truncated outflow, the "
        "direct runoff of Nash's or Clark's unit hydrograph, a given series with a "
        "base flow) adds volume when it is held, which the notice junction_tail_held "
        "gives in m3 and in percent of the volume of the inflows above 0.1 % of it",
        source=Source(
            citation="Hydrolog's computation paths, section 3.9.7, and ADR-0008",
            locator="docs/COMPUTATION_PATHS.md, Time axes: a junction holds a shorter "
            "hydrograph at its last value; one step, nothing resampled",
        ),
    ),
)
"""The convention of a junction of the routing network (CMP-2.2)."""
