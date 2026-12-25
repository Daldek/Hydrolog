"""Hydrolog: hydrological calculations as a Python library, a CLI and an MCP server.

The public API is exactly :data:`__all__` (AGI-7.1): the error classes, the error
registry, the five functions that drive any command of the catalog (AGI-2.1) --
:func:`list_commands`, :func:`command_schema`, :func:`validate_command`,
:func:`check_command` and :func:`run_command` --, the two that write and read its
command lines, :func:`format_command` and :func:`parse_command`, and the library: the
calculation classes and functions a program computes with (``SCSCN``,
``HydrographGenerator``, ``NashIUH``, the hyetographs, ``get_cn``,
``equal_area_slope``...), the formula specs it records (``FormulaSpec``,
``EQUAL_AREA_SLOPE`` and the modules of specs ``scs_cn``, ``hyetograph``,
``concentration``...), the shared tables ``cover_cn`` and ``texture`` with their
versions, the reader of a network document ``read_network``, the
operations an application calls in its own process (``hydrograph_generate``,
``route_network``, ``route_schematic``, ``uh_nash``) and the registry of notices
``NOTICES``. Each library name is the object of its subpackage
(``hydrolog.SCSCN is hydrolog.runoff.SCSCN``). One module is public beside the top
level: :mod:`hydrolog.testing`, the builders for the tests of Hydrolog's consumers.
The operation of each command is in :mod:`hydrolog.operations`.
The functions are those of Hydrolog's :class:`~szkarpawa.Tool`
(:data:`hydrolog.tool.TOOL`), the declaration from which Szkarpawa, the framework of
the Nogat computation tools, makes every interface.

Importing the package reads no files, uses no network and imports no numerical
library: the functions import the catalog when they are first called, and a library
name imports its module when it is first used.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any

from hydrolog.exceptions import (
    ERROR_CODES,
    CalculationError,
    ConflictError,
    ForbiddenPathError,
    HydrologError,
    InputDataError,
    InvalidParameterError,
    MissingDependencyError,
    NotFoundError,
    OutputError,
)

if TYPE_CHECKING:
    from szkarpawa import CommandResult, Document, ParsedCommand

    from hydrolog.catalog import NOTICES
    from hydrolog.morphometry import WatershedParameters, equal_area_slope
    from hydrolog.morphometry.profile import EQUAL_AREA_SLOPE
    from hydrolog.nogat_formulas import FormulaSpec
    from hydrolog.operations import (
        hydrograph_generate,
        route_network,
        route_schematic,
        uh_nash,
    )
    from hydrolog.precipitation import (
        BetaHyetograph,
        BlockHyetograph,
        EulerIIHyetograph,
        Hyetograph,
        HyetographResult,
        Station,
        hyetograph,
        interpolation,
        inverse_distance_weighting,
        thiessen_polygons,
    )
    from hydrolog.routing.document import read_network
    from hydrolog.runoff import (
        AMC,
        SCSCN,
        HydrographGenerator,
        HydrologicCondition,
        LandCover,
        NashIUH,
        SCSUnitHydrograph,
        calculate_weighted_cn,
        cn_lookup,
        convolution,
        cover_cn,
        cover_curve_number,
        get_cn,
        nash_iuh,
        scs_cn,
        snyder_uh,
        unit_hydrograph,
    )
    from hydrolog.soil import texture
    from hydrolog.time import concentration

# The library (AGI-7.1): each name and the module it is imported from when first used.
_LIBRARY: dict[str, str] = {
    "AMC": "hydrolog.runoff",
    "BetaHyetograph": "hydrolog.precipitation",
    "BlockHyetograph": "hydrolog.precipitation",
    "EQUAL_AREA_SLOPE": "hydrolog.morphometry.profile",
    "EulerIIHyetograph": "hydrolog.precipitation",
    "FormulaSpec": "hydrolog.nogat_formulas",
    "HydrographGenerator": "hydrolog.runoff",
    "HydrologicCondition": "hydrolog.runoff",
    "Hyetograph": "hydrolog.precipitation",
    "HyetographResult": "hydrolog.precipitation",
    "LandCover": "hydrolog.runoff",
    "NOTICES": "hydrolog.catalog",
    "NashIUH": "hydrolog.runoff",
    "SCSCN": "hydrolog.runoff",
    "SCSUnitHydrograph": "hydrolog.runoff",
    "Station": "hydrolog.precipitation",
    "WatershedParameters": "hydrolog.morphometry",
    "calculate_weighted_cn": "hydrolog.runoff",
    "cover_curve_number": "hydrolog.runoff",
    "equal_area_slope": "hydrolog.morphometry",
    "get_cn": "hydrolog.runoff",
    "hydrograph_generate": "hydrolog.operations",
    "inverse_distance_weighting": "hydrolog.precipitation",
    "read_network": "hydrolog.routing.document",
    "route_network": "hydrolog.operations",
    "route_schematic": "hydrolog.operations",
    "thiessen_polygons": "hydrolog.precipitation",
    "uh_nash": "hydrolog.operations",
}

# The modules of formula specs (CMP-2.8): each name is the module itself.
_SPEC_MODULES: dict[str, str] = {
    "cn_lookup": "hydrolog.runoff.cn_lookup",
    "concentration": "hydrolog.time.concentration",
    "convolution": "hydrolog.runoff.convolution",
    "cover_cn": "hydrolog.runoff.cover_cn",
    "hyetograph": "hydrolog.precipitation.hyetograph",
    "interpolation": "hydrolog.precipitation.interpolation",
    "nash_iuh": "hydrolog.runoff.nash_iuh",
    "scs_cn": "hydrolog.runoff.scs_cn",
    "snyder_uh": "hydrolog.runoff.snyder_uh",
    "texture": "hydrolog.soil.texture",
    "unit_hydrograph": "hydrolog.runoff.unit_hydrograph",
}

__version__ = "0.19.0.dev0"
__author__ = "Piotr de Bever"
__all__ = [
    "AMC",
    "EQUAL_AREA_SLOPE",
    "ERROR_CODES",
    "NOTICES",
    "SCSCN",
    "BetaHyetograph",
    "BlockHyetograph",
    "CalculationError",
    "ConflictError",
    "EulerIIHyetograph",
    "ForbiddenPathError",
    "FormulaSpec",
    "HydrographGenerator",
    "HydrologError",
    "HydrologicCondition",
    "Hyetograph",
    "HyetographResult",
    "InputDataError",
    "InvalidParameterError",
    "LandCover",
    "MissingDependencyError",
    "NashIUH",
    "NotFoundError",
    "OutputError",
    "SCSUnitHydrograph",
    "Station",
    "WatershedParameters",
    "__version__",
    "calculate_weighted_cn",
    "check_command",
    "cn_lookup",
    "command_schema",
    "concentration",
    "convolution",
    "cover_cn",
    "cover_curve_number",
    "equal_area_slope",
    "format_command",
    "get_cn",
    "hydrograph_generate",
    "hyetograph",
    "interpolation",
    "inverse_distance_weighting",
    "list_commands",
    "nash_iuh",
    "parse_command",
    "read_network",
    "route_network",
    "route_schematic",
    "run_command",
    "scs_cn",
    "snyder_uh",
    "texture",
    "thiessen_polygons",
    "uh_nash",
    "unit_hydrograph",
    "validate_command",
]


def __getattr__(name: str) -> Any:
    """Import a name of the library from its module when it is first used."""
    import importlib

    if name in _SPEC_MODULES:
        value = importlib.import_module(_SPEC_MODULES[name])
    elif name in _LIBRARY:
        value = getattr(importlib.import_module(_LIBRARY[name]), name)
    else:
        raise AttributeError(f"module 'hydrolog' has no attribute {name!r}")
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """List the public names, the library's among them."""
    return sorted(set(globals()) | set(__all__))


def list_commands(*, limit: int | None = None, cursor: str | None = None) -> Document:
    """List the commands of the catalog.

    Parameters
    ----------
    limit : int, optional
        Commands per page; ``None`` lists all of them.
    cursor : str, optional
        ``page.next_cursor`` of the previous page.

    Returns
    -------
    Document
        The ``hydrolog-command-list/1`` document (``to_dict()``, ``to_json()``).

    Raises
    ------
    InvalidParameterError
        If ``limit`` or ``cursor`` is invalid.

    Examples
    --------
    >>> import hydrolog
    >>> hydrolog.list_commands().to_dict()["schema"]
    'hydrolog-command-list/1'
    """
    from hydrolog.tool import TOOL

    return TOOL.list_commands(limit=limit, cursor=cursor)


def command_schema(command: str, /) -> Document:
    """Describe one command: options, result, effects, rules, examples and errors.

    Parameters
    ----------
    command : str
        Command name (``"tc kirpich"``) or ``operation_id`` (``"hydrolog_tc_kirpich"``).

    Returns
    -------
    Document
        The ``hydrolog-commands/1`` document holding that command.

    Raises
    ------
    NotFoundError
        If the command does not exist; ``details.suggestions`` lists similar names.

    Examples
    --------
    >>> import hydrolog
    >>> hydrolog.command_schema("tc kirpich").to_dict()["commands"][0]["name"]
    'tc kirpich'
    """
    from hydrolog.tool import TOOL

    return TOOL.command_schema(command)


def validate_command(command: str, /, **options: Any) -> dict[str, Any]:
    """Validate the options of a command and fill in the defaults, without effects.

    Parameters
    ----------
    command : str
        Command name or ``operation_id``.
    **options
        The options of the command, named as in its catalog entry.

    Returns
    -------
    dict
        The normalized options with the defaults applied.

    Raises
    ------
    NotFoundError
        If the command does not exist.
    InvalidParameterError
        If an option is unknown, missing, of the wrong type or out of range
        (``details.option`` and ``details.reason`` say which).

    Examples
    --------
    >>> import hydrolog
    >>> hydrolog.validate_command("cn lookup", hsg="B", land_cover="forest")["hsg"]
    'B'
    """
    from hydrolog.tool import TOOL

    return TOOL.validate_command(command, options)


def check_command(command: str, /, **options: Any) -> CommandResult:
    """Plan a writing command without effects (the plan of ``--check``).

    Parameters
    ----------
    command : str
        Command name or ``operation_id`` of a command that writes a file.
    **options
        The options of the command.

    Returns
    -------
    CommandResult
        The result envelope with ``check`` true; ``result`` lists each target file
        with its action (``write``, ``replace`` or ``conflict``).

    Raises
    ------
    InvalidParameterError
        If the command is read-only (it has no plan) or the options are invalid.
    """
    from hydrolog.tool import TOOL

    return TOOL.check_command(command, options)


def run_command(command: str, /, **options: Any) -> CommandResult:
    """Run a command of the catalog and return its result envelope.

    Parameters
    ----------
    command : str
        Command name or ``operation_id``.
    **options
        The options of the command, named as in its catalog entry.

    Returns
    -------
    CommandResult
        The ``hydrolog-result/1`` envelope (``to_dict()``, ``to_json()``).

    Raises
    ------
    HydrologError
        The error of the command, with ``code``, ``details`` and ``hint``.

    Examples
    --------
    >>> import hydrolog
    >>> envelope = hydrolog.run_command("cn lookup", hsg="B", land_cover="forest")
    >>> envelope.to_dict()["status"]
    'ok'
    """
    from hydrolog.tool import TOOL

    return TOOL.run_command(command, options)


def format_command(
    command: str,
    options: Mapping[str, Any] | None = None,
    run: Mapping[str, Any] | None = None,
) -> str:
    """Write the canonical command line of a call (AGI-2.1).

    Parameters
    ----------
    command : str
        Command name (``"tc kirpich"``) or ``operation_id``.
    options : Mapping[str, Any], optional
        The options of the call, named as in the catalog entry (JSON-native values;
        ``None`` is "not given").
    run : Mapping[str, Any], optional
        Run flags: ``json``, ``verbose``, ``quiet`` (booleans) and ``lang``
        (``"pl"`` or ``"en"``).

    Returns
    -------
    str
        The line, the form of every example call of the catalog.

    Raises
    ------
    NotFoundError
        If the command does not exist.
    InvalidParameterError
        If an option or a run flag is unknown or a value does not have its type
        (``details.option`` and ``details.reason``); bounds, required options and
        ``one_of`` groups are left to the run.

    Examples
    --------
    >>> import hydrolog
    >>> hydrolog.format_command("cn lookup", {"hsg": "B", "land_cover": "forest"})
    'hydrolog cn lookup --hsg B --land-cover forest'
    """
    from hydrolog.tool import TOOL

    return TOOL.format_command(command, options, run=run)


def parse_command(line: str | Sequence[str]) -> ParsedCommand:
    """Read a command line into its call, as the ``hydrolog`` command line reads it.

    Parameters
    ----------
    line : str or sequence of str
        The line, with or without the leading ``hydrolog``; a text is split like a
        POSIX shell line.

    Returns
    -------
    ParsedCommand
        ``(command, options, run)``: the catalog name, the options (JSON-native, not
        validated) and the run flags; :func:`format_command` writes the line back.

    Raises
    ------
    NotFoundError
        If the line names a group or a command that does not exist.
    InvalidParameterError
        If the line cannot be read (``details.reason`` ``usage``, ``wrong_type``...).

    Examples
    --------
    >>> import hydrolog
    >>> hydrolog.parse_command("hydrolog cn lookup --hsg B --land-cover forest").options
    {'hsg': 'B', 'land_cover': 'forest'}
    """
    from hydrolog.tool import TOOL

    return TOOL.parse_command(line)
