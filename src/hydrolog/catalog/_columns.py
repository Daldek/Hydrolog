"""What the header and the cells of a file's column say of a unit and of a time.

A person's file states a unit in brackets (``Q [l/s]``), in parentheses (``Q (l/s)``) or
at the end of a name (``discharge_l_per_s``, ``czas_h``), in one of many spellings, and
the time of its rows as numbers, dates or hours of the clock. :func:`unit_key` reads a
spelling, :func:`declared_text` and :func:`unit_at_the_end` find the unit of a name, and
:func:`rows_in_time` the times of the rows. The forms they are held to are
:func:`hydrolog.testing.file_forms`, which the pages that read files in a browser test
themselves by too.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Callable, Mapping, Sequence
from types import MappingProxyType
from typing import Final, Literal, NamedTuple

import numpy as np
from numpy.typing import NDArray
from szkarpawa.nogat_formulas import UNITS, convert

from hydrolog.exceptions import InputDataError, InvalidParameterError

__all__ = [
    "Times",
    "bare_name",
    "declared_text",
    "is_time",
    "rows_in_time",
    "unit_at_the_end",
    "unit_key",
]

# --- units ----------------------------------------------------------------------------

_SPELLINGS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "m3_per_s": "m3/s m3/sec m3/sek m3s cms cumec cumecs",
        "l_per_s": "l/s l/sec l/sek dm3/s dm3/sek ls lps",
        "ft3_per_s": "ft3/s ft3/sec ft3s cfs cusec cusecs",
        "s": "sec secs second seconds sek sekunda sekundy sekund",
        "min": "mins minute minutes minuta minuty minut",
        "h": "hr hrs hour hours godz godzina godziny godzin hod hodina hodiny hodin",
        "d": "day days doba doby dób dzień dzien dni den dny dnů",
        "mm": "millimetre millimetres millimeter millimeters milimetr milimetry",
        "cm": "centimetre centimetres centimeter centimeters centymetr centymetry",
        "m": "metre metres meter meters metr metry",
        "km": "kilometre kilometres kilometer kilometers kilometr kilometry",
        "in": "inch inches",
        "ft": "foot feet",
        "mi": "mile miles",
        "degC": "c",
        "degF": "f",
        "m3": "m³",
        "dam3": "",
        "hm3": "",
    }
)
"""Other spellings, in lower case, of the units of Nogat's table by their keys in it."""
_QUANTITIES: Final = frozenset(
    {"area", "discharge", "length", "temperature", "time", "volume"}
)
"""What a column of a file measures; other units of the table are short words."""
_KEYS: Final[Mapping[str, str]] = MappingProxyType(
    {
        word: key
        for key, unit in UNITS.items()
        if unit.quantity in _QUANTITIES
        for word in (key.lower(), *_SPELLINGS.get(key, "").split())
    }
)
_SIGNS: Final = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹⁻−·⋅×*", "0123456789--    ")
_PER_TIME: Final = r"(?:s|sec|sek|min|h|hr|godz|d|day|doba|dobę|a|yr|year|rok)"
_NEGATIVE_POWER: Final = re.compile(rf"(?:(?<=\d)|\s+)({_PER_TIME})\s*\^?-1$")
_RATE: Final = re.compile(rf"[^\W_]+\s*/\s*(?:{_PER_TIME}|m2|km2|ha)")
_GROUPS: Final = re.compile(r"\[([^\]]*)\]|\(([^()]*)\)|\{([^{}]*)\}")
_IN_BRACKETS_LAST: Final = re.compile(r"\[([^\]]*)\]\s*$")
_IN_PARENTHESES_LAST: Final = re.compile(r"\s*\(([^()]*)\)\s*$")
_SEPARATORS: Final = re.compile(r"[\s_,;:–-]+")
_NO_ENDS: Final = frozenset({"in", "mi", "c", "f", "k", "acre"})
"""Units that end a name by chance: ``T_in`` may be an inlet."""


def _plain(text: str) -> str:
    """Return a unit's text in one spelling: ``m³ s⁻¹`` and ``M3 / S`` as ``m3/s``."""
    plain = " ".join(text.translate(_SIGNS).lower().split()).rstrip(".")
    plain = _NEGATIVE_POWER.sub(r"/\1", plain.replace("°", "deg"))
    return re.sub(r"\s*/\s*| per ", "/", plain.replace("^", ""))


def unit_key(text: str) -> str | None:
    """Return the key of a unit's text in Nogat's units table, ``None`` for another.

    Examples
    --------
    >>> unit_key("m³/s"), unit_key("dm3/s"), unit_key("godz."), unit_key("UTC")
    ('m3_per_s', 'l_per_s', 'h', None)
    """
    return _KEYS.get(_plain(text))


def _is_unit(text: str) -> bool:
    """Tell a unit from another remark: one of the table, or a rate (``mm/d``)."""
    return unit_key(text) is not None or bool(_RATE.fullmatch(_plain(text)))


def declared_text(column: str) -> str | None:
    """Return the unit a column's name declares in brackets, ``None`` without one.

    The text in square brackets at the end of the name is the unit, whatever it is. A
    text in parentheses or braces, or in brackets with more of the name behind them, is
    one when it reads as a unit: ``Q (l/s)``, ``Q [l/s] max``, not ``Q (mean)``.
    """
    if last := _IN_BRACKETS_LAST.search(column):
        return last.group(1).strip() or None
    for group in reversed(list(_GROUPS.finditer(column))):
        text = next(part for part in group.groups() if part is not None).strip()
        if _is_unit(text):
            return text
    return None


def bare_name(column: str) -> str:
    """Return a column's name without the unit in brackets at its end."""
    if last := _IN_BRACKETS_LAST.search(column):
        return column[: last.start()].strip()
    last = _IN_PARENTHESES_LAST.search(column)
    if last and _is_unit(last.group(1)):
        return column[: last.start()].strip()
    return column.strip()


def _ends() -> dict[str, str]:
    ends: dict[str, str] = {}
    for word, key in _KEYS.items():
        for end in (word, word.replace("/", "_per_"), word.replace("/", "_")):
            if end not in _NO_ENDS:
                ends[end] = key
    return ends


_ENDS: Final[Mapping[str, str]] = MappingProxyType(_ends())
_RATE_END: Final = re.compile(
    rf"(?:^|_)([^\W_]+(?:/|_per_){_PER_TIME}"
    r"|[mc]m_(?:h|hr|godz)|(?:l_|(?:dm3|hm3|ft3|m3)_?)(?:h|hr|godz|min|d|day|doba))$"
)
"""A rate at the end of a name, also without its sign: ``P_mm_h``, ``Q_m3h``."""


def unit_at_the_end(column: str, unit: str) -> str | None:
    """Return the unit that the end of a column's name states (Nogat DEV-8.2).

    ``discharge_l_per_s``, ``Q l/s`` and ``time_h``. An end counts when it is a unit of
    the quantity of ``unit``, or a rate (``rain_mm_per_h``), which no name has by
    chance; a depth or a level at the end of a discharge (``H_cm``) counts too. A single
    letter counts for a time alone, and ``_in`` never: ``P_m`` and ``T_in`` may be a
    mean and an inlet.

    Examples
    --------
    >>> unit_at_the_end("Q_l_per_s", "m3/s"), unit_at_the_end("czas_h", "min")
    ('l_per_s', 'h')
    >>> unit_at_the_end("P_m", "mm"), unit_at_the_end("P_mm_per_h", "mm")
    (None, 'mm_per_h')
    """
    target = unit_key(unit)
    quantity = None if target is None else UNITS[target].quantity
    name = _SEPARATORS.sub("_", bare_name(column).lower().translate(_SIGNS)).strip("_")
    parts = name.split("_")
    for start in range(len(parts)):  # the longest end first
        end = "_".join(parts[start:])
        key = _ENDS.get(end)
        if key is None or (len(end) == 1 and quantity != "time"):
            continue
        found = UNITS[key].quantity
        if found == quantity or "/" in end or "_per_" in end:
            return key
        if quantity == "discharge" and key in ("mm", "cm"):
            return key
    rate = _RATE_END.search(name)
    return rate.group(1) if rate else None


# --- times ----------------------------------------------------------------------------

_DAY: Final = 1440.0
_TIME_NAMES: Final = frozenset(
    {"time", "times", "date", "datetime", "timestamp", "data", "czas", "termin"}
    | {"datum", "cas", "čas"}
)
"""Words of the names of a column of times."""
_OF_THE_DAY: Final = frozenset({"hour", "godz", "godzina", "hod", "hodina"})
"""Names of a column with the hour of the day, which begins again at midnight."""
_OF_A_TIME: Final = (
    _TIME_NAMES
    | {"i", "a", "and"}
    | {word for word, key in _KEYS.items() if UNITS[key].quantity == "time"}
)
"""Words of a name that is wholly that of a time: ``czas_h``, ``Data i godzina``."""
_CLOCK: Final = (
    r"(?P<h>\d{1,2})[:.](?P<min>\d{2})(?::(?P<s>\d{2})(?:[.,]\d+)?)?"
    r"\s*(?P<half>[ap]\.?m\.?)?"
)
_CLOCK_ALONE: Final = re.compile(_CLOCK.replace("[:.]", ":", 1), re.IGNORECASE)
_MOMENT: Final = re.compile(
    rf"(?P<a>\d{{1,4}})(?P<mark>[-./])\s?(?P<b>\d{{1,2}})(?P=mark)\s?(?P<c>\d{{1,4}})"
    rf"(?:(?:T|,?\s+){_CLOCK})?",
    re.IGNORECASE,
)
_COMPACT: Final = re.compile(
    r"(?P<a>\d{4})(?P<b>\d{2})(?P<c>\d{2})"
    r"(?:[T ]?(?P<h>\d{2}):?(?:(?P<min>\d{2}):?(?P<s>\d{2})?)?)?"
)

_ONE_ZONE: Final = re.compile(r"(?<=\d)\s*(?:UTC|GMT|CET)$", re.IGNORECASE)


class Times(NamedTuple):
    """The times of the rows of a file.

    Attributes
    ----------
    column : str
        The column that gives them.
    minutes : numpy.ndarray
        The time of each row [min], from any beginning.
    """

    column: str
    minutes: NDArray[np.float64]


def is_time(cell: str) -> bool:
    """Tell a date or an hour of the clock, which no column has for a name."""
    text = _ONE_ZONE.sub("", cell.strip())
    return bool(_MOMENT.fullmatch(text) or _CLOCK_ALONE.fullmatch(text))


def _clock_minutes(match: re.Match[str]) -> float:
    parts = match.groupdict()
    if parts["h"] is None:
        return 0.0
    hour, half = int(parts["h"]), (parts.get("half") or "").lower()
    minute, second = int(parts["min"] or 0), int(parts["s"] or 0)
    if hour > (12 if half else 24) or minute > 59 or second > 59:
        raise ValueError("no time of the clock")
    if half:
        hour = hour % 12 + (12 if half.startswith("p") else 0)
    return hour * 60.0 + minute + second / 60.0  # 24:00 is the midnight after


def _date_minutes(match: re.Match[str], order: str) -> float:
    fields = dict(zip(order, (match[name] for name in "abc"), strict=True))
    if len(fields["y"]) != 4:
        raise ValueError("no year")
    day = dt.date(int(fields["y"]), int(fields["m"]), int(fields["d"]))
    return day.toordinal() * _DAY + _clock_minutes(match)


def _zoned_minutes(texts: Sequence[str]) -> NDArray[np.float64]:
    moments = [dt.datetime.fromisoformat(text) for text in texts]
    return np.array([(at - moments[0]).total_seconds() / 60 for at in moments])


def _moments(texts: Sequence[str], named: bool) -> NDArray[np.float64] | None:
    """Return the times of dates [min], ``None`` when they are none or may be two.

    ``2024-07-01 06:00`` and its ``T`` and zone, ``01.07.2024``, ``2024/07/01``. The day
    and the month of ``13/07/2024`` are told apart when one reading fails, or when both
    give rows as far apart. ``named``: the column has the name of a time, so that
    ``20240701`` is a date.
    """
    texts = [_ONE_ZONE.sub("", text) for text in texts]
    matches = [_MOMENT.fullmatch(text) for text in texts]
    if named and not any(matches):
        matches = [_COMPACT.fullmatch(text) for text in texts]
    found = [match for match in matches if match]
    if len(found) == len(texts):
        dotted = found[0].groupdict().get("mark") == "."
        orders = ("ymd", "dmy") if dotted else ("ymd", "dmy", "mdy")
        read = []
        for order in orders:
            try:
                read.append(np.array([_date_minutes(match, order) for match in found]))
            except ValueError:
                continue
        if not read or any(np.any(np.diff(x) != np.diff(read[0])) for x in read[1:]):
            return None
        return read[0]
    if any(text.isdigit() for text in texts):
        return None
    try:
        return _zoned_minutes(texts)
    except (TypeError, ValueError):  # no date, or some with a zone and some without
        return None


def _of_the_day(minutes: NDArray[np.float64]) -> NDArray[np.float64]:
    """Return hours of the clock as times that go on over midnight."""
    steps = np.diff(minutes)
    return minutes + _DAY * np.concatenate([[0.0], np.cumsum(steps < -_DAY / 2)])


class _Reading(NamedTuple):
    """The times of one column.

    ``named``: its name is that of a time; ``kind``: numbers, the hours of the
    ``clock`` alone, or ``dates``.
    """

    minutes: NDArray[np.float64]
    named: bool
    kind: Literal["numbers", "clock", "dates"]


def _reading(
    column: str,
    cells: Sequence[object],
    numbers: Callable[[str], NDArray[np.float64]],
) -> _Reading | None:
    texts = [str(cell).strip() for cell in cells]
    name = _SEPARATORS.sub("_", bare_name(column)).strip("_.")
    words = name.lower().split("_")
    # a letter alone is a quantity: H, a stage
    named = len(words[0]) > 1 and _OF_A_TIME.issuperset(words)
    declared = declared_text(column)
    key = None if declared is None else unit_key(declared.split()[0])  # "h UTC"
    if key is None and (named or name.startswith("t_")):  # T_min is a temperature
        key = unit_key(words[-1])
    if key is not None and UNITS[key].quantity == "time":
        try:
            values = convert(numbers(column), key, "min")
        except (InputDataError, InvalidParameterError):
            pass  # "czas [h]" with 01:00
        else:
            if not np.isfinite(values).all():
                return None
            clock = words[-1] in _OF_THE_DAY and bool((values <= _DAY).all())
            return _Reading(values, named, "clock" if clock else "numbers")
    clocks = [_CLOCK_ALONE.fullmatch(text) for text in texts]
    if all(clocks):
        try:
            hours = [_clock_minutes(match) for match in clocks if match]
        except ValueError:
            return None
        return _Reading(np.array(hours), named, "clock")
    moments = _moments(texts, named)
    return None if moments is None else _Reading(moments, named, "dates")


def rows_in_time(
    data: Mapping[str, Sequence[object]],
    numbers: Callable[[str], NDArray[np.float64]],
) -> Times | None:
    """Find the column of a table that gives the time of its rows.

    It is one with a unit of time (``time_min``, ``t [h]``, ``czas_h``, ``hours``), of
    dates or of hours of the clock (``23:00``; they go on over midnight); a column of
    days and one of hours give the time together. A column whose name is not that of a
    time counts only when its times never turn back, or always do.

    Parameters
    ----------
    data : Mapping
        The cells of the columns that may give it, by name.
    numbers : callable
        Reads a column of them as numbers, ``NaN`` where missing; an
        :class:`InputDataError` when a cell is none.

    Returns
    -------
    Times or None
        The times; they decrease where a row is earlier than the one before it.
        ``None`` when no column gives them, or all rows have the same.
    """
    found: dict[str, _Reading] = {}
    for column, cells in data.items():
        if not cells or any(cell is None or not str(cell).strip() for cell in cells):
            continue
        reading = _reading(column, cells, numbers)
        if reading is not None:
            found[column] = reading
    days = next(
        (
            reading.minutes
            for reading in found.values()
            if reading.kind == "dates" and not np.any(np.diff(reading.minutes) % _DAY)
        ),
        None,
    )
    choices: list[Times] = []
    for column, reading in found.items():
        minutes = reading.minutes
        if reading.kind == "clock":
            if days is not None and np.any(np.diff(days) == 0.0):
                minutes = days + minutes
            else:
                minutes = _of_the_day(minutes)
        steps = np.diff(minutes)
        turns = np.any(steps < 0.0) and np.any(steps > 0.0)
        if np.any(steps) and (reading.named or not turns):
            choices.append(Times(column, minutes))
    if not choices:
        return None
    return next((at for at in choices if np.all(np.diff(at.minutes))), choices[0])
