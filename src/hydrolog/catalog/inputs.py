"""Inputs from files or inline JSON: series, hydrographs, watersheds, stations.

Long data must not be pasted by agents, so every operation that takes a series, a set
of stations or a watershed accepts either inline values or a file. This module turns
both into the objects the library works with:

* :func:`load_series` -- ``values`` with ``dates`` or ``years`` inline *or*
  ``input_file`` + ``value_column`` (+ ``date_column`` or ``year_column``) ->
  :class:`Series` (NumPy arrays; dates as ``datetime64[D]``, years as integers);
* :func:`load_watershed` -- an inline ``watershed`` object *or* a ``watershed_file``
  (``WatershedParameters`` JSON) -> :class:`~hydrolog.morphometry.WatershedParameters`;
* :func:`load_stations` -- inline records *or* a ``gauges_file`` (columns ``name``,
  ``x``, ``y``, ``precipitation_mm``, optional ``elevation_m``) -> list of
  :class:`~hydrolog.precipitation.Station`;
* :func:`load_hydrograph` -- inline ``times_min`` + ``discharge_m3_per_s`` *or* an
  ``input_file`` with a ``time_column`` and a ``value_column`` (defaults ``time_min``
  and ``discharge_m3_per_s``) -> :class:`~hydrolog.routing.Hydrograph`, the regular-step
  table that the ``route`` commands take;
* :func:`load_rating` -- inline ``storage_m3`` + ``outflow_m3_per_s`` (+ ``stage_m``)
  *or* a ``rating_file`` -> :class:`Rating`, the storage-outflow table of ``route
  level-pool``;
* :func:`table_hydrograph` -- one column of a table that is already read as a
  hydrograph, for a file that holds several (``route network``: a column per source);
* :func:`load_depth_duration` -- an inline ``depth_duration_mm`` object *or* a
  ``depth_duration_file`` (columns ``duration_min`` and ``depth_mm``, or JSON) -> the
  depth-duration curve of an Euler II storm;
* :func:`read_json` -- a JSON document of a file (the network of ``route network``);
* :func:`load_half_years` -- IMGW-PIB's half-year characteristics of one variable from
  Obserwator's export of ``pl.imgw.hydro_semiannual`` *or* its records inline
  (``half_years``) -> :class:`~hydrolog.statistics.HalfYearValues`;
* :func:`parse_dates` -- a list of inline ISO dates, not necessarily increasing;
* :func:`read_table` / :func:`load_records` -- the generic file reader behind them,
  for operations that need other columns (rating curve pairs, network segments...).

Files
-----
CSV (comma or semicolon, detected from the header; UTF-8 with or without BOM; a header
row; quoted fields; CRLF or LF; rows without any content are skipped) and JSON. The CSV
written by Obserwator ``export_series``
(``date,year,Q [m3/s],Q_flag,...,attribution,terms_notice``; 3.0.x and older put
``attribution_source,attribution_processed`` before them) loads without preprocessing.
JSON may be a list of records, an object of equal-length columns, or a plain list of
numbers (one column called ``values``); a missing JSON value is ``null`` (``NaN`` is
not JSON and is rejected). Obserwator's JSON export (``obserwator-series-export/1``) is
read as its CSV: the same columns, each variable with its unit in brackets.

A station's series ``hydrolog-series/1`` (ADR-0020), alone or as the payload of
Archiwista's hand-off ``nogat-handoff/1``, is read as two columns (ADR-0068): ``date``
(``step`` ``day``) or ``year`` (``step`` ``year``) and its ``variable`` (``Q``), its
``null`` values missing. A series takes these columns when its column options are left
out, so daily values keep their dates and annual values their years; a hand-off's
``attribution`` and ``terms_notice`` are its lines. A hand-off with another payload is
refused (``details.reason`` ``handoff_payload``), and so are annual values where a
command needs dates (``annual_series``). A series may name its ``provider``,
``station_code`` (or ``station``), ``dataset`` and ``interval`` (Nogat DAT); a field the
reader does not know is passed over.

Attribution
-----------
The lines the data providers' terms require travel with the data (Nogat DEV-20.5,
DEV-20.6): the CSV columns ``attribution`` and ``terms_notice`` (one line per cell from
the first data row down, a cell may hold several lines) and the columns
``attribution_source`` and ``attribution_processed`` of the files of Obserwator 3.0.x
and older (3.1.0 no longer writes them, Nogat ECO-082) are not data: :func:`read_table`
leaves them out of the table, keeps their lines in :attr:`Table.attribution` and cites
them for the run (:func:`hydrolog._attribution.cite`). The fields ``attribution`` and
``terms_notice`` of a JSON object (a table of columns, a network, a watershed) are cited
the same way.

Numbers are read from ``12.5`` or ``12,5`` (decimal comma); an empty cell, ``NaN``,
``NA``, ``N/A``, ``null`` and ``none`` are missing values (``NaN``). A column name is
matched exactly or, when unique, by its name without the ``[unit]`` suffix (``Q``
finds ``Q [m3/s]``). A default column whose unit suffix changed is found by its present
name (``discharge_m3_per_s``) or by the old one (``discharge_m3s``), with its unit or
without it (``discharge_m3_per_s [m3/s]``). A column of a file that has decimal points
and a cell such as ``1,234`` holds separators of thousands and is refused
(``thousands_separator``), and so is one with decimal commas and ``1.234``
(:meth:`Table.refuse_thousands`). Dates are ISO
``YYYY-MM-DD`` (a midnight time part is ignored) and must be strictly increasing in a
series; so must the years of annual values without dates, whole numbers.

Units
-----
The ``[unit]`` suffix declares the unit of a column (``Q [m3/s]``,
``spring_yield [l/s]``), a unit of Nogat's table in parentheses too (``Q (l/s)``), and
the ``unit`` of a ``hydrolog-series/1`` that of its variable (:meth:`Table.unit_of`). A
command that computes in a unit of its own reads it (:func:`load_series` ``unit``,
:meth:`Table.numbers_in`): the values are converted
by Nogat's units table (:func:`to_unit`; ``l/s`` to m3/s, ``cm`` to mm), refused when
the unit is not one of the same quantity (``details.reason`` ``unit_mismatch``), and
taken as the command's unit when the column declares none (:attr:`Series.unit_assumed`,
the warning ``unit_assumed`` of :func:`unit_assumed_notice`). Without a unit to
compute in, a series keeps its values and the unit its input declares
(:attr:`Series.unit`), but a unit of another quantity than its variable is refused
(``H [cm]`` read as a discharge; :func:`refuse_other_quantity`).

Errors
------
A missing file is :class:`~hydrolog.exceptions.NotFoundError`; an unreadable or
malformed file (encoding, syntax, missing column, bad number or date) is
:class:`~hydrolog.exceptions.InputDataError` with ``details`` ``path`` and ``reason``
(and ``column``, ``row`` -- the 1-based data row -- ``value``, ``available`` where they
apply). A wrong combination of inline arguments is
:class:`~hydrolog.exceptions.InvalidParameterError` with ``details.option``.
"""

from __future__ import annotations

import csv
import datetime as dt
import functools
import io
import json
import math
import numbers
import os
import re
from collections.abc import Mapping, Sequence
from dataclasses import MISSING, dataclass, fields, replace
from pathlib import Path
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    Final,
    Literal,
    NamedTuple,
    NoReturn,
    get_args,
    get_type_hints,
)

import numpy as np
from numpy.typing import ArrayLike, NDArray
from szkarpawa import (
    Notice,
    UnknownField,
    cite,
    describe_input,
    notify,
    read_field,
    unknown_fields,
)
from szkarpawa.nogat_formulas import UNITS, Unit, convert

from hydrolog._attribution import (
    CSV_COLUMNS,
    Attribution,
    lines_of_columns,
    lines_of_document,
)
from hydrolog._field_names import present_names
from hydrolog._warnings import UnitNotRead
from hydrolog.catalog.notices import notice
from hydrolog.exceptions import InputDataError, InvalidParameterError, NotFoundError
from hydrolog.morphometry.watershed_params import WatershedParameters
from hydrolog.precipitation.interpolation import Station
from hydrolog.routing._checks import one_complete_group
from hydrolog.routing.hydrograph import Hydrograph, check_table
from hydrolog.routing.level_pool import check_rating, rating_arrays

if TYPE_CHECKING:
    from hydrolog.statistics.characteristic import HalfYearValues

__all__ = [
    "DEPTH_COLUMN",
    "DISCHARGE_COLUMN",
    "DURATION_COLUMN",
    "GAP_CODES",
    "TIME_COLUMN",
    "GapCode",
    "Rating",
    "Series",
    "SeriesColumns",
    "Table",
    "load_depth_duration",
    "load_half_years",
    "load_hydrograph",
    "load_rating",
    "load_records",
    "load_series",
    "load_stations",
    "load_watershed",
    "parse_dates",
    "read_json",
    "read_table",
    "refuse_other_quantity",
    "refuse_gaps",
    "table_hydrograph",
    "to_unit",
    "unit_assumed_notice",
]

_NUMBER = re.compile(r"[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?")
_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})(?:[T ]00:00(?::00(?:\.0+)?)?)?")
_UNIT_SUFFIX = re.compile(r"\s*\[[^\]]*\]\s*$")
_DECLARED_UNIT = re.compile(r"\[([^\]]*)\]\s*$")
_IN_PARENTHESES = re.compile(r"\(([^()]*)\)\s*$")
_THOUSANDS: Final = tuple(
    re.compile(rf"[+-]?[1-9]\d{{0,2}}[{mark}]\d{{3}}") for mark in ",."
)
"""A number whose mark may part its thousands (``1,234``, ``1.234``)."""
_TIME_COLUMNS: Final = frozenset({"time_min", "time", "date", "datetime"})
"""The names, without the unit, of a column that gives the time of a file's rows."""
_MISSING_TOKENS = frozenset({"", "nan", "na", "n/a", "null", "none"})
_MAX_LISTED = 20
_SHOWN_CHARS = 60


@dataclass(frozen=True)
class _Source:
    """Where a value came from; decides the error class of a failure.

    A file gives :class:`InputDataError` (``details.path``); an inline option gives
    :class:`InvalidParameterError` (``details.option``).
    """

    path: Path | None = None
    option: str | None = None

    def fail(
        self, message: str, *, reason: str, hint: str | None = None, **details: object
    ) -> NoReturn:
        if self.path is not None:
            raise InputDataError(
                f"{self.path}: {message}",
                details={"path": str(self.path), "reason": reason, **details},
                hint=hint,
            )
        raise InvalidParameterError(
            f"Option {self.option!r}: {message}",
            details={"option": self.option, "reason": reason, **details},
            hint=hint,
        )


def _shown(value: object) -> str:
    text = str(value)
    return text if len(text) <= _SHOWN_CHARS else text[: _SHOWN_CHARS - 1] + "…"


def _listed(names: Sequence[str]) -> str:
    shown = ", ".join(names[:_MAX_LISTED])
    return shown + (", ..." if len(names) > _MAX_LISTED else "")


# --- units ----------------------------------------------------------------------------

_UNIT_SPELLINGS: Final[Mapping[str, str]] = MappingProxyType(
    {"m³/s": "m3/s", "L/s": "l/s", "m³": "m3", "dam³": "dam3", "hm³": "hm3"}
)
"""Other spellings of a unit in a header or a series document (UCUM writes ``L/s``)."""
_UNITS_BY_TEXT: Final[Mapping[str, Unit]] = MappingProxyType(
    {unit.text: unit for unit in UNITS.values()}
)
"""Nogat's units table by the texts of its units (``m3/s``, ``l/s``, ``mm``), which is
how Obserwator declares them (``Q [m3/s]``, ``spring_yield [l/s]``)."""
_UNIT_NAME_SUFFIXES: Final[Mapping[str, tuple[str, ...]]] = MappingProxyType(
    {"m3/s": ("_m3_per_s", "_m3s"), "mm": ("_mm",)}
)
"""The ends of a column name that state the unit a command computes in (Nogat DEV-8.2:
``discharge_m3_per_s``, ``precipitation_mm``; ``discharge_m3s`` as Hydrolog wrote
it)."""


def _unit(text: str) -> Unit | None:
    """Return the unit of a text, by its text or its key in Nogat's units table."""
    return _UNITS_BY_TEXT.get(_UNIT_SPELLINGS.get(text, text)) or UNITS.get(text)


def _unit_of_name(column: str, unit: str) -> str | None:
    """Return the unit that the end of a column's name states (Nogat DEV-8.2).

    ``discharge_l_per_s`` is in l/s and ``time_h`` in h. The end of a name counts when
    it is a unit of the quantity of ``unit``, or a rate (``rain_mm_per_h``), which no
    name has by chance. A single letter counts for a time alone, and ``_in`` never:
    ``P_m`` and ``T_in`` may be a mean and an inlet.
    """
    name = column.strip().lower()
    if name.endswith(_UNIT_NAME_SUFFIXES.get(unit, ())):
        return unit
    target = _unit(unit)
    quantity = None if target is None else target.quantity
    ends = {
        item.suffix: item
        for item in UNITS.values()
        if item.suffix is not None
        and name.endswith(f"_{item.suffix}")
        and (len(item.suffix) > 1 or quantity == "time")
    }
    if not ends:
        return None
    end = max(ends, key=len)
    if ends[end].quantity != quantity and "_per_" not in end:
        return None
    return ends[end].text


def to_unit(
    values: NDArray[np.float64],
    declared: str,
    unit: str,
    *,
    option: str,
    path: Path | None = None,
    column: str | None = None,
) -> NDArray[np.float64]:
    """Return values in the unit a command computes in, from the unit they declare.

    Both units are read by Nogat's units table (:data:`szkarpawa.nogat_formulas.UNITS`:
    ``m3/s``, ``l/s``, ``mm``, ``cm``, ``m``...) and the values are converted exactly,
    correctly rounded (:func:`szkarpawa.nogat_formulas.convert`: 1 l/s is 0.001 m3/s).
    Values that declare ``unit`` itself, or another text of it, are returned as they
    are.

    Parameters
    ----------
    values : numpy.ndarray
        The values, ``NaN`` where missing.
    declared : str
        The unit the input declares (``"l/s"`` of a column ``spring_yield [l/s]``).
    unit : str
        The unit the command computes in (``"m3/s"``).
    option : str
        The option that gave the values, for the error.
    path : pathlib.Path, optional
        The file the values come from, with their ``column``.
    column : str, optional
        The column of ``path``.

    Returns
    -------
    numpy.ndarray
        The values in ``unit``.

    Raises
    ------
    InvalidParameterError
        ``details.reason`` ``unit_mismatch`` (``unit``, the declared one, and
        ``expected``) if ``declared`` is not a unit of the table or measures another
        quantity than ``unit``.
    """
    if declared == unit:
        return values
    source, target = _unit(declared), _unit(unit)
    if target is None:
        raise ValueError(f"{unit!r} is not a unit of Nogat's units table")
    quantity = target.quantity
    if source is None or source.quantity != quantity:
        where = (
            f"Option {option!r}: the values are"
            if path is None
            else f"{path}: the column {column!r} is"
        )
        located: dict[str, object] = (
            {} if path is None else {"path": str(path), "column": column}
        )
        texts = [item.text for item in UNITS.values() if item.quantity == quantity]
        raise InvalidParameterError(
            f"{where} in {declared}, not in a unit of {quantity}; the command needs "
            f"{unit}",
            details={
                "option": option,
                "reason": "unit_mismatch",
                "unit": declared,
                "expected": unit,
                **located,
            },
            hint=(
                f"Give values in {unit} or in a unit that converts to it "
                f"({', '.join(texts)}); {declared} does not."
            ),
        )
    if source is target:
        return values
    return convert(values, source.name, target.name)


_VARIABLE_UNITS: Final[Mapping[str, str]] = MappingProxyType(
    {"Q": "m3/s", "H": "cm", "T": "degC"}
)
"""A unit of the quantity of each variable."""


def refuse_other_quantity(
    declared: str | None,
    variable: HydroVariable,
    *,
    option: str,
    path: Path | None = None,
    column: str | None = None,
) -> None:
    """Refuse values whose declared unit measures another quantity than the variable.

    For a series that keeps its own unit: ``H [cm]`` is no discharge. A text that is no
    unit of Nogat's table (``m a.s.l.``) says nothing.

    Raises
    ------
    InvalidParameterError
        ``details.reason`` ``unit_mismatch``, as :func:`to_unit`.
    """
    if declared is not None and _unit(declared) is not None:
        to_unit(
            np.empty(0),
            declared,
            _VARIABLE_UNITS[variable],
            option=option,
            path=path,
            column=column,
        )


def unit_assumed_notice(unit: str, column: str | None) -> Notice:
    """Return the warning ``unit_assumed``: values without a unit taken as ``unit``.

    Parameters
    ----------
    unit : str
        The unit the command computes in, which the values were taken to be in.
    column : str or None
        The column of the file that declares no unit; ``None`` for inline values.
    """
    return notice("unit_assumed", unit=unit, column=column)


# --- values that are no measurement ---------------------------------------------------

HydroVariable = Literal["Q", "H", "T"]
"""A discharge, a stage or a water temperature."""


class GapCode(NamedTuple):
    """A number a provider writes in its files where it has no value.

    Attributes
    ----------
    value : float
        The number, as the provider's files print it.
    variables : tuple of str
        The variables it stands for: ``"Q"``, ``"H"``, ``"T"``.
    unit : str or None
        The unit of the provider's file. In a column that declares another unit the
        number may be a measurement (9999 mm is a stage), so it is no code there;
        ``None``: a code in every unit.
    provider : str
        Whose code it is.
    source : str
        The provider's document that says so.
    """

    value: float
    variables: tuple[str, ...]
    unit: str | None
    provider: str
    source: str


_IMGW_FORMATS: Final = (
    "https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/dane_hydrologiczne/"
)
GAP_CODES: Final[tuple[GapCode, ...]] = (
    # dobowe: "Przepływ 99999.999 albo NULL oznacza, że przepływ w tym dniu nie był
    # opracowywany"; polroczne_i_roczne: "Wartość stanu wody/przepływu/temperatury wody
    # równa 99999.999 albo NULL oznacza przerwy w obserwacjach"
    GapCode(
        99999.999,
        ("Q", "H", "T"),
        None,
        "IMGW-PIB",
        f"{_IMGW_FORMATS}polroczne_i_roczne/POLR_publiczne_format.txt",
    ),
    # "Stan wody 9999 albo NULL oznacza brak danych w bazie"
    GapCode(
        9999.0,
        ("H",),
        "cm",
        "IMGW-PIB",
        f"{_IMGW_FORMATS}dobowe/CODZ_publiczne_format.txt",
    ),
    # "Temperatura 99.9 albo NULL oznacza brak danych w bazie"
    GapCode(
        99.9,
        ("T",),
        "degC",
        "IMGW-PIB",
        f"{_IMGW_FORMATS}dobowe/CODZ_publiczne_format.txt",
    ),
    # "the monthly column shows -999.000 because the statistical requirements for
    # calculation are not fulfilled"
    GapCode(-999.0, ("Q",), None, "GRDC", "https://grdc.bafg.de/help/faq"),
)
"""The codes of a gap that the commands refuse, from the providers' documentation.

The one list of Hydrolog (ADR-0085). A value is a code when it equals the number the
provider's files print, never when it is near it."""


def refuse_gaps(
    values: NDArray[np.float64],
    variable: HydroVariable,
    *,
    option: str,
    unit: str | None = None,
    path: Path | None = None,
    column: str | None = None,
    at: NDArray[Any] | None = None,
    at_name: str = "first_date",
) -> None:
    """Refuse the values of a variable that are no measurement of it.

    A code of a gap (:data:`GAP_CODES`) of the variable, and a negative discharge; a
    stage and a water temperature may be negative. A gap of a series is an empty cell,
    ``null`` or an absent date, which every command knows how to treat.

    Parameters
    ----------
    values : numpy.ndarray
        The values as their input gives them, before any conversion of the unit;
        ``NaN`` where missing.
    variable : {"Q", "H", "T"}
        What the values are.
    option : str
        The option that gave the values, for the error.
    unit : str, optional
        The unit the input declares.
    path : pathlib.Path, optional
        The file the values come from, with their ``column``.
    column : str, optional
        The column of ``path``.
    at : numpy.ndarray, optional
        The date (or time) of each value.
    at_name : str, optional
        The name of the first of them in the details, by default ``first_date``.

    Raises
    ------
    InvalidParameterError
        ``details.reason`` ``gap_code`` (with the ``provider`` and the ``source`` of
        the code) or ``outside_physical_range`` (``variable`` and ``range``); both
        with ``value``, the first one, ``count``, ``first_row`` (from 1) and, when
        dates are given, ``first_date``.
    """

    def refuse(
        found: NDArray[np.bool_],
        reason: str,
        what: str,
        hint: str,
        **details: object,
    ) -> NoReturn:
        rows = np.flatnonzero(found)
        first = int(rows[0])
        when = None if at is None else at[first]
        if isinstance(when, np.floating):
            when = float(when)
        elif when is not None:
            when = str(when)
        where = f"row {first + 1}" if when is None else str(when)
        origin = f"Option {option!r}" if path is None else f"{path}, column {column!r}"
        placed: dict[str, object] = {} if path is None else {"path": str(path)}
        if column is not None:
            placed["column"] = column
        if when is not None:
            placed[at_name] = when
        raise InvalidParameterError(
            f"{origin}: {rows.size} value(s) {what}, the first at {where}",
            details={
                "option": option,
                "reason": reason,
                "variable": variable,
                "value": float(values[first]),
                "count": int(rows.size),
                "first_row": first + 1,
                **placed,
                **details,
            },
            hint=hint,
        )

    for code in GAP_CODES:
        if variable not in code.variables or (
            unit is not None and code.unit is not None and unit != code.unit
        ):
            continue
        found = values == code.value
        if found.any():
            refuse(
                found,
                "gap_code",
                f"equal {code.value:.10g}, "
                f"{code.provider}'s code of a gap in {variable}",
                "Leave the cell empty (null inline) where there is no value.",
                provider=code.provider,
                source=code.source,
            )
    if variable == "Q" and (negative := values < 0.0).any():
        refuse(
            negative,
            "outside_physical_range",
            "of the discharge are negative",
            "A discharge is 0 or more: leave the cell empty (null inline) where there "
            "is no value.",
            range={
                "low": 0.0,
                "high": None,
                "low_inclusive": True,
                "high_inclusive": False,
            },
        )


# --- reading files --------------------------------------------------------------------


def _file_path(path: str | os.PathLike[str], option: str | None = None) -> Path:
    text = os.fspath(path)
    if not text.strip():
        raise InvalidParameterError(
            "The input file path must not be empty",
            details={"option": option or "input_file", "reason": "empty"},
        )
    return Path(text).expanduser()


def _read_text(path: Path) -> str:
    """Text of a file; UTF-8, a leading BOM is dropped."""
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as stream:
            return stream.read()
    except FileNotFoundError as exc:
        raise NotFoundError(
            f"Input file not found: {path}",
            details={"path": str(path), "reason": "path_missing"},
            hint="Check the path; a relative path is resolved against the working "
            "directory.",
        ) from exc
    except UnicodeDecodeError as exc:
        raise InputDataError(
            f"{path}: not valid UTF-8 text (byte {exc.start})",
            details={"path": str(path), "reason": "encoding", "position": exc.start},
            hint="Save the file as UTF-8 (with or without BOM).",
        ) from exc
    except OSError as exc:
        # Windows refuses to open a directory with PermissionError
        not_a_file = isinstance(exc, IsADirectoryError | NotADirectoryError)
        if not_a_file or os.path.isdir(path):
            raise InputDataError(
                f"{path} is not a file",
                details={"path": str(path), "reason": "not_a_file"},
            ) from exc
        raise InputDataError(
            f"{path} cannot be read: {exc.strerror or exc}",
            details={"path": str(path), "reason": "unreadable"},
        ) from exc


def _reject_constant(name: str) -> NoReturn:
    raise ValueError(f"{name} is not valid JSON; use null for a missing value")


def _parse_json(path: Path, text: str) -> Any:
    try:
        return json.loads(text, parse_constant=_reject_constant)
    except json.JSONDecodeError as exc:
        raise InputDataError(
            f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",
            details={
                "path": str(path),
                "reason": "invalid_json",
                "line": exc.lineno,
                "column": exc.colno,
            },
        ) from exc
    except ValueError as exc:
        raise InputDataError(
            f"{path}: {exc}", details={"path": str(path), "reason": "invalid_json"}
        ) from exc


def _is_json(path: Path, text: str) -> bool:
    suffix = path.suffix.lower()
    if suffix == ".json":
        return True
    if suffix == ".csv":
        return False
    return text.lstrip()[:1] in ("[", "{")


def _detect_delimiter(header: str) -> str:
    """``,`` or ``;``: the one that splits the header line into more fields."""
    best, best_count = ",", 1
    for candidate in (",", ";"):
        rows = list(csv.reader([header], delimiter=candidate, skipinitialspace=True))
        count = len(rows[0]) if rows else 0
        if count > best_count:
            best, best_count = candidate, count
    return best


@dataclass(frozen=True)
class Table:
    """Columns of a CSV or JSON file.

    Attributes
    ----------
    source : pathlib.Path
        The file the table was read from.
    columns : tuple of str
        Column names in file order (names with surrounding whitespace stripped), the
        attribution columns left out.
    data : dict
        Cells by column name: strings for CSV, JSON values for JSON files. All lists
        have the same length.
    attribution : Attribution
        The providers' lines of the file's attribution columns or fields.
    series : SeriesColumns or None
        The columns of a ``hydrolog-series/1`` document, which a series takes when
        its column options are left out; ``None`` for any other file.
    """

    source: Path
    columns: tuple[str, ...]
    data: dict[str, list[Any]]
    attribution: Attribution = Attribution()
    series: SeriesColumns | None = None

    @property
    def n_rows(self) -> int:
        """int: number of data rows."""
        return len(next(iter(self.data.values()), []))

    def resolve_column(self, name: str, *, option: str | None = None) -> str:
        """Find a column by name.

        The name matches a column exactly or, when exactly one column matches, as the
        column name without its ``[unit]`` suffix (``"Q"`` finds ``"Q [m3/s]"``).

        Parameters
        ----------
        name : str
            Requested column name.
        option : str, optional
            Name of the option that gave ``name`` (reported in ``details``).

        Returns
        -------
        str
            The name of the column as it appears in the file.

        Raises
        ------
        InputDataError
            If no column or several columns match; ``details.available`` lists the
            columns.
        """
        if name in self.data:
            return name
        wanted = name.strip()
        matches = [
            column
            for column in self.columns
            if column == wanted or _UNIT_SUFFIX.sub("", column) == wanted
        ]
        if len(matches) == 1:
            return matches[0]
        extra: dict[str, object] = {"column": name, "available": list(self.columns)}
        if option is not None:
            extra["option"] = option
        if matches:
            raise InputDataError(
                f"{self.source}: column {name!r} is ambiguous: {_listed(matches)}",
                details={
                    "path": str(self.source),
                    "reason": "ambiguous_column",
                    **extra,
                },
                hint="Use the full column name.",
            )
        raise InputDataError(
            f"{self.source}: no column {name!r}",
            details={"path": str(self.source), "reason": "missing_column", **extra},
            hint=f"Available columns: {_listed(self.columns)}.",
        )

    def given_name(self, name: str) -> str:
        """Return the name a renamed column has here: ``name``, else an old one.

        ``discharge_m3_per_s`` is ``discharge_m3s`` in a table that has that column
        alone, with a ``[unit]`` suffix or without one (Nogat DAT-1.2).
        """
        bare = {_UNIT_SUFFIX.sub("", column) for column in self.columns}
        if name in bare:
            return name
        for old, present in present_names().items():
            if present == name and old in bare:
                return old
        return name

    def numbers(self, name: str, *, option: str | None = None) -> NDArray[np.float64]:
        """Read a column as numbers.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str, optional
            Name of the option that gave ``name``.

        Returns
        -------
        numpy.ndarray
            ``float64`` values; ``NaN`` where the cell is empty or a missing-value
            token.

        Raises
        ------
        InputDataError
            If the column is missing or a cell is not a finite number
            (``details.row``, ``details.value``).
        """
        column = self.resolve_column(name, option=option)
        self.refuse_thousands(column)
        values = np.empty(self.n_rows, dtype=np.float64)
        for row, cell in enumerate(self.data[column]):
            try:
                values[row] = _to_float(cell)
            except ValueError:
                raise InputDataError(
                    f"{self.source}: row {row + 1}, column {column!r}: "
                    f"{_shown(cell)!r} is not a number",
                    details={
                        "path": str(self.source),
                        "reason": "bad_number",
                        "column": column,
                        "row": row + 1,
                        "value": _shown(cell),
                    },
                ) from None
        return values

    def refuse_thousands(self, column: str) -> None:
        """Refuse a column with one mark for its decimals and the other in thousands.

        Raises
        ------
        InputDataError
            ``details.reason`` ``thousands_separator`` (``column``, ``row``, ``value``).
        """
        cells = [cell for cell in self.data[column] if isinstance(cell, str)]
        if not (any("," in cell for cell in cells) and any("." in c for c in cells)):
            return
        for row, cell in enumerate(self.data[column]):
            text = cell.strip() if isinstance(cell, str) else ""
            if any(mark.fullmatch(text) for mark in _THOUSANDS):
                raise InputDataError(
                    f"{self.source}: column {column!r} has both points and commas in "
                    f"its numbers, so {text!r} of row {row + 1} may be thousands",
                    details={
                        "path": str(self.source),
                        "reason": "thousands_separator",
                        "column": column,
                        "row": row + 1,
                        "value": text,
                    },
                    hint="Write the numbers without a separator of thousands.",
                )

    def unit_of(self, name: str, *, option: str | None = None) -> str | None:
        """Return the unit the file declares for a column, ``None`` when it has none.

        A column declares its unit in square brackets at the end of its name
        (``Q [m3/s]``, ``spring_yield [l/s]``, as Obserwator writes them), or in
        parentheses when they hold a unit of Nogat's table (``Q (l/s)``, not ``Q
        (mean)``); the variable of a ``hydrolog-series/1`` has the document's ``unit``.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str, optional
            Name of the option that gave ``name``.
        """
        column = self.resolve_column(name, option=option)
        if self.series is not None and column == self.series.value:
            return self.series.unit.strip() or None
        if match := _DECLARED_UNIT.search(column):
            return match.group(1).strip() or None
        if (match := _IN_PARENTHESES.search(column)) and _unit(match.group(1).strip()):
            return match.group(1).strip()
        return None

    def times_of_rows(self) -> tuple[str, NDArray[np.float64]] | None:
        """Return the column that gives the time of the rows and the times [min].

        It is one named ``time_min`` (numbers, in the unit it declares), ``time``,
        ``date`` or ``datetime`` (ISO 8601; the first row is 0). ``None`` when no such
        column has a time in every row.
        """
        for column in self.columns:
            name = _UNIT_SUFFIX.sub("", column).strip().lower()
            if name not in _TIME_COLUMNS or not self.n_rows:
                continue
            try:
                if name == "time_min":
                    times = self.numbers_or_as_read(column, "min", option=column)
                else:
                    instants = [
                        dt.datetime.fromisoformat(str(cell).strip())
                        for cell in self.data[column]
                    ]
                    times = np.array(
                        [(at - instants[0]).total_seconds() / 60 for at in instants]
                    )
            except (InputDataError, InvalidParameterError, TypeError, ValueError):
                continue  # no times, or some with a zone and some without
            if np.isfinite(times).all():
                return column, times
        return None

    def numbers_in(
        self, name: str, unit: str, *, option: str
    ) -> tuple[NDArray[np.float64], str | None]:
        """Read a column as numbers in the unit a command computes in.

        The numbers of a column that declares its unit (:meth:`unit_of`) are converted
        to ``unit`` or refused (:func:`to_unit`); the end of a name declares it too
        (``discharge_m3_per_s``, ``discharge_l_per_s``; Nogat DEV-8.2). The numbers of
        any other column are returned as they are.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        unit : str
            The unit of the command (``"m3/s"``, ``"mm"``).
        option : str
            Name of the option that gave ``name``, or that reads the file.

        Returns
        -------
        numpy.ndarray
            ``float64`` values in ``unit``; ``NaN`` where missing.
        str or None
            The unit the column declares; ``None``: none, the values are taken as
            ``unit``.

        Raises
        ------
        InputDataError
            As :meth:`numbers`.
        InvalidParameterError
            ``details.reason`` ``unit_mismatch`` if the declared unit does not convert
            to ``unit``.
        """
        column = self.resolve_column(name, option=option)
        values = self.numbers(column, option=option)
        declared = self.unit_of(column) or _unit_of_name(column, unit)
        if declared is None:
            return values, None
        converted = to_unit(
            values, declared, unit, option=option, path=self.source, column=column
        )
        return converted, declared

    def numbers_or_as_read(
        self, name: str, unit: str, *, option: str
    ) -> NDArray[np.float64]:
        """Read a column as :meth:`numbers_in`, beside a text that is no unit as it is.

        For a column whose brackets may hold another remark: the system of the levels
        (``stage_m [m a.s.l.]``) or of the times (``time_min [UTC]``). The notice
        ``unit_not_read`` names it.
        """
        declared = self.unit_of(name, option=option)
        if declared is None or _unit(declared) is not None:
            return self.numbers_in(name, unit, option=option)[0]
        column = self.resolve_column(name, option=option)
        notify(
            UnitNotRead(
                path=str(self.source), column=column, declared=declared, unit=unit
            )
        )
        return self.numbers(column, option=option)

    def dates(self, name: str, *, option: str | None = None) -> NDArray[np.datetime64]:
        """Read a column as ISO dates.

        Parameters
        ----------
        name : str
            Column name (see :meth:`resolve_column`).
        option : str, optional
            Name of the option that gave ``name``.

        Returns
        -------
        numpy.ndarray
            ``datetime64[D]`` values.

        Raises
        ------
        InputDataError
            If the column is missing or a cell is not an ISO date ``YYYY-MM-DD``
            (``details.row``, ``details.value``).
        """
        column = self.resolve_column(name, option=option)
        return _to_dates(self.data[column], _Source(path=self.source), column)

    def records(self) -> list[dict[str, Any]]:
        """Return the rows as dictionaries keyed by column name."""
        return [
            {column: self.data[column][row] for column in self.columns}
            for row in range(self.n_rows)
        ]


def _table_from_csv(path: Path, text: str) -> Table:
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise InputDataError(
            f"{path}: the file is empty",
            details={"path": str(path), "reason": "empty"},
        )
    delimiter = _detect_delimiter(lines[0])
    try:
        rows = [
            row
            for row in csv.reader(
                io.StringIO(text, newline=""),
                delimiter=delimiter,
                skipinitialspace=True,
            )
            if any(cell.strip() for cell in row)
        ]
    except csv.Error as exc:
        raise InputDataError(
            f"{path}: invalid CSV: {exc}",
            details={"path": str(path), "reason": "invalid_csv"},
        ) from exc
    header = [cell.strip() for cell in rows[0]]
    named = [name for name in header if name]
    duplicates = sorted({name for name in named if named.count(name) > 1})
    if duplicates:
        raise InputDataError(
            f"{path}: duplicate column names: {', '.join(duplicates)}",
            details={
                "path": str(path),
                "reason": "duplicate_column",
                "columns": duplicates,
            },
            hint="Make the column names unique.",
        )
    keep = [index for index, name in enumerate(header) if name]
    data: dict[str, list[Any]] = {header[index]: [] for index in keep}
    for number, row in enumerate(rows[1:], start=1):
        if len(row) < len(header) or any(cell.strip() for cell in row[len(header) :]):
            raise InputDataError(
                f"{path}: row {number} has {len(row)} cells, the header has "
                f"{len(header)}",
                details={
                    "path": str(path),
                    "reason": "ragged_row",
                    "row": number,
                    "cells": len(row),
                    "expected": len(header),
                },
            )
        for index in keep:
            data[header[index]].append(row[index].strip())
    cited: dict[str, list[Any]] = {
        name: data.pop(name) for name in CSV_COLUMNS if name in data
    }
    return Table(
        source=path,
        columns=tuple(header[index] for index in keep if header[index] not in cited),
        data=data,
        attribution=lines_of_columns(cited),
    )


SERIES_SCHEMA = "hydrolog-series/1"
"""The ``schema`` of a station's series (ADR-0020), read as a table (ADR-0068)."""
HANDOFF_SCHEMA = "nogat-handoff/1"
"""The ``schema`` of Nogat's hand-off, read when its payload is a series (ADR-0068)."""
_SERIES_OPTIONAL: Final = frozenset(
    {"provider", "station_code", "interval", "dataset", "provider_year"}
)
"""What a series may say beside its required fields (Nogat DAT-2.1, DAT-3.3): read by
the present or the old names, kept out of the statistics, which take the dates as they
are."""
EXPORT_SCHEMA: Final = "obserwator-series-export/1"
"""The ``schema`` of Obserwator's ``series export --format json``, read as its CSV."""
_SERIES_FIELDS: Final[Mapping[str, tuple[str, ...]]] = {
    "day": ("schema", "name", "variable", "unit", "step", "dates", "values"),
    "year": (
        "schema",
        "name",
        "variable",
        "unit",
        "step",
        "statistic",
        "year_type",
        "years",
        "values",
    ),
}
_SERIES_CHOICES: Final[Mapping[str, tuple[str, ...]]] = {
    "statistic": ("max", "min"),
    "year_type": ("hydrological", "calendar"),
}
_VARIABLE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")


@dataclass(frozen=True)
class SeriesColumns:
    """The columns of a table read from a ``hydrolog-series/1`` document.

    Attributes
    ----------
    value : str
        The column of the values, named by the document's ``variable``.
    date : str or None
        ``"date"`` for daily values (``step`` ``day``), else ``None``.
    year : str or None
        ``"year"`` for annual values (``step`` ``year``), else ``None``.
    unit : str
        The document's ``unit`` (``m3/s``, ``cm``), the unit of the values; empty
        when it states none.
    """

    value: str
    date: str | None
    year: str | None
    unit: str = ""


def _series_payload(document: Mapping[str, Any], source: _Source) -> object:
    """Return the series a document is or carries; ``None`` for another document.

    A ``nogat-handoff/1`` must carry a ``hydrolog-series/1``: another payload is
    refused, since no series option reads it.
    """
    kind = document.get("schema")
    if kind == SERIES_SCHEMA:
        return document
    if kind != HANDOFF_SCHEMA:
        return None
    payload = document.get("payload")
    carried = payload.get("schema") if isinstance(payload, Mapping) else None
    if carried != SERIES_SCHEMA:
        source.fail(
            f"the hand-off carries {_shown(carried) if carried else 'no schema'}, "
            f"not a series ({SERIES_SCHEMA})",
            reason="handoff_payload",
            value=_shown(carried),
            hint=(
                "A series option reads a hand-off of a station's series (Archiwista); "
                "a network is read by 'route network'."
            ),
        )
    return payload


def _origin(document: Mapping[str, Any], payload: object) -> dict[str, str]:
    """Return what a series and its hand-off say of its origin (Nogat DAT-7.1).

    The series itself comes first, then the hand-off's ``provenance``.
    """
    provenance = document.get("provenance")
    said = provenance.get("series") if isinstance(provenance, Mapping) else None
    known: dict[str, str] = {}
    for source in (payload, said):
        if not isinstance(source, Mapping):
            continue
        for name in ("provider", "station_code", "dataset"):
            value = read_field(source, name)
            if isinstance(value, str):
                known.setdefault(name, value)
        version = source.get("series_version")
        if isinstance(version, str):
            known.setdefault("version", version)
    return known


def _series_field(payload: Mapping[str, Any], name: str, source: _Source) -> str:
    """Return a text field of a series document, refusing anything else."""
    value = payload[name]
    if not isinstance(value, str) or (name == "name" and not value):
        source.fail(
            f"the series' {name!r} must be a{' non-empty' if name == 'name' else ''} "
            "text",
            reason="wrong_type",
            field=name,
        )
    if name == "variable" and not _VARIABLE.fullmatch(value):
        source.fail(
            f"the series' 'variable' {_shown(value)!r} is not a name (a letter, then "
            "letters, digits or _)",
            reason="invalid_value",
            field=name,
            value=_shown(value),
        )
    return value


def _series_list(
    payload: Mapping[str, Any], name: str, item: tuple[type, ...], source: _Source
) -> list[Any]:
    """Return a non-empty list field of a series document whose items are ``item``."""
    cells = payload[name]
    if not isinstance(cells, list) or not cells:
        source.fail(
            f"the series' {name!r} must be a non-empty list",
            reason="wrong_type",
            field=name,
        )
    for index, cell in enumerate(cells):
        if isinstance(cell, bool) or not isinstance(cell, item):
            source.fail(
                f"the series' {name!r}: item {index} is {_shown(cell)!r}",
                reason="wrong_type",
                field=name,
                index=index,
                value=_shown(cell),
            )
    return cells


def _table_from_series(
    path: Path, payload: object, attribution: Attribution, *, handed_off: bool
) -> Table:
    """Read a ``hydrolog-series/1`` as the column ``date`` or ``year`` and its variable.

    The document is checked as its schema (``hydrolog-series-1.schema.json``) checks
    it, with the lengths of its lists, since the run needs it whole. A field the reader
    does not know is passed over (Nogat DAT-6.1), with the notice ``unknown_field`` when
    the series is a file of its own, which a person may have written, not a hand-off.
    """
    source = _Source(path=path)
    if not isinstance(payload, Mapping):
        source.fail("the series must be a JSON object", reason="shape")
    step = payload.get("step")
    if not isinstance(step, str) or step not in _SERIES_FIELDS:
        source.fail(
            f"the series' 'step' is {_shown(step)!r}, expected 'day' or 'year'",
            reason="invalid_value",
            field="step",
            value=_shown(step),
        )
    allowed = _SERIES_FIELDS[step]
    unknown = unknown_fields(payload, {*allowed, *_SERIES_OPTIONAL})
    if unknown and not handed_off:
        notify(UnknownField(fields=unknown))
    missing = [name for name in allowed if name not in payload]
    if missing:
        source.fail(
            f"the series of step {step!r} lacks the fields: {_listed(missing)}",
            reason="missing_field",
            fields=missing,
        )
    _series_field(payload, "name", source)
    unit = _series_field(payload, "unit", source)
    variable = _series_field(payload, "variable", source)
    for name, choices in _SERIES_CHOICES.items():
        if name in allowed and payload[name] not in choices:
            source.fail(
                f"the series' {name!r} is {_shown(payload[name])!r}, expected one of "
                f"{', '.join(choices)}",
                reason="invalid_value",
                field=name,
                value=_shown(payload[name]),
            )
    key, kind = ("date", str) if step == "day" else ("year", int)
    keys = _series_list(payload, f"{key}s", (kind,), source)
    values = _series_list(payload, "values", (int, float, type(None)), source)
    if len(keys) != len(values):
        message = f"the series has {len(keys)} {key}s and {len(values)} values"
        if step == "day":
            source.fail(
                message, reason="length_mismatch", dates=len(keys), values=len(values)
            )
        source.fail(
            message, reason="length_mismatch", years=len(keys), values=len(values)
        )
    if variable == key:
        source.fail(
            f"the series' variable {variable!r} is the name of its {key} column",
            reason="duplicate_column",
            columns=[key],
        )
    return Table(
        source=path,
        columns=(key, variable),
        data={key: list(keys), variable: list(values)},
        attribution=attribution,
        series=SeriesColumns(
            value=variable,
            date=key if step == "day" else None,
            year=key if step == "year" else None,
            unit=unit,
        ),
    )


def _export_columns(document: Mapping[str, Any], source: _Source) -> dict[str, Any]:
    """Return the columns of an ``obserwator-series-export/1``, named as in its CSV.

    A variable's column gets its unit in brackets (``Q`` with ``m3/s`` is ``Q [m3/s]``),
    so the unit of the document is read like the one of a CSV header.
    """
    columns, variables = document.get("columns"), document.get("variables")
    if not isinstance(columns, Mapping) or not isinstance(variables, Mapping):
        source.fail(
            f"the {EXPORT_SCHEMA} has no 'columns' or no 'variables'", reason="shape"
        )
    named: dict[str, Any] = {}
    for name, values in columns.items():
        about = variables.get(name)
        unit = about.get("unit") if isinstance(about, Mapping) else None
        named[f"{name} [{unit}]" if unit else str(name)] = values
    return named


def _table_from_json(path: Path, document: Any) -> Table:
    source = _Source(path=path)
    shapes = (
        "a list of records, an object of equal-length columns, a list of numbers or "
        f"a {SERIES_SCHEMA} (alone or in a {HANDOFF_SCHEMA}) or a {EXPORT_SCHEMA}"
    )
    if isinstance(document, list):
        if not document:
            source.fail("the JSON list is empty", reason="empty")
        if all(isinstance(item, Mapping) for item in document):
            columns = tuple(dict.fromkeys(key for item in document for key in item))
            data = {c: [item.get(c) for item in document] for c in columns}
            return Table(source=path, columns=columns, data=data)
        if all(
            item is None or isinstance(item, int | float | str) for item in document
        ) and not any(isinstance(item, bool) for item in document):
            return Table(
                source=path, columns=("values",), data={"values": list(document)}
            )
        source.fail(f"unsupported list content; expected {shapes}", reason="shape")
    if isinstance(document, Mapping):
        attribution = lines_of_document(document)
        payload = _series_payload(document, source)
        if payload is not None:
            describe_input(path, **_origin(document, payload))
            return _table_from_series(
                path, payload, attribution, handed_off=payload is not document
            )
        if document.get("schema") == EXPORT_SCHEMA:
            document = _export_columns(document, source)
        document = {
            key: value
            for key, value in document.items()
            if key not in ("attribution", "terms_notice")
        }
    else:
        attribution = Attribution()
    if (
        isinstance(document, Mapping)
        and document
        and all(isinstance(value, list) for value in document.values())
    ):
        lengths = {len(value) for value in document.values()}
        if len(lengths) != 1:
            source.fail("the columns have different lengths", reason="ragged_columns")
        columns = tuple(str(key) for key in document)
        data = {str(key): list(value) for key, value in document.items()}
        return Table(source=path, columns=columns, data=data, attribution=attribution)
    source.fail(f"unsupported JSON structure; expected {shapes}", reason="shape")


def read_table(path: str | os.PathLike[str]) -> Table:
    """Read a CSV or JSON file into a :class:`Table`.

    Parameters
    ----------
    path : str or os.PathLike
        File to read. ``.json`` is JSON, ``.csv`` is CSV; other suffixes are
        recognized by their first character (``[`` or ``{`` -> JSON).

    Returns
    -------
    Table
        The columns of the file (see the module docstring for the accepted shapes);
        its attribution lines are cited for the run.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file cannot be read or parsed, is empty, has duplicate column names or
        ragged rows, is a ``hydrolog-series/1`` that breaks its schema or a
        ``nogat-handoff/1`` that carries no series.
    """
    resolved = _file_path(path)
    text = _read_text(resolved)
    if _is_json(resolved, text):
        table = _table_from_json(resolved, _parse_json(resolved, text))
    else:
        table = _table_from_csv(resolved, text)
    cite(table.attribution)
    return table


def read_json(path: str | os.PathLike[str]) -> Any:
    """Read a JSON file, whatever its suffix.

    Parameters
    ----------
    path : str or os.PathLike
        File to read: UTF-8, with or without a BOM. ``NaN`` and ``Infinity`` are not
        JSON and are rejected.

    Returns
    -------
    object
        The parsed document: a ``dict``, a ``list`` or a scalar. The fields
        ``attribution`` and ``terms_notice`` of an object are cited for the run.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file cannot be read, is not UTF-8 or is not valid JSON
        (``details.path`` and ``details.reason``; ``details.line`` and
        ``details.column`` for a syntax error).
    """
    resolved = _file_path(path)
    document = _parse_json(resolved, _read_text(resolved))
    cite(lines_of_document(document))
    return document


def load_records(path: str | os.PathLike[str]) -> list[dict[str, Any]]:
    """Read a CSV or JSON file as a list of records.

    Parameters
    ----------
    path : str or os.PathLike
        File to read (see :func:`read_table`).

    Returns
    -------
    list of dict
        One dictionary per row; CSV cells are strings, JSON values keep their type.

    Raises
    ------
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file cannot be read or parsed.
    """
    return read_table(path).records()


# --- cell conversion ------------------------------------------------------------------


def _to_float(cell: object) -> float:
    """Parse the number of a cell (``NaN`` if missing); ``ValueError`` if malformed."""
    if cell is None:
        return math.nan
    if isinstance(cell, bool):
        raise ValueError("boolean is not a number")
    if isinstance(cell, numbers.Real):
        try:
            value = float(cell)
        except OverflowError as exc:
            raise ValueError("number out of range") from exc
        if math.isinf(value):
            raise ValueError("infinite number")
        return value
    if isinstance(cell, str):
        text = cell.strip()
        if text.lower() in _MISSING_TOKENS:
            return math.nan
        if not _NUMBER.fullmatch(text):
            raise ValueError("not a number")
        value = float(text.replace(",", "."))
        if math.isinf(value):
            raise ValueError("number out of range")
        return value
    raise ValueError("not a number")


def _to_dates(
    cells: Sequence[object], source: _Source, column: str | None
) -> NDArray[np.datetime64]:
    """``datetime64[D]`` array of ISO date cells (strings or ``datetime.date``)."""
    iso: list[str] = []
    for row, cell in enumerate(cells):
        text: str | None = None
        if isinstance(cell, dt.datetime):
            if cell.time() == dt.time(0):
                text = cell.date().isoformat()
        elif isinstance(cell, dt.date):
            text = cell.isoformat()
        elif isinstance(cell, np.datetime64):
            text = str(cell.astype("datetime64[D]"))
        elif isinstance(cell, str):
            match = _DATE.fullmatch(cell.strip())
            if match:
                try:
                    dt.date(*(int(part) for part in match.groups()))
                except ValueError:
                    match = None
            text = cell.strip()[:10] if match else None
        if text is None:
            where = f"row {row + 1}" + (f", column {column!r}" if column else "")
            source.fail(
                f"{where}: {_shown(cell)!r} is not an ISO date YYYY-MM-DD",
                reason="bad_date",
                hint="Dates must look like 2024-02-29.",
                row=row + 1,
                value=_shown(cell),
                **({"column": column} if column else {}),
            )
        iso.append(text)
    return np.array(iso, dtype="datetime64[D]")


def _check_increasing(
    labels: NDArray[Any], source: _Source, what: str = "date"
) -> None:
    """Require the dates (or the years, ``what="year"``) to increase strictly."""
    if len(labels) < 2:
        return
    bad = np.flatnonzero(labels[1:] <= labels[:-1])
    if bad.size:
        row = int(bad[0]) + 2
        source.fail(
            f"row {row}: {what} {labels[row - 1]} does not come after "
            f"{labels[row - 2]}",
            reason=f"{what}s_not_increasing",
            hint=(
                f"{what.capitalize()}s of a series must be strictly increasing "
                "(sorted, unique)."
            ),
            row=row,
            value=str(labels[row - 1]),
        )


def _to_year(cell: object) -> int | None:
    """Return the whole number of a cell, or ``None`` if it is missing or not one."""
    try:
        value = _to_float(cell)
    except ValueError:
        return None
    if not math.isfinite(value) or not value.is_integer():
        return None
    return int(value)


def _table_years(table: Table, name: str) -> NDArray[np.int64]:
    """Read the year column of a table: whole numbers, strictly increasing."""
    column = table.resolve_column(name, option="year_column")
    source = _Source(path=table.source)
    years = np.empty(table.n_rows, dtype=np.int64)
    for row, cell in enumerate(table.data[column]):
        year = _to_year(cell)
        if year is None:
            source.fail(
                f"row {row + 1}, column {column!r}: {_shown(cell)!r} is not a year "
                "(a whole number)",
                reason="bad_year",
                column=column,
                row=row + 1,
                value=_shown(cell),
            )
        years[row] = year
    _check_increasing(years, source, "year")
    return years


def _inline_years(
    years: Sequence[object] | NDArray[Any], count: int
) -> NDArray[np.int64]:
    """Return the inline years of ``count`` values (whole, strictly increasing)."""
    source = _Source(option="years")
    if isinstance(years, str) or not isinstance(years, Sequence | np.ndarray):
        source.fail("must be a list of whole numbers", reason="wrong_type")
    cells = years.tolist() if isinstance(years, np.ndarray) else list(years)
    if len(cells) != count:
        source.fail(
            f"{len(cells)} years for {count} values",
            reason="length_mismatch",
            years=len(cells),
            values=count,
        )
    out = np.empty(len(cells), dtype=np.int64)
    for index, cell in enumerate(cells):
        year = _to_year(cell)
        if year is None:
            source.fail(
                f"item {index} is not a year (a whole number): {_shown(cell)!r}",
                reason="wrong_type",
                index=index,
                value=_shown(cell),
            )
        out[index] = year
    _check_increasing(out, source, "year")
    return out


# --- series ---------------------------------------------------------------------------


@dataclass(frozen=True, eq=False)
class Series:
    """A series of values with optional dates or years.

    Attributes
    ----------
    values : numpy.ndarray
        ``float64`` values; ``NaN`` marks a missing value.
    dates : numpy.ndarray or None
        ``datetime64[D]`` dates (strictly increasing), same length as ``values``.
    source : str
        ``"inline"`` or the path of the file the series was read from.
    years : numpy.ndarray or None
        ``int64`` years of annual values without dates (strictly increasing), same
        length as ``values``; ``None`` when not given.
    unit : str or None
        The unit of ``values``: the unit the command computes in when it asked for
        one (:func:`load_series` ``unit``), else the unit the input declares;
        ``None`` when neither is known.
    declared_unit : str or None
        The unit the input declares (the ``l/s`` of a column ``spring_yield [l/s]``,
        before the values were converted to ``unit``); ``None`` when it declares none.
    column : str or None
        The column of the file the values were read from; ``None`` inline.
    unnamed_times : tuple of (str, numpy.ndarray) or None
        The column with the time of the file's rows and the times [min], when neither
        ``dates`` nor ``years`` were read (:meth:`Table.times_of_rows`).
    """

    values: NDArray[np.float64]
    dates: NDArray[np.datetime64] | None
    source: str
    years: NDArray[np.int64] | None = None
    unit: str | None = None
    declared_unit: str | None = None
    column: str | None = None
    unnamed_times: tuple[str, NDArray[np.float64]] | None = None

    def __len__(self) -> int:
        """Return the number of values."""
        return len(self.values)

    @property
    def n_missing(self) -> int:
        """int: number of missing (``NaN``) values."""
        return int(np.isnan(self.values).sum())

    @property
    def unit_assumed(self) -> bool:
        """bool: the input declares no unit and its values were taken as ``unit``."""
        return self.unit is not None and self.declared_unit is None

    def select(self, keep: NDArray[np.bool_]) -> Series:
        """Return the values where ``keep`` is true (dates and years aligned)."""
        dates = None if self.dates is None else self.dates[keep]
        years = None if self.years is None else self.years[keep]
        return replace(self, values=self.values[keep], dates=dates, years=years)

    def without_missing(self) -> Series:
        """Return the series without its missing values (dates and years aligned)."""
        return self.select(~np.isnan(self.values))

    def unit_notices(self) -> list[Notice]:
        """Return the warning ``unit_assumed`` when the unit was assumed, else none."""
        if self.unit is None or self.declared_unit is not None:
            return []
        return [unit_assumed_notice(self.unit, self.column)]


def _inline_numbers(values: Sequence[object] | NDArray[Any]) -> NDArray[np.float64]:
    source = _Source(option="values")
    if isinstance(values, str) or not isinstance(values, Sequence | np.ndarray):
        source.fail("must be a list of numbers", reason="wrong_type")
    if isinstance(values, np.ndarray):
        if values.ndim != 1:
            source.fail("must be a one-dimensional array", reason="wrong_type")
        values = values.tolist()
    out = np.empty(len(values), dtype=np.float64)
    for index, item in enumerate(values):
        try:
            out[index] = _to_float(item)
        except ValueError:
            source.fail(
                f"item {index} is not a number: {_shown(item)!r}",
                reason="wrong_type",
                index=index,
                value=_shown(item),
            )
    return out


def _series_from_table(
    table: Table,
    value_column: str | None,
    date_column: str | None,
    year_column: str | None,
    require_dates: bool,
    unit: str | None = None,
    variable: HydroVariable | None = None,
) -> Series:
    source = _Source(path=table.source)
    option = "input_file" if value_column is None else "value_column"
    unnamed = value_column is None
    document = table.series
    if document is not None:
        if require_dates and document.date is None:
            source.fail(
                f"the file holds annual values ({SERIES_SCHEMA}, step 'year'); this "
                "command needs daily values with their dates",
                reason="annual_series",
                hint="Hand off the station's daily values (step 'day') instead.",
            )
        if value_column is None:
            value_column = document.value
        if date_column is None and year_column is None:
            date_column, year_column = document.date, document.year
    if value_column is None:
        if len(table.columns) != 1:
            raise InvalidParameterError(
                "Option 'value_column' is required: the file has several columns",
                details={
                    "option": "value_column",
                    "reason": "missing_option",
                    "available": list(table.columns),
                },
                hint=f"Available columns: {_listed(table.columns)}.",
            )
        value_column = table.columns[0]
    column = table.resolve_column(value_column, option="value_column")
    if unit is None:
        values = table.numbers(column, option="value_column")
        declared = table.unit_of(column)
        if variable is not None:
            refuse_other_quantity(
                declared, variable, option=option, path=table.source, column=column
            )
    else:
        values, declared = table.numbers_in(column, unit, option=option)
    dates: NDArray[np.datetime64] | None = None
    if date_column is not None:
        if year_column is not None:
            raise InvalidParameterError(
                "Option 'year_column' applies to values without dates: a daily series "
                "takes its years from 'date_column'",
                details={"option": "year_column", "reason": "conflict"},
            )
        dates = table.dates(date_column, option="date_column")
        _check_increasing(dates, source)
    elif require_dates:
        raise InvalidParameterError(
            "Option 'date_column' is required: this command needs dates",
            details={"option": "date_column", "reason": "missing_option"},
            hint=f"Available columns: {_listed(table.columns)}.",
        )
    years = None if year_column is None else _table_years(table, year_column)
    if len(values) == 0:
        source.fail("the file has no data rows", reason="empty")
    if variable is not None:
        converted = declared is not None and declared != unit
        refuse_gaps(
            table.numbers(column, option=option) if converted else values,
            variable,
            option="input_file" if unnamed else "value_column",
            unit=declared,
            path=table.source,
            column=column,
            at=dates,
        )
    describe_input(
        table.source, variable=_UNIT_SUFFIX.sub("", column), unit=declared or unit
    )
    return Series(
        values=values,
        dates=dates,
        source=str(table.source),
        years=years,
        unit=unit or declared,
        declared_unit=declared,
        column=column,
        unnamed_times=table.times_of_rows()
        if dates is None and years is None
        else None,
    )


def load_series(
    *,
    values: Sequence[object] | NDArray[Any] | None = None,
    dates: Sequence[object] | NDArray[Any] | None = None,
    years: Sequence[object] | NDArray[Any] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    year_column: str | None = None,
    require_dates: bool = False,
    unit: str | None = None,
    inline_unit: str | None = None,
    variable: HydroVariable | None = None,
) -> Series:
    """Load a series from inline values or from a file.

    Exactly one source is used: inline ``values`` (with optional ``dates`` or
    ``years``), or ``input_file`` (with ``value_column`` and optional ``date_column``
    or ``year_column``).

    Parameters
    ----------
    values : sequence of float, optional
        Inline values (``None`` items are missing values).
    dates : sequence of str, optional
        Inline ISO dates ``YYYY-MM-DD`` (``datetime.date`` objects and ``datetime64``
        arrays are accepted too), one per value.
    years : sequence of int, optional
        Inline years of annual values without dates, one per value: whole numbers,
        strictly increasing (gaps allowed).
    input_file : str or os.PathLike, optional
        CSV or JSON file (see :func:`read_table`), also a ``hydrolog-series/1`` alone
        or in a ``nogat-handoff/1``.
    value_column : str, optional
        Column with the values; may be omitted when the file has one column or is a
        ``hydrolog-series/1`` (its variable).
    date_column : str, optional
        Column with ISO dates; ``date`` of a daily ``hydrolog-series/1`` when neither
        this nor ``year_column`` is given.
    year_column : str, optional
        Column with the years of annual values without dates (whole numbers,
        strictly increasing); ``year`` of an annual ``hydrolog-series/1`` when neither
        this nor ``date_column`` is given.
    require_dates : bool, optional
        Raise when no dates are given (an annual ``hydrolog-series/1`` too).
    unit : str, optional
        The unit the command computes in (``"m3/s"``, ``"mm"``). The values of a
        column that declares its unit (``Q [l/s]``, the ``unit`` of a
        ``hydrolog-series/1``; :meth:`Table.numbers_in`) are converted to it, or
        refused when they do not convert; values that declare none are taken as
        ``unit`` (``Series.unit_assumed``). Without it the values stay as they are, in
        the unit their input declares (``Series.unit``).
    inline_unit : str, optional
        The unit of inline ``values`` that their option declares (``"mm"`` of the
        option ``values`` of ``scs effective``); ``None``: they declare none.
    variable : {"Q", "H", "T"}, optional
        What the values are, when the command knows it: values that are no measurement
        of it are refused (:func:`refuse_gaps`).

    Returns
    -------
    Series
        Values, dates and years (``None`` when not given), the source and the unit.

    Raises
    ------
    InvalidParameterError
        If the source is ambiguous or missing, file options are mixed with inline
        values, years are given with dates, the lengths differ, inline years are not
        whole numbers or not strictly increasing, dates are required but absent, or
        the declared unit does not convert to ``unit``, or without one measures
        another quantity than ``variable`` (``details.reason`` ``unit_mismatch``);
        or a value is no measurement of ``variable`` (``gap_code``,
        ``outside_physical_range``).
    NotFoundError
        If ``input_file`` does not exist.
    InputDataError
        If the file is malformed, has no data, a bad number, date or year, or dates
        or years that are not strictly increasing.
    """
    inline = values is not None or dates is not None or years is not None
    if inline == (input_file is not None):
        raise InvalidParameterError(
            "Give either inline 'values' (with optional 'dates' or 'years') or "
            "'input_file'",
            details={
                "option": "input_file" if input_file is not None else "values",
                "reason": "one_of" if inline else "missing_option",
                "groups": [["values", "dates"], ["input_file", "value_column"]],
            },
        )
    if input_file is not None:
        return _series_from_table(
            read_table(input_file),
            value_column,
            date_column,
            year_column,
            require_dates,
            unit,
            variable,
        )
    for option, given in (
        ("value_column", value_column),
        ("date_column", date_column),
        ("year_column", year_column),
    ):
        if given is not None:
            raise InvalidParameterError(
                f"Option {option!r} applies to 'input_file', not to inline values",
                details={"option": option, "reason": "conflict"},
            )
    if values is None:
        given_name = "dates" if dates is not None else "years"
        raise InvalidParameterError(
            f"Inline {given_name!r} need inline 'values'",
            details={"option": "values", "reason": "missing_option"},
        )
    if dates is not None and years is not None:
        raise InvalidParameterError(
            "Option 'years' applies to values without dates: a daily series takes its "
            "years from 'dates'",
            details={"option": "years", "reason": "conflict"},
        )
    numbers_array = _inline_numbers(values)
    if len(numbers_array) == 0:
        raise InvalidParameterError(
            "Option 'values': must not be an empty list",
            details={"option": "values", "reason": "empty"},
        )
    date_array: NDArray[np.datetime64] | None = None
    if dates is not None:
        source = _Source(option="dates")
        cells = dates.tolist() if isinstance(dates, np.ndarray) else list(dates)
        date_array = _to_dates(cells, source, None)
        if len(date_array) != len(numbers_array):
            source.fail(
                f"{len(date_array)} dates for {len(numbers_array)} values",
                reason="length_mismatch",
                dates=len(date_array),
                values=len(numbers_array),
            )
        _check_increasing(date_array, source)
    elif require_dates:
        raise InvalidParameterError(
            "Option 'dates' is required: this command needs dates",
            details={"option": "dates", "reason": "missing_option"},
        )
    year_array = None if years is None else _inline_years(years, len(numbers_array))
    if variable is not None:
        refuse_gaps(
            numbers_array, variable, option="values", unit=inline_unit, at=date_array
        )
    if unit is not None and inline_unit is not None:
        numbers_array = to_unit(numbers_array, inline_unit, unit, option="values")
    return Series(
        values=numbers_array,
        dates=date_array,
        source="inline",
        years=year_array,
        unit=unit or inline_unit,
        declared_unit=inline_unit,
    )


# --- IMGW-PIB's half-year characteristics ---------------------------------------------

_HALF_YEAR_PERIODS = ("winter", "summer", "annual")
_DATE_TIME = re.compile(
    r"(\d{4})-(\d{2})-(\d{2})"
    r"(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(?:Z|[+-]\d{2}:?\d{2})?)?"
)


def _extreme_date(cell: object, source: _Source, column: str, row: int) -> str | None:
    """Return the ISO date of an extreme's start; its time is dropped."""
    if cell is None:
        return None
    text = str(cell).strip()
    if text.lower() in _MISSING_TOKENS:
        return None
    match = _DATE_TIME.fullmatch(text)
    if match:
        try:
            return dt.date(*(int(part) for part in match.groups())).isoformat()
        except ValueError:
            pass
    source.fail(
        f"row {row + 1}, column {column!r}: {_shown(cell)!r} is not an ISO date",
        reason="bad_date",
        hint="The dates of the extremes look like 2024-02-29 or 2024-02-29T06:00:00.",
        column=column,
        row=row + 1,
        value=_shown(cell),
    )


def _optional_column(table: Table, name: str, option: str) -> str | None:
    """Return the column ``name`` of a table, or ``None`` when it has none."""
    try:
        return table.resolve_column(name, option=option)
    except InputDataError as exc:
        if exc.details.get("reason") == "missing_column":
            return None
        raise


def _inline_table(records: object, option: str) -> Table:
    """Return inline records as the table of a JSON file holding them.

    The table is the one :func:`read_table` makes of a JSON list of records; its
    ``source`` is the option's name, which :func:`_as_option` takes off the failures.
    """
    source = _Source(option=option)
    if (
        isinstance(records, str | bytes | Mapping)
        or not isinstance(records, Sequence)
        or not all(isinstance(record, Mapping) for record in records)
    ):
        source.fail("expected a list of objects", reason="wrong_type")
    if not records:
        source.fail("no records given", reason="empty")
    return _table_from_json(Path(option), list(records))


def _as_option(error: InputDataError, option: str) -> InvalidParameterError:
    """Return the failure of the table of an inline option as that option's error.

    A table names its file in the message and ``details.path``; inline records have
    none, so the option takes their place (``validation_error``, ``details.option``).
    """
    prefix = f"{option}: "
    text = str(error)
    message = text[len(prefix) :] if text.startswith(prefix) else text
    details = {key: value for key, value in error.details.items() if key != "path"}
    details["option"] = option
    return InvalidParameterError(
        f"Option {option!r}: {message}", details=details, hint=error.hint
    )


def load_half_years(
    path: str | os.PathLike[str] | None,
    parameter: HydroVariable,
    *,
    records: Sequence[Mapping[str, Any]] | None = None,
) -> HalfYearValues:
    """Read IMGW-PIB's half-year characteristics of one variable.

    The file is Obserwator's export of ``pl.imgw.hydro_semiannual`` (CSV or JSON): a
    row per hydrological year and period, with the columns ``year`` (the hydrological
    year), ``period`` (``winter`` for XI-IV, ``summer`` for V-X, ``annual``) and, for
    the variable ``P``, ``P_min``, ``P_mean`` and ``P_max`` (found without the unit
    suffix) and, when present, ``P_min_start`` and ``P_max_start``, the date (and time)
    of each extreme. The ``annual`` row gives the annual mean; its extremes are taken
    from the half-years by
    :func:`hydrolog.statistics.characteristic_values_from_half_years`. Other columns
    are ignored. ``records`` are the rows inline, the records of a JSON file, read the
    same way.

    Parameters
    ----------
    path : str or os.PathLike or None
        The file (option ``half_year_file``); ``None`` with ``records``.
    parameter : str
        The variable: ``"Q"``, ``"H"`` or ``"T"``.
    records : sequence of Mapping, optional
        The rows inline (option ``half_years``), instead of ``path``.

    Returns
    -------
    HalfYearValues
        The values by year, ascending; ``NaN`` and ``None`` where missing.

    Raises
    ------
    InvalidParameterError
        If neither or both of ``path`` and ``records`` are given, ``records`` fail
        as a file would (``details.option`` ``half_years``, the same reasons), or a
        value is no measurement of the variable (:func:`refuse_gaps`; the date is the
        first day of the half-year or year).
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file is malformed or lacks a column (``missing_column``), a year is not
        a whole number (``bad_year``), a period is not one of the three
        (``bad_period``), a year and period appear twice (``duplicate_period``) or a
        cell is not a number or a date.
    """
    if (path is None) == (records is None):
        raise InvalidParameterError(
            "Give exactly one of 'half_year_file' or 'half_years'",
            details={
                "option": "half_years" if records is not None else "half_year_file",
                "reason": "one_of" if records is not None else "missing_option",
                "groups": [["half_year_file"], ["half_years"]],
            },
        )
    if path is not None:
        return _half_years_of_table(read_table(path), parameter, "half_year_file")
    table = _inline_table(records, "half_years")
    try:
        return _half_years_of_table(table, parameter, "half_years")
    except InputDataError as exc:
        raise _as_option(exc, "half_years") from None


def _half_years_of_table(
    table: Table, parameter: HydroVariable, option: str
) -> HalfYearValues:
    """Read the half-year characteristics of :func:`load_half_years` from a table."""
    from hydrolog.statistics.characteristic import HalfYearPart, HalfYearValues

    source = _Source(path=table.source)
    year_column = table.resolve_column("year", option=option)
    period_column = table.resolve_column("period", option=option)
    numbers = {
        stat: table.numbers(f"{parameter}_{stat}", option=option)
        for stat in ("min", "mean", "max")
    }
    declared = sorted(
        {
            unit
            for stat in ("min", "mean", "max")
            if (unit := table.unit_of(f"{parameter}_{stat}", option=option))
        }
    )
    if len(declared) > 1:
        raise InvalidParameterError(
            f"{table.source}: the columns of {parameter} are in different units: "
            f"{', '.join(declared)}",
            details={
                "option": option,
                "reason": "unit_mismatch",
                "path": str(table.source),
                "units": declared,
            },
            hint=f"Give {parameter}_min, {parameter}_mean and {parameter}_max in one "
            "unit.",
        )
    for name in declared:
        refuse_other_quantity(
            name,
            parameter,
            option=option,
            path=table.source if option == "half_year_file" else None,
            column=table.resolve_column(f"{parameter}_mean", option=option),
        )
    starts = {
        stat: _optional_column(table, f"{parameter}_{stat}_start", option)
        for stat in ("min", "max")
    }
    rows: dict[tuple[int, str], int] = {}
    for row in range(table.n_rows):
        cell = table.data[year_column][row]
        year = _to_year(cell)
        if year is None:
            source.fail(
                f"row {row + 1}, column {year_column!r}: {_shown(cell)!r} is not a "
                "year (a whole number)",
                reason="bad_year",
                column=year_column,
                row=row + 1,
                value=_shown(cell),
            )
        label = table.data[period_column][row]
        period = str(label).strip().lower() if label is not None else ""
        if period not in _HALF_YEAR_PERIODS:
            source.fail(
                f"row {row + 1}, column {period_column!r}: {_shown(label)!r} is not "
                "winter, summer or annual",
                reason="bad_period",
                column=period_column,
                row=row + 1,
                value=_shown(label),
            )
        if (year, period) in rows:
            source.fail(
                f"row {row + 1}: the {period} values of {year} appear twice",
                reason="duplicate_period",
                row=row + 1,
                value=f"{year} {period}",
            )
        rows[(year, period)] = row
    if not rows:
        source.fail("the file has no data rows", reason="empty")
    starts_on = np.array(
        [
            f"{year}-05-01" if period == "summer" else f"{year - 1}-11-01"
            for year, period in rows  # in the order of the rows
        ]
    )
    for stat, column in numbers.items():
        name = f"{parameter}_{stat}"
        refuse_gaps(
            column,
            parameter,
            option=option,
            unit=table.unit_of(name, option=option),
            path=table.source if option == "half_year_file" else None,
            column=table.resolve_column(name, option=option),
            at=starts_on,
        )
    years = sorted({year for year, _ in rows})

    def values(period: str, stat: str) -> NDArray[np.float64]:
        out = np.full(len(years), np.nan)
        for at, year in enumerate(years):
            row = rows.get((year, period))
            if row is not None:
                out[at] = numbers[stat][row]
        return out

    def dates(period: str, stat: str) -> tuple[str | None, ...]:
        column = starts[stat]
        out: list[str | None] = []
        for year in years:
            row = rows.get((year, period))
            if column is None or row is None or math.isnan(numbers[stat][row]):
                out.append(None)
            else:
                out.append(_extreme_date(table.data[column][row], source, column, row))
        return tuple(out)

    def part(period: str) -> HalfYearPart:
        return HalfYearPart(
            min=values(period, "min"),
            mean=values(period, "mean"),
            max=values(period, "max"),
            min_dates=dates(period, "min"),
            max_dates=dates(period, "max"),
        )

    return HalfYearValues(
        years=np.array(years, dtype=np.int64),
        winter=part("winter"),
        summer=part("summer"),
        annual_mean=values("annual", "mean"),
        unit=declared[0] if declared else None,
    )


def parse_dates(
    dates: Sequence[object] | NDArray[Any], *, option: str = "dates"
) -> NDArray[np.datetime64]:
    """Read a list of inline ISO dates; they need not increase.

    Parameters
    ----------
    dates : sequence of str
        ISO dates ``YYYY-MM-DD`` (``datetime.date`` objects and ``datetime64`` arrays
        are accepted too).
    option : str, optional
        The option that gave them, for ``details.option``.

    Returns
    -------
    numpy.ndarray
        ``datetime64[D]`` dates.

    Raises
    ------
    InvalidParameterError
        If ``dates`` is not a list or an item is not an ISO date.
    """
    source = _Source(option=option)
    if isinstance(dates, str) or not isinstance(dates, Sequence | np.ndarray):
        source.fail("must be a list of ISO dates", reason="wrong_type")
    cells = dates.tolist() if isinstance(dates, np.ndarray) else list(dates)
    return _to_dates(cells, source, None)


# --- hydrograph -----------------------------------------------------------------------

TIME_COLUMN = "time_min"
"""Default time column of a hydrograph file."""
DISCHARGE_COLUMN = "discharge_m3_per_s"
"""Default discharge column of a hydrograph file, as Hydrolog writes it."""


def table_hydrograph(
    table: Table, time_column: str | None = None, value_column: str | None = None
) -> Hydrograph:
    """Read a hydrograph from two columns of a table.

    Parameters
    ----------
    table : Table
        A table that is already read (:func:`read_table`); it may hold many discharge
        columns, one per hydrograph.
    time_column : str, optional
        Column of the times [min]; default ``time_min``. A column that declares another
        unit of time (``t [h]``) is converted.
    value_column : str, optional
        Column of the discharges [m3/s]; default ``discharge_m3_per_s``, or
        ``discharge_m3s`` in a table without it. A column that
        declares another unit (``Q [l/s]``) is converted to m3/s, or refused when it
        does not convert (:meth:`Table.numbers_in`); a column without one is in m3/s,
        as the ``route`` commands declare it.

    Returns
    -------
    Hydrograph
        The validated table (the rules of :func:`load_hydrograph`).

    Raises
    ------
    InputDataError
        If a column is missing or ambiguous, a cell is not a number, or the table
        breaks a rule of :func:`hydrolog.routing.hydrograph.check_table`
        (``details.path``, ``details.reason``, ``details.column`` and the 1-based data
        ``details.row``).
    InvalidParameterError
        ``details.reason`` ``unit_mismatch`` if the discharge column declares a unit
        that is not one of discharge, ``gap_code`` if it holds a provider's code of a
        gap (:func:`refuse_gaps`).
    """
    times_name = table.resolve_column(time_column or TIME_COLUMN, option="time_column")
    values_name = table.resolve_column(
        value_column or table.given_name(DISCHARGE_COLUMN), option="value_column"
    )
    times = table.numbers_or_as_read(times_name, "min", option="time_column")
    values, declared = table.numbers_in(values_name, "m3/s", option="value_column")
    problem = check_table(times, values)
    if problem is not None:
        details = dict(problem.details)
        if "index" in details:
            details["row"] = details.pop("index") + 1
        _Source(path=table.source).fail(
            problem.message,
            reason=problem.reason,
            column=times_name if problem.option == "times_min" else values_name,
            **details,
        )
    refuse_gaps(
        table.numbers(values_name, option="value_column"),
        "Q",
        option="value_column",
        path=table.source,
        column=values_name,
        at=times,
        at_name="first_time_min",
    )
    describe_input(
        table.source,
        variable=_UNIT_SUFFIX.sub("", values_name),
        unit=declared or "m3/s",
    )
    return Hydrograph(times, values)


def load_hydrograph(
    *,
    times_min: ArrayLike | None = None,
    discharge_m3_per_s: ArrayLike | None = None,
    input_file: str | os.PathLike[str] | None = None,
    time_column: str | None = None,
    value_column: str | None = None,
) -> Hydrograph:
    """Load a discharge hydrograph from inline lists or from a file.

    Exactly one source is used: the inline lists ``times_min`` and
    ``discharge_m3_per_s``, or ``input_file`` with the optional names of its two
    columns. The table must obey the rules of
    :func:`hydrolog.routing.hydrograph.check_table` (ADR-0008): at least two ordinates,
    a strictly increasing regular time step, finite values, discharges not negative;
    there is no resampling and no repair.

    Parameters
    ----------
    times_min : sequence of float, optional
        Inline times of the ordinates [min].
    discharge_m3_per_s : sequence of float, optional
        Inline discharges [m3/s], one per time.
    input_file : str or os.PathLike, optional
        CSV or JSON file (see :func:`read_table`); the file that a ``route`` command
        writes with ``output`` is one.
    time_column : str, optional
        Column of the times [min]; default ``time_min``. A column that declares another
        unit of time (``t [h]``) is converted.
    value_column : str, optional
        Column of the discharges [m3/s]; default ``discharge_m3_per_s``, or
        ``discharge_m3s`` in a file without it.

    Returns
    -------
    Hydrograph
        The validated table.

    Raises
    ------
    InvalidParameterError
        If the source is ambiguous or missing, one inline list lacks the other, a
        column option is given with inline lists, or the inline table breaks a rule
        (``details.option`` ``times_min`` or ``discharge_m3_per_s``, ``details.reason``
        as in :func:`~hydrolog.routing.hydrograph.check_table`), or a discharge is a
        provider's code of a gap (``gap_code``, :func:`refuse_gaps`).
    NotFoundError
        If ``input_file`` does not exist.
    InputDataError
        If the file is malformed, lacks a column, has a bad number, or its table
        breaks a rule (``details.reason`` as above, ``details.column`` and the
        1-based data ``details.row``).
    """
    inline = times_min is not None or discharge_m3_per_s is not None
    if inline == (input_file is not None):
        raise InvalidParameterError(
            "Give either the inline lists 'times_min' and 'discharge_m3_per_s' or "
            "'input_file'",
            details={
                "option": "input_file" if input_file is not None else "times_min",
                "reason": "one_of" if inline else "missing_option",
                "groups": [["times_min", "discharge_m3_per_s"], ["input_file"]],
            },
        )
    if input_file is not None:
        return table_hydrograph(read_table(input_file), time_column, value_column)
    for column_option, column in (
        ("time_column", time_column),
        ("value_column", value_column),
    ):
        if column is not None:
            raise InvalidParameterError(
                f"Option {column_option!r} applies to 'input_file', not to inline "
                "values",
                details={"option": column_option, "reason": "conflict"},
            )
    if times_min is None or discharge_m3_per_s is None:
        absent, other = (
            ("times_min", "discharge_m3_per_s")
            if times_min is None
            else ("discharge_m3_per_s", "times_min")
        )
        raise InvalidParameterError(
            f"Option {absent!r} is required: give it together with {other!r}",
            details={"option": absent, "reason": "missing_option"},
        )
    hydrograph = Hydrograph(times_min, discharge_m3_per_s)
    refuse_gaps(
        hydrograph.discharge_m3_per_s,
        "Q",
        option="discharge_m3_per_s",
        at=hydrograph.times_min,
        at_name="first_time_min",
    )
    return hydrograph


# --- storage-outflow table ------------------------------------------------------------


class Rating(NamedTuple):
    """A storage-outflow table: what a reservoir or a reach with storage is routed by.

    Attributes
    ----------
    storage_m3 : numpy.ndarray
        Storage of each row [m3].
    outflow_m3_per_s : numpy.ndarray
        Outflow of each row [m3/s].
    stage_m : numpy.ndarray or None
        Water level of each row [m]; ``None`` when the table has none.
    """

    storage_m3: NDArray[np.float64]
    outflow_m3_per_s: NDArray[np.float64]
    stage_m: NDArray[np.float64] | None


def _stage_column(table: Table) -> str | None:
    """Return the name of the optional stage column of a rating file, if it has one."""
    try:
        return table.resolve_column("stage_m", option="rating_file")
    except InputDataError as exc:
        if exc.details.get("reason") != "missing_column":
            raise
        return None


def _rating_from_table(table: Table) -> Rating:
    columns = {
        "storage_m3": table.resolve_column("storage_m3", option="rating_file"),
        "outflow_m3_per_s": table.resolve_column(
            table.given_name("outflow_m3_per_s"), option="rating_file"
        ),
    }
    stage_name = _stage_column(table)
    if stage_name is not None:
        columns["stage_m"] = stage_name
    values = {
        "storage_m3": table.numbers_or_as_read(
            columns["storage_m3"], "m3", option="rating_file"
        ),
        "outflow_m3_per_s": table.numbers_in(
            columns["outflow_m3_per_s"], "m3/s", option="rating_file"
        )[0],
    }
    if stage_name is not None:
        values["stage_m"] = table.numbers_or_as_read(
            stage_name, "m", option="rating_file"
        )
    problem = check_rating(
        values["storage_m3"], values["outflow_m3_per_s"], values.get("stage_m")
    )
    if problem is not None:
        details = dict(problem.details)
        if "index" in details:
            details["row"] = details.pop("index") + 1
        _Source(path=table.source).fail(
            problem.message,
            reason=problem.reason,
            column=columns[problem.option],
            **details,
        )
    return Rating(
        values["storage_m3"], values["outflow_m3_per_s"], values.get("stage_m")
    )


def load_rating(
    *,
    storage_m3: ArrayLike | None = None,
    outflow_m3_per_s: ArrayLike | None = None,
    stage_m: ArrayLike | None = None,
    rating_file: str | os.PathLike[str] | None = None,
) -> Rating:
    """Load a storage-outflow table from inline lists or from a file.

    Exactly one source is used: the inline lists ``storage_m3`` and ``outflow_m3_per_s``
    (with an optional ``stage_m``), or ``rating_file``. The table must obey the rules
    of :func:`hydrolog.routing.level_pool.check_rating`: at least two rows, finite
    values, storage and outflow not negative, no column decreasing and no row
    repeating the one before it.

    Parameters
    ----------
    storage_m3 : sequence of float, optional
        Inline storage of each row [m3].
    outflow_m3_per_s : sequence of float, optional
        Inline outflow of each row [m3/s].
    stage_m : sequence of float, optional
        Inline water level of each row [m]; only with the inline lists.
    rating_file : str or os.PathLike, optional
        CSV or JSON file (see :func:`read_table`) with the columns ``storage_m3`` and
        ``outflow_m3_per_s`` and, when the table has one, ``stage_m``.

    Returns
    -------
    Rating
        The validated columns.

    Raises
    ------
    InvalidParameterError
        If the source is ambiguous or incomplete (``details.reason`` ``one_of``),
        ``stage_m`` is given with ``rating_file`` (``details.reason`` ``conflict``),
        or the inline table breaks a rule (``details.option`` the column,
        ``details.reason`` as in :func:`~hydrolog.routing.level_pool.check_rating`),
        or a column of the file declares a unit of another quantity
        (``unit_mismatch``).
    NotFoundError
        If ``rating_file`` does not exist.
    InputDataError
        If the file is malformed, lacks a column, has a bad number, or its table
        breaks a rule (``details.reason`` as above, ``details.column`` and the
        1-based data ``details.row``).
    """
    given = [
        name
        for name, value in (
            ("storage_m3", storage_m3),
            ("outflow_m3_per_s", outflow_m3_per_s),
            ("rating_file", rating_file),
        )
        if value is not None
    ]
    one_complete_group(
        given, (("storage_m3", "outflow_m3_per_s"), ("rating_file",)), "The reservoir"
    )
    if rating_file is not None:
        if stage_m is not None:
            raise InvalidParameterError(
                "Option 'stage_m' applies to the inline table, not to 'rating_file', "
                "whose own column stage_m is used when it has one",
                details={"option": "stage_m", "reason": "conflict"},
            )
        return _rating_from_table(read_table(rating_file))
    assert (
        storage_m3 is not None and outflow_m3_per_s is not None
    )  # the group is complete
    return Rating(*rating_arrays(storage_m3, outflow_m3_per_s, stage_m))


# --- watershed ------------------------------------------------------------------------


def _base_type(hint: object) -> object:
    args = [arg for arg in get_args(hint) if arg is not type(None)]
    return args[0] if len(args) == 1 else hint


@functools.cache
def _watershed_fields() -> tuple[tuple[str, ...], frozenset[str], frozenset[str]]:
    """Return required field names (declaration order), numeric fields, text fields."""
    hints = get_type_hints(WatershedParameters)
    required = tuple(
        item.name
        for item in fields(WatershedParameters)
        if item.default is MISSING and item.default_factory is MISSING
    )
    kinds = {name: _base_type(hint) for name, hint in hints.items()}
    numeric = frozenset(name for name, kind in kinds.items() if kind in (int, float))
    text = frozenset(name for name, kind in kinds.items() if kind is str)
    return required, numeric, text


def _watershed_from_mapping(
    document: Mapping[str, Any], source: _Source
) -> WatershedParameters:
    required, numeric, text = _watershed_fields()
    missing = [name for name in required if document.get(name) is None]
    if missing:
        source.fail(
            f"missing required watershed parameters: {', '.join(missing)}",
            reason="missing_field",
            hint=f"Required: {', '.join(required)}.",
            missing=missing,
        )
    for name in numeric:
        value = document.get(name)
        if value is not None and (
            isinstance(value, bool)
            or not isinstance(value, numbers.Real)
            or not math.isfinite(value)
        ):
            source.fail(
                f"{name} must be a finite number, got {_shown(value)!r}",
                reason="wrong_type",
                field=name,
                value=_shown(value),
            )
    for name in text:
        value = document.get(name)
        if value is not None and not isinstance(value, str):
            source.fail(
                f"{name} must be a string, got {_shown(value)!r}",
                reason="wrong_type",
                field=name,
                value=_shown(value),
            )
    try:
        return WatershedParameters.from_dict(dict(document))
    except InvalidParameterError as exc:
        # A value that the class refuses: its field is details.option (the
        # watershed's field, as for the fields a calculation misses) and field
        details = {key: value for key, value in exc.details.items() if key != "reason"}
        if isinstance(details.get("option"), str):
            details["field"] = details["option"]
        source.fail(
            str(exc), reason=str(exc.details.get("reason", "invalid_value")), **details
        )
    except (TypeError, ValueError) as exc:
        source.fail(f"invalid watershed parameters: {exc}", reason="invalid_value")


def load_watershed(
    *,
    watershed: Mapping[str, Any] | None = None,
    watershed_file: str | os.PathLike[str] | None = None,
) -> WatershedParameters:
    """Load watershed parameters from an inline object or from a JSON file.

    Parameters
    ----------
    watershed : Mapping, optional
        Inline object with the keys of
        :class:`~hydrolog.morphometry.WatershedParameters`.
    watershed_file : str or os.PathLike, optional
        JSON file holding such an object (the ``WatershedParameters.to_json()``
        format).

    Returns
    -------
    WatershedParameters
        Validated parameters. Unknown keys are ignored.

    Raises
    ------
    InvalidParameterError
        If both or neither source is given, or the inline object is invalid
        (``details.option`` is ``"watershed"``).
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file is not a JSON object or holds missing or invalid parameters.
    """
    if (watershed is None) == (watershed_file is None):
        raise InvalidParameterError(
            "Give exactly one of 'watershed' or 'watershed_file'",
            details={
                "option": (
                    "watershed_file" if watershed_file is not None else "watershed"
                ),
                "reason": "one_of" if watershed is not None else "missing_option",
                "groups": [["watershed"], ["watershed_file"]],
            },
        )
    document: Any
    if watershed_file is not None:
        path = _file_path(watershed_file, "watershed_file")
        document = _parse_json(path, _read_text(path))
        source = _Source(path=path)
    else:
        document = watershed
        source = _Source(option="watershed")
    if not isinstance(document, Mapping):
        source.fail("expected a JSON object with watershed parameters", reason="shape")
    cite(lines_of_document(document))
    return _watershed_from_mapping(document, source)


# --- stations -------------------------------------------------------------------------


def _cell_number(
    record: Mapping[str, Any], field_name: str, row: int, source: _Source
) -> float:
    """Parse the number of a record field (``NaN`` when empty or absent)."""
    value = record.get(field_name)
    try:
        return _to_float(value)
    except ValueError:
        source.fail(
            f"row {row}: {field_name} is not a number: {_shown(value)!r}",
            reason="bad_number",
            row=row,
            field=field_name,
            value=_shown(value),
        )


def _required_number(
    record: Mapping[str, Any], field_name: str, row: int, source: _Source
) -> float:
    number = _cell_number(record, field_name, row, source)
    if math.isnan(number):
        source.fail(
            f"row {row}: {field_name} is missing",
            reason="missing_field",
            row=row,
            missing=[field_name],
        )
    return number


def _station_from_record(record: object, row: int, source: _Source) -> Station:
    if not isinstance(record, Mapping):
        source.fail(f"row {row}: expected an object", reason="shape", row=row)
    name = record.get("name", record.get("station_id"))
    if name is None or not str(name).strip():
        source.fail(
            f"row {row}: the station name ('name') is missing",
            reason="missing_field",
            row=row,
            missing=["name"],
        )
    x = _required_number(record, "x", row, source)
    y = _required_number(record, "y", row, source)
    precipitation_mm = _required_number(record, "precipitation_mm", row, source)
    elevation_m = _cell_number(record, "elevation_m", row, source)
    return Station(
        station_id=str(name).strip(),
        x=x,
        y=y,
        precipitation_mm=precipitation_mm,
        elevation_m=None if math.isnan(elevation_m) else elevation_m,
    )


def load_stations(
    *,
    gauges: Sequence[Mapping[str, Any]] | None = None,
    gauges_file: str | os.PathLike[str] | None = None,
) -> list[Station]:
    """Load precipitation stations from inline records or from a file.

    Records have ``name`` (``station_id`` is accepted as an alias), ``x``, ``y``,
    ``precipitation_mm`` and optionally ``elevation_m``.

    Parameters
    ----------
    gauges : sequence of Mapping, optional
        Inline records.
    gauges_file : str or os.PathLike, optional
        CSV (header ``name,x,y,precipitation_mm[,elevation_m]``) or JSON list of
        records.

    Returns
    -------
    list of Station
        Stations in the order of the records.

    Raises
    ------
    InvalidParameterError
        If both or neither source is given, or an inline record is invalid
        (``details.option`` is ``"gauges"``).
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file is malformed, lacks a required column, has a bad or missing value
        in a row, or names a station twice.
    """
    if (gauges is None) == (gauges_file is None):
        raise InvalidParameterError(
            "Give exactly one of 'gauges' or 'gauges_file'",
            details={
                "option": "gauges_file" if gauges_file is not None else "gauges",
                "reason": "one_of" if gauges is not None else "missing_option",
                "groups": [["gauges"], ["gauges_file"]],
            },
        )
    records: Sequence[object]
    if gauges_file is not None:
        table = read_table(gauges_file)
        source = _Source(path=table.source)
        absent = [
            name for name in ("x", "y", "precipitation_mm") if name not in table.columns
        ]
        if not ({"name", "station_id"} & set(table.columns)):
            absent.insert(0, "name")
        if absent:
            source.fail(
                f"missing columns: {', '.join(absent)}",
                reason="missing_column",
                hint="Required columns: name, x, y, precipitation_mm "
                f"(optional: elevation_m). Found: {_listed(table.columns)}.",
                missing=absent,
                available=list(table.columns),
            )
        for name in ("x", "y", "precipitation_mm", "elevation_m"):
            if name in table.columns:
                table.refuse_thousands(name)
        records = table.records()
    else:
        source = _Source(option="gauges")
        if isinstance(gauges, str) or not isinstance(gauges, Sequence):
            source.fail("expected a list of gauge objects", reason="wrong_type")
        records = gauges
    if not records:
        source.fail("no gauges given", reason="empty")
    result = [
        _station_from_record(record, row, source)
        for row, record in enumerate(records, start=1)
    ]
    seen: dict[str, int] = {}
    for row, station in enumerate(result, start=1):
        if station.station_id in seen:
            source.fail(
                f"row {row}: station {station.station_id!r} already appears in row "
                f"{seen[station.station_id]}",
                reason="duplicate_station",
                row=row,
                value=station.station_id,
            )
        seen[station.station_id] = row
    return result


# --- the depth-duration curve of an Euler II storm ------------------------------------

DURATION_COLUMN = "duration_min"
"""The column of the durations [min] in a file of a depth-duration curve."""
DEPTH_COLUMN = "depth_mm"
"""The column of the depths [mm] in a file of a depth-duration curve."""
_CURVE_FIELD = "depth_duration_mm"


def _curve_of_document(path: Path, document: object) -> Mapping[Any, Any] | None:
    """Return the curve a JSON document holds as an object, or ``None`` for a table.

    The object is the ``depth_duration_mm`` of the document, of its ``result`` (a
    result envelope) or the document itself (duration -> depth); a list of records or
    an object of columns is a table.
    """
    source = _Source(path=path)
    if isinstance(document, list):
        return None
    if not isinstance(document, Mapping):
        source.fail(
            "expected a depth-duration curve: an object of duration [min] to depth "
            "[mm], alone or as depth_duration_mm, or a table with the columns "
            "duration_min and depth_mm",
            reason="shape",
        )
    result = document.get("result")
    holder = result if isinstance(result, Mapping) else document
    if _CURVE_FIELD in holder:
        curve = holder[_CURVE_FIELD]
        if not isinstance(curve, Mapping):
            source.fail(f"{_CURVE_FIELD!r} is not an object", reason="shape")
        return curve
    fields = {
        key: value
        for key, value in document.items()
        if key not in ("attribution", "terms_notice")
    }
    if fields and all(isinstance(value, list) for value in fields.values()):
        return None
    if not fields:
        source.fail("the curve has no point", reason="empty")
    return fields


def _curve_of_table(table: Table) -> dict[float, float]:
    """Return the curve of the columns ``duration_min`` and ``depth_mm`` of a table."""
    source = _Source(path=table.source)
    option = "depth_duration_file"
    durations = table.numbers_or_as_read(DURATION_COLUMN, "min", option=option)
    depths, _ = table.numbers_in(DEPTH_COLUMN, "mm", option=option)
    if not len(durations):
        source.fail("the curve has no point", reason="empty")
    curve: dict[float, float] = {}
    rows: dict[float, int] = {}
    for row, (duration, depth) in enumerate(
        zip(durations.tolist(), depths.tolist(), strict=True), start=1
    ):
        if math.isnan(duration) or math.isnan(depth):
            source.fail(
                f"row {row} has no "
                f"{DURATION_COLUMN if math.isnan(duration) else DEPTH_COLUMN}",
                reason="missing_value",
                row=row,
                column=DURATION_COLUMN if math.isnan(duration) else DEPTH_COLUMN,
            )
        if duration in rows:
            source.fail(
                f"row {row}: the duration {duration:g} min is already in row "
                f"{rows[duration]}",
                reason="duplicate_duration",
                row=row,
                value=duration,
            )
        rows[duration] = row
        curve[duration] = depth
    return curve


def load_depth_duration(
    *,
    depth_duration_mm: Mapping[str, Any] | None = None,
    depth_duration_file: str | os.PathLike[str] | None = None,
) -> Mapping[Any, Any]:
    """Return the depth-duration curve of an Euler II storm, inline or from a file.

    The values are checked by :class:`~hydrolog.precipitation.EulerIIHyetograph`
    (finite, not negative, not decreasing); this function reads them.

    Parameters
    ----------
    depth_duration_mm : Mapping, optional
        Inline curve: duration [min] (a JSON object key) -> depth [mm].
    depth_duration_file : str or os.PathLike, optional
        CSV with the columns ``duration_min`` and ``depth_mm`` (converted from the
        units they declare, ``depth_mm [cm]``), or JSON: such a table
        (records or columns), an object of duration -> depth, or an object with that
        object as ``depth_duration_mm`` or ``result.depth_duration_mm`` (a result
        envelope). The providers' lines of the file (attribution columns or fields)
        are cited for the run.

    Returns
    -------
    Mapping
        Depth [mm] by duration [min] (numbers, or the keys of a JSON object).

    Raises
    ------
    InvalidParameterError
        If both or neither source is given (``details.option`` names it).
    NotFoundError
        If the file does not exist.
    InputDataError
        If the file cannot be read, has another shape, lacks a column or a value, or
        gives a duration twice (``details.reason``, ``details.row``).
    """
    if depth_duration_mm is not None and depth_duration_file is not None:
        raise InvalidParameterError(
            "Give 'depth_duration_mm' or 'depth_duration_file', not both",
            details={"option": "depth_duration_file", "reason": "conflict"},
        )
    if depth_duration_mm is not None:
        return depth_duration_mm
    if depth_duration_file is None:
        raise InvalidParameterError(
            "Option 'depth_duration_mm' or 'depth_duration_file' is required: an "
            "Euler II storm is built from the depth-duration curve",
            details={"option": "depth_duration_mm", "reason": "missing_option"},
            hint="Give the depths [mm] of one probability by duration [min].",
        )
    path = _file_path(depth_duration_file, "depth_duration_file")
    text = _read_text(path)
    if _is_json(path, text):
        document = _parse_json(path, text)
        cite(lines_of_document(document))
        curve = _curve_of_document(path, document)
        if curve is not None:
            return curve
        return _curve_of_table(_table_from_json(path, document))
    table = _table_from_csv(path, text)
    cite(table.attribution)
    return _curve_of_table(table)
