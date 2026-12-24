"""Characteristic values of the first and second degree (Polish hydrological system).

Computes the characteristic values of a discharge (Q), stage (H) or water temperature
(T) series: the first degree, the minimum, mean and maximum of each hydrological year
(1 November - 31 October) and of its half-years (winter XI-IV, summer V-X), and the
second degree, the highest, mean, median and lowest of those values over the years of
a period (NNQ-WWQ, NNW-WWW). The first degree comes from a daily series
(:func:`calculate_characteristic_values`) or from IMGW-PIB's published half-year
characteristics (:func:`characteristic_values_from_half_years`).

Only the half-year mode gives IMGW-PIB's characteristic values. IMGW-PIB takes the
extremes of a month, half-year and year from all observations (Rocznik Hydrologiczny
2022, p. 7) and publishes no characteristic of a period with a break in observations;
the daily mode takes the extremes of the daily values (one value a day, e.g. a daily
mean) and keeps a year with missing days. Its maxima are as a rule lower and its
minima higher than IMGW-PIB's (Kłodzko 150160180, hydrological year 2010: WQ 96.0
against the published 145 m³/s, NQ 4.93 against 4.17 m³/s; the mean 19.14 against 19.1).
A year that the record begins or ends inside is left out (ADR-0085).

The characteristic values are the module's Tier B formulas (:data:`TIER_B`; it has no
Tier A formula), which ``docs/FORMULAS.md`` shows with their sources. The daily and
monthly statistics of a series and their estimators (standard deviation, coefficient
of variation, skewness, the interval of a mean) are Statystyk's
(``statystyk aggregate``, Nogat ECO-108).

References
----------
Second degree from the first-degree values of each year:
- WWQ = max of annual maxima
- SWQ = mean of annual maxima (NOT mean of half-year maxima)
- ZWQ = median of annual maxima
- NWQ = min of annual maxima
- (same pattern for means and minima)
Byczkowski, A. (1996): Hydrologia, t. 1. Wydawnictwo SGGW, Warszawa (characteristic
values of the first and second degree).
IMGW-PIB: Rocznik Hydrologiczny 2022, pp. 5-8 (definitions of the published
characteristic values).

Examples
--------
Two hydrological years of daily discharge, 2 m³/s in the first and 4 m³/s in the
second, with a flood of 10 m³/s on 9 February 2020: the second degree takes the
highest (W), mean (S) and lowest (N) of the annual maxima and minima.

>>> import numpy as np
>>> dates = np.arange(np.datetime64("2019-11-01"), np.datetime64("2021-11-01"))
>>> flows = np.where(dates < np.datetime64("2020-11-01"), 2.0, 4.0)
>>> flows[100] = 10.0
>>> values = calculate_characteristic_values(flows, dates)
>>> values.labels["wwx"], values.wwx, values.swx, values.nnx
('WWQ', 10.0, 7.0, 2.0)
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Final, Literal, NamedTuple

import numpy as np
from numpy.typing import NDArray
from statystyk import (
    MIN_YEAR_DAYS,
    UsableYears,
    YearDays,
    hydrological_year,
    hydrological_year_start,
)
from szkarpawa import JsonResultMixin
from szkarpawa.nogat_formulas import Constant, FormulaSpec, Source, TierBSpec

from hydrolog.exceptions import InvalidParameterError
from hydrolog.statistics._hydrological_year import (
    FIRST_MONTH,
    SUMMER_FIRST_MONTH,
    days_of_usable_years,
)

CHARACTERISTIC_KEYS: tuple[str, ...] = (
    "wwx",
    "swx",
    "zwx",
    "nwx",
    "wsx",
    "ssx",
    "zsx",
    "nsx",
    "wnx",
    "snx",
    "znx",
    "nnx",
)
"""Keys of the second-degree values: statistic over the years, then annual value."""


def characteristic_labels(parameter: str) -> dict[str, str]:
    """Return the Polish names of the second-degree values of a variable.

    Parameters
    ----------
    parameter : str
        ``"Q"`` (discharge), ``"H"`` (stage) or ``"T"`` (water temperature).

    Returns
    -------
    dict
        Each key of :data:`CHARACTERISTIC_KEYS` with its name: the statistic over the
        years (W highest, S mean, Z median, N lowest), the annual value it is taken
        of (W maximum, S mean, N minimum) and the variable, W for the stage
        („wodowskaz”): ``wwx`` is WWQ, WWW or WWT.
    """
    suffix = "W" if parameter == "H" else parameter
    return {
        key: f"{key[0].upper()}{key[1].upper()}{suffix}" for key in CHARACTERISTIC_KEYS
    }


def first_degree_labels(parameter: str) -> dict[str, str]:
    """Return the Polish names of the first-degree values of a variable.

    Parameters
    ----------
    parameter : str
        ``"Q"``, ``"H"`` or ``"T"``.

    Returns
    -------
    dict
        ``max``, ``mean`` and ``min`` with their names: WQ, SQ, NQ for discharge, WW,
        SW, NW for the stage, WT, ST, NT for water temperature.
    """
    suffix = "W" if parameter == "H" else parameter
    return {"max": f"W{suffix}", "mean": f"S{suffix}", "min": f"N{suffix}"}


@dataclass
class PeriodValues(JsonResultMixin):
    """First-degree values of one hydrological year or half-year.

    Attributes
    ----------
    min, mean, max : float or None
        The lowest, mean and highest value (``None`` when unknown).
    min_date, max_date : str or None
        ISO date of the lowest and highest value (its first day).
    days_with_data : int or None
        Days with a value (``None`` for published values).
    days : int or None
        Calendar days of the period (``None`` for published values).
    """

    min: float | None
    mean: float | None
    max: float | None
    min_date: str | None
    max_date: str | None
    days_with_data: int | None
    days: int | None


@dataclass
class FirstDegreeValues(JsonResultMixin):
    """First-degree values of one hydrological year and of its half-years.

    Attributes
    ----------
    year : int
        Hydrological year, named after the calendar year in which it ends.
    winter, summer, annual : PeriodValues
        The winter half-year (XI-IV), the summer half-year (V-X) and the year.
    """

    year: int
    winter: PeriodValues
    summer: PeriodValues
    annual: PeriodValues


@dataclass
class SecondDegreeValues(JsonResultMixin):
    """Second-degree values of one part of the hydrological year over the years.

    Each value is ``None`` (``NaN``) when no year has the first-degree value it is
    taken of. The keys are those of :class:`CharacteristicValues`.
    """

    wwx: float
    swx: float
    zwx: float
    nwx: float
    wsx: float
    ssx: float
    zsx: float
    nsx: float
    wnx: float
    snx: float
    znx: float
    nnx: float
    period_years: int


@dataclass
class PartialYearExtreme(JsonResultMixin):
    """An extreme of the period that lies in a year without that annual value.

    Attributes
    ----------
    part : {"annual", "winter", "summer"}
        The second-degree values it belongs to: the year's or a half-year's.
    key : {"wwx", "nnx"}
        The highest or the lowest value of the period.
    label : str
        Its Polish name (:func:`characteristic_labels`), e.g. ``WWQ``.
    value : float
        The value.
    date : str or None
        ISO date of the value; ``None`` where the half-year file gives none.
    year : int
        The hydrological year it lies in.
    """

    part: str
    key: str
    label: str
    value: float
    date: str | None
    year: int


@dataclass(frozen=True)
class HalfYearPart(JsonResultMixin):
    """Published values of one half-year, one item per year of :class:`HalfYearValues`.

    Attributes
    ----------
    min, mean, max : NDArray[np.float64]
        The half-year's lowest, mean and highest value; ``NaN`` where missing.
    min_dates, max_dates : tuple of str or None
        ISO dates of the lowest and highest value; ``None`` where missing.
    """

    min: NDArray[np.float64]
    mean: NDArray[np.float64]
    max: NDArray[np.float64]
    min_dates: tuple[str | None, ...]
    max_dates: tuple[str | None, ...]


@dataclass(frozen=True)
class HalfYearValues(JsonResultMixin):
    """IMGW-PIB's half-year and annual characteristics of one variable.

    Attributes
    ----------
    years : NDArray[np.int64]
        Hydrological years, ascending.
    winter, summer : HalfYearPart
        The values of the winter (XI-IV) and the summer (V-X) half-year.
    annual_mean : NDArray[np.float64]
        The published annual mean of each year; ``NaN`` where missing.
    unit : str or None
        The unit of the values as their file declares it (``m3/s`` of ``Q_min
        [m3/s]``); ``None`` when it declares none.
    """

    years: NDArray[np.int64]
    winter: HalfYearPart
    summer: HalfYearPart
    annual_mean: NDArray[np.float64]
    unit: str | None = None

    def select(self, first_year: int | None, last_year: int | None) -> HalfYearValues:
        """Return the years from ``first_year`` to ``last_year`` (bounds optional)."""
        keep = np.ones(self.years.size, dtype=bool)
        if first_year is not None:
            keep &= self.years >= first_year
        if last_year is not None:
            keep &= self.years <= last_year
        rows = np.flatnonzero(keep).tolist()

        def part(values: HalfYearPart) -> HalfYearPart:
            return HalfYearPart(
                values.min[keep],
                values.mean[keep],
                values.max[keep],
                tuple(values.min_dates[row] for row in rows),
                tuple(values.max_dates[row] for row in rows),
            )

        return HalfYearValues(
            self.years[keep],
            part(self.winter),
            part(self.summer),
            self.annual_mean[keep],
            self.unit,
        )


@dataclass
class CharacteristicValues(JsonResultMixin):
    """Characteristic values of the first and second degree (Polish system).

    The second-degree values of the year are the twelve top-level keys. The highest and
    the lowest value of the period (``wwx``, ``nnx``) are taken of all its days, the
    other ten of the annual values of its years.

    Attributes
    ----------
    wwx : float
        Highest value of the period, also of a year that has no annual maximum.
    swx : float
        Mean of annual maxima.
    zwx : float
        Median of annual maxima.
    nwx : float
        Minimum of annual maxima.
    wsx : float
        Maximum of annual means.
    ssx : float
        Mean of annual means.
    zsx : float
        Median of annual means.
    nsx : float
        Minimum of annual means.
    wnx : float
        Maximum of annual minima.
    snx : float
        Mean of annual minima.
    znx : float
        Median of annual minima.
    nnx : float
        Lowest value of the period, also of a year that has no annual minimum.
    period_years : int
        Number of hydrological years of ``years``.
    parameter : str
        Parameter type: ``"Q"`` (flow), ``"H"`` (stage) or ``"T"`` (water
        temperature).
    labels : dict
        Polish name of each second-degree key (:func:`characteristic_labels`).
    first_degree_labels : dict
        Polish names of the first-degree ``max``, ``mean`` and ``min``.
    source : {"daily", "half_years"}
        A daily series, or IMGW-PIB's published half-year characteristics.
    first_year, last_year : int or None
        First and last hydrological year with a value.
    winter, summer : SecondDegreeValues or None
        Second-degree values of the winter (XI-IV) and summer (V-X) half-years.
    years : list of FirstDegreeValues
        First-degree values of every hydrological year the second degree is taken of,
        in order.
    incomplete_years : list of int
        Years of ``years`` with a day without a value (a daily series); their extremes
        are in the values above and may be milder than the true ones.
    years_with_missing_days : list of statystyk.YearDays
        The same years with their days with a value.
    short_years : list of int
        Years with fewer than ``min_year_days`` days with a value (a daily series), left
        out as the cut ones.
    cut_years : list of int
        Years that the record begins or ends inside (a daily series), left out of
        ``years`` and of every value above but the highest and the lowest of the period.
    partial_year_extremes : list of PartialYearExtreme
        The highest and lowest values above (``wwx``, ``nnx`` of the year and the
        half-years) that lie in a year without that annual value: a cut or a short
        year, or a year of which the half-year file has one half-year only.
    unit : str or None
        The unit of the values, the one their input declares (``stats
        characteristic`` sets it); ``None`` when it is not known.
    """

    wwx: float
    swx: float
    zwx: float
    nwx: float
    wsx: float
    ssx: float
    zsx: float
    nsx: float
    wnx: float
    snx: float
    znx: float
    nnx: float
    period_years: int
    parameter: str
    labels: dict[str, str] = field(default_factory=dict)
    first_degree_labels: dict[str, str] = field(default_factory=dict)
    source: str = "daily"
    first_year: int | None = None
    last_year: int | None = None
    winter: SecondDegreeValues | None = None
    summer: SecondDegreeValues | None = None
    years: list[FirstDegreeValues] = field(default_factory=list)
    incomplete_years: list[int] = field(default_factory=list)
    cut_years: list[int] = field(default_factory=list)
    partial_year_extremes: list[PartialYearExtreme] = field(default_factory=list)
    years_with_missing_days: list[YearDays] = field(default_factory=list)
    short_years: list[int] = field(default_factory=list)
    unit: str | None = None


def _period_values(
    values: NDArray[np.float64], dates: NDArray[np.datetime64], days: int
) -> PeriodValues:
    """First-degree values of the days of one period (all with a value)."""
    if values.size == 0:
        return PeriodValues(None, None, None, None, None, 0, days)
    low = int(np.argmin(values))
    high = int(np.argmax(values))
    return PeriodValues(
        min=float(values[low]),
        mean=float(np.mean(values)),
        max=float(values[high]),
        min_date=str(dates[low]),
        max_date=str(dates[high]),
        days_with_data=int(values.size),
        days=days,
    )


def _statistics(known: Sequence[float | None]) -> tuple[float, float, float, float]:
    """Highest, mean, median and lowest of the known values; NaN without one."""
    numbers = np.array([value for value in known if value is not None], dtype=float)
    if numbers.size == 0:
        return (np.nan, np.nan, np.nan, np.nan)
    return (
        float(numbers.max()),
        float(numbers.mean()),
        float(np.median(numbers)),
        float(numbers.min()),
    )


def _second_degree(periods: Sequence[PeriodValues]) -> dict[str, float]:
    """Return the twelve second-degree values of the first-degree values."""
    out: dict[str, float] = {}
    for letter, name in (("w", "max"), ("s", "mean"), ("n", "min")):
        high, mean, median, low = _statistics([getattr(item, name) for item in periods])
        out[f"w{letter}x"] = high
        out[f"s{letter}x"] = mean
        out[f"z{letter}x"] = median
        out[f"n{letter}x"] = low
    return out


def _half_year_degree(periods: Sequence[PeriodValues]) -> SecondDegreeValues:
    known = sum(
        1
        for item in periods
        if item.min is not None or item.mean is not None or item.max is not None
    )
    return SecondDegreeValues(**_second_degree(periods), period_years=known)


def _take_partial_years(
    degree: CharacteristicValues | SecondDegreeValues,
    part: Literal["annual", "winter", "summer"],
    rows: Sequence[FirstDegreeValues],
    labels: dict[str, str],
) -> list[PartialYearExtreme]:
    """Widen ``wwx`` and ``nnx`` of ``degree`` to the values of partial years.

    ``rows`` hold what is known of the years without an annual value; returns the
    extremes that come from them. An equal value of a year of its own keeps its place.
    """
    taken: list[PartialYearExtreme] = []
    for key, name, sign in (("wwx", "max", 1.0), ("nnx", "min", -1.0)):
        for row in rows:
            values: PeriodValues = getattr(row, part)
            value = getattr(values, name)
            present = getattr(degree, key)
            if value is None or sign * value <= sign * present:
                continue
            setattr(degree, key, value)
            taken = [item for item in taken if item.key != key]
            date = getattr(values, f"{name}_date")
            taken.append(
                PartialYearExtreme(part, key, labels[key], value, date, row.year)
            )
    return taken


def _characteristic_result(
    rows: list[FirstDegreeValues],
    parameter: str,
    source: str,
    partial: Sequence[FirstDegreeValues],
    counted: UsableYears | None = None,
) -> CharacteristicValues:
    """Build the result of ``rows``; ``partial`` are the years without annual values.

    ``counted`` holds the days of the years of a daily series.
    """
    degree: dict[str, Any] = dict(_second_degree([row.annual for row in rows]))
    result = CharacteristicValues(
        **degree,
        period_years=len(rows),
        parameter=parameter,
        labels=characteristic_labels(parameter),
        first_degree_labels=first_degree_labels(parameter),
        source=source,
        first_year=rows[0].year,
        last_year=rows[-1].year,
        winter=_half_year_degree([row.winter for row in rows]),
        summer=_half_year_degree([row.summer for row in rows]),
        years=rows,
        unit=None,  # the values come without one; a command sets the series'
    )
    if counted is not None:
        gaps = counted.with_missing_days()
        result.years_with_missing_days = gaps
        result.incomplete_years = [item.year for item in gaps]
        result.cut_years = counted.years[counted.cut].tolist()
        result.short_years = counted.years[~counted.cut & ~counted.used].tolist()
    labels = result.labels
    result.partial_year_extremes = _take_partial_years(
        result, "annual", partial, labels
    )
    if source == "daily":  # a published half-year is whole or missing
        for part in ("winter", "summer"):
            result.partial_year_extremes += _take_partial_years(
                getattr(result, part), part, partial, labels
            )
    return result


def calculate_characteristic_values(
    daily_values: NDArray[np.float64],
    dates: NDArray[np.datetime64],
    parameter: str = "Q",
    *,
    min_year_days: int = MIN_YEAR_DAYS,
    cut_years: Sequence[int] | None = None,
) -> CharacteristicValues:
    """Calculate the characteristic values of the first and second degree.

    Groups the days with a value by hydrological year (1 November - 31 October) and
    half-year (winter XI-IV, summer V-X) and takes the minimum, mean and maximum of each
    (the first degree, with the first day of each extreme); the second degree is the
    highest, mean, median and lowest of the annual maxima, means and minima (WW, SW, ZW,
    NW ...) and likewise of each half-year's. A year that the record begins or ends
    inside has no annual value, its extremes are those of a season: it is left out with
    its half-years and listed in ``cut_years``. Only the highest and the lowest value of
    the period (WWQ, NNQ) are taken of all days, those of a cut year too, and
    ``partial_year_extremes`` lists the ones that lie there. A year inside the record
    with days without a value takes part with the days it has when they are at least
    ``min_year_days`` (``years_with_missing_days`` gives them); with fewer it is left
    out as a cut one (``short_years``).

    Parameters
    ----------
    daily_values : NDArray[np.float64]
        Daily flow, stage or water temperature values; ``NaN`` is a missing value.
    dates : NDArray
        Corresponding dates (dtype datetime64[D]).
    parameter : str, optional
        Parameter identifier, ``"Q"``, ``"H"`` or ``"T"``, by default ``"Q"``; it
        names the labels.
    min_year_days : int, optional
        The least number of days with a value of a year that has annual values, 1 to
        366, by default 300, which is wider than the limits in use (ADR-0087); 366 asks
        for every day, as IMGW-PIB does for its characteristics.
    cut_years : sequence of int, optional
        The hydrological years the record cuts, when the values are chosen years of a
        longer record; by default the first year unless its first day with a value is
        1 November, and the last unless its last one is 31 October.

    Returns
    -------
    CharacteristicValues
        Computed characteristic values.

    Raises
    ------
    InvalidParameterError
        If arrays are empty, have mismatched lengths or hold no value.
    CalculationError
        If no year has annual values (``details.reason`` ``no_whole_year``).

    Notes
    -----
    SWQ is the mean of annual maxima, NOT the mean of half-year maxima.

    These are not IMGW-PIB's characteristic values. IMGW-PIB takes the extremes of
    a half-year and year from all observations (Rocznik Hydrologiczny 2022, p. 7)
    and publishes none for a period with a break in observations; here the extremes
    are those of the daily values and a year with some days missing stays.
    The maxima are as a rule lower and the minima higher than IMGW-PIB's (Kłodzko
    150160180, hydrological year 2010: WQ 96.0 against 145 m³/s, winter WQ 62.6
    against 77.4 m³/s, NQ 4.93 against 4.17 m³/s), while the means agree (19.14
    against 19.1 m³/s). IMGW-PIB's values come from its half-year file
    (:func:`characteristic_values_from_half_years`).
    """
    if len(daily_values) == 0 or len(dates) == 0:
        raise InvalidParameterError("Input arrays must not be empty.")
    if len(daily_values) != len(dates):
        raise InvalidParameterError(
            f"Arrays must have the same length: "
            f"daily_values has {len(daily_values)}, "
            f"dates has {len(dates)}."
        )
    values = np.asarray(daily_values, dtype=np.float64)
    days = np.asarray(dates).astype("datetime64[D]")
    known = np.isfinite(values)
    if not known.any():
        raise InvalidParameterError("The series has no value.")
    values, days = values[known], days[known]
    counted = days_of_usable_years(
        days, min_year_days=min_year_days, cut_years=cut_years
    )

    hydro_years = hydrological_year(days)
    months = days.astype("datetime64[M]").astype(np.int64) % 12 + 1
    in_summer = (months >= SUMMER_FIRST_MONTH) & (months < FIRST_MONTH)
    rows: list[FirstDegreeValues] = []
    partial: list[FirstDegreeValues] = []
    for year, used in zip(counted.years.tolist(), counted.used.tolist(), strict=True):
        start = hydrological_year_start(year)
        middle = np.datetime64(f"{year:04d}-{SUMMER_FIRST_MONTH:02d}-01", "D")
        winter_days = int((middle - start).astype(np.int64))
        summer_days = int((hydrological_year_start(year + 1) - middle).astype(np.int64))
        mine = hydro_years == year
        winter = mine & ~in_summer
        summer = mine & in_summer
        row = FirstDegreeValues(
            year=int(year),
            winter=_period_values(values[winter], days[winter], winter_days),
            summer=_period_values(values[summer], days[summer], summer_days),
            annual=_period_values(values[mine], days[mine], winter_days + summer_days),
        )
        (rows if used else partial).append(row)
    return _characteristic_result(rows, parameter, "daily", partial, counted)


def _published(part: HalfYearPart, at: int) -> PeriodValues:
    def number(value: float) -> float | None:
        return float(value) if np.isfinite(value) else None

    return PeriodValues(
        min=number(part.min[at]),
        mean=number(part.mean[at]),
        max=number(part.max[at]),
        min_date=part.min_dates[at],
        max_date=part.max_dates[at],
        days_with_data=None,
        days=None,
    )


def _one_half_year(winter: PeriodValues, summer: PeriodValues) -> PeriodValues | None:
    """Return the extremes of a year known of one half-year only, None without one."""
    if (winter.max is None) == (summer.max is None):
        high = PeriodValues(None, None, None, None, None, None, None)
    else:
        high = summer if winter.max is None else winter
    if (winter.min is None) == (summer.min is None):
        low = PeriodValues(None, None, None, None, None, None, None)
    else:
        low = summer if winter.min is None else winter
    if high.max is None and low.min is None:
        return None
    return PeriodValues(
        min=low.min,
        mean=None,
        max=high.max,
        min_date=low.min_date,
        max_date=high.max_date,
        days_with_data=None,
        days=None,
    )


def characteristic_values_from_half_years(
    half_years: HalfYearValues, parameter: str = "Q"
) -> CharacteristicValues:
    """Characteristic values from IMGW-PIB's published half-year characteristics.

    The half-years keep their published minimum, mean and maximum with their dates.
    The annual maximum is the larger of the two half-year maxima (the winter one when
    they are equal), the annual minimum the smaller of the minima, both with their
    date and unknown when a half-year is missing; the annual mean is the published
    one. The second degree is taken of these values as for a daily series (each from
    the years that have the value; the highest and the lowest value of the period from
    every half-year). Years without any value are left out.

    Parameters
    ----------
    half_years : HalfYearValues
        The published values of one variable.
    parameter : str, optional
        ``"Q"``, ``"H"`` or ``"T"``, by default ``"Q"``; it names the labels.

    Returns
    -------
    CharacteristicValues
        The characteristic values, ``source="half_years"``; the first-degree
        ``days_with_data`` and ``days`` are ``None``.

    Raises
    ------
    InvalidParameterError
        If no year has a value.
    """
    rows: list[FirstDegreeValues] = []
    partial: list[FirstDegreeValues] = []
    for at, year in enumerate(half_years.years.tolist()):
        winter = _published(half_years.winter, at)
        summer = _published(half_years.summer, at)
        high: tuple[float | None, str | None] = (None, None)
        low: tuple[float | None, str | None] = (None, None)
        if winter.max is not None and summer.max is not None:
            pick = winter if winter.max >= summer.max else summer
            high = (pick.max, pick.max_date)
        if winter.min is not None and summer.min is not None:
            pick = winter if winter.min <= summer.min else summer
            low = (pick.min, pick.min_date)
        mean = half_years.annual_mean[at]
        annual = PeriodValues(
            min=low[0],
            mean=float(mean) if np.isfinite(mean) else None,
            max=high[0],
            min_date=low[1],
            max_date=high[1],
            days_with_data=None,
            days=None,
        )
        parts = (winter, summer, annual)
        if all(
            item.min is None and item.mean is None and item.max is None
            for item in parts
        ):
            continue
        rows.append(FirstDegreeValues(int(year), winter, summer, annual))
        one = _one_half_year(winter, summer)
        if one is not None:
            partial.append(FirstDegreeValues(int(year), winter, summer, one))
    if not rows:
        raise InvalidParameterError("The half-year characteristics hold no value.")
    return _characteristic_result(rows, parameter, "half_years", partial)


class HalfYearLeftOut(NamedTuple):
    """A hydrological year with the value of one half-year only.

    Attributes
    ----------
    year : int
        The hydrological year.
    value : float
        The maximum (minimum) of its known half-year.
    date : str
        ISO date of ``value``; where the file gives none, the ISO 8601 interval of the
        half-year (``"2018-11-01/2019-04-30"``).
    """

    year: int
    value: float
    date: str


class HalfYearExtremes(NamedTuple):
    """Annual maxima or minima of the years that have both half-year values.

    Attributes
    ----------
    years : NDArray[np.int64]
        Hydrological years with the winter and the summer value, ascending.
    values : NDArray[np.float64]
        The larger of the half-year maxima (the smaller of the minima) of each year.
    dates : tuple of str or None
        ISO date of each value, from the half-year it comes from; ``None`` where the
        file gives none.
    left_out : tuple of HalfYearLeftOut
        The years with the value of one half-year only, ascending.
    """

    years: NDArray[np.int64]
    values: NDArray[np.float64]
    dates: tuple[str | None, ...]
    left_out: tuple[HalfYearLeftOut, ...]

    @property
    def incomplete_years(self) -> list[int]:
        """List of int: the hydrological years left out, in ascending order."""
        return [item.year for item in self.left_out]


def _known_half(
    year: int, winter: bool, value: float, date: str | None
) -> HalfYearLeftOut:
    """Return the year left out with the value of its winter or its summer."""
    if date is None:
        date = (
            f"{year - 1}-11-01/{year}-04-30" if winter else f"{year}-05-01/{year}-10-31"
        )
    return HalfYearLeftOut(year, value, date)


def annual_extremes_from_half_years(
    half_years: HalfYearValues, kind: Literal["max", "min"]
) -> HalfYearExtremes:
    """Annual extremes of IMGW-PIB's half-year characteristics.

    The annual maximum is the larger of the winter (XI-IV) and the summer (V-X)
    maximum, the winter one when they are equal; the annual minimum the smaller of
    the minima. A year needs both half-year values: with one only, its annual
    extreme is unknown (the other half-year may hold it), so the year is left out and
    given in ``left_out`` with the value it has. These are the annual values of
    :func:`characteristic_values_from_half_years`.

    Parameters
    ----------
    half_years : HalfYearValues
        The published values of one variable.
    kind : {"max", "min"}
        Annual maxima or minima.

    Returns
    -------
    HalfYearExtremes
        The years with both half-years, their extremes and dates, and the years
        with one half-year only.

    Raises
    ------
    InvalidParameterError
        If ``kind`` is not ``"max"`` or ``"min"``.
    """
    if kind not in ("max", "min"):
        raise InvalidParameterError(
            f"kind must be 'max' or 'min', got {kind!r}",
            details={"option": "kind", "reason": "not_allowed", "value": str(kind)},
        )
    winter, summer = half_years.winter, half_years.summer
    if kind == "max":
        first, second = winter.max, summer.max
        first_dates, second_dates = winter.max_dates, summer.max_dates
        pick_first = first >= second
    else:
        first, second = winter.min, summer.min
        first_dates, second_dates = winter.min_dates, summer.min_dates
        pick_first = first <= second
    known_first, known_second = np.isfinite(first), np.isfinite(second)
    both = known_first & known_second
    rows = np.flatnonzero(both).tolist()
    return HalfYearExtremes(
        years=half_years.years[both].astype(np.int64),
        values=np.where(pick_first, first, second)[both].astype(np.float64),
        dates=tuple(
            first_dates[row] if pick_first[row] else second_dates[row] for row in rows
        ),
        left_out=tuple(
            _known_half(
                int(half_years.years[row]),
                bool(known_first[row]),
                float(first[row] if known_first[row] else second[row]),
                first_dates[row] if known_first[row] else second_dates[row],
            )
            for row in np.flatnonzero(known_first ^ known_second).tolist()
        ),
    )


SPECS: Final[tuple[FormulaSpec, ...]] = ()
"""The module has no Tier A formula (CMP-1.1): see :data:`TIER_B`."""

_ROCZNIK: Final = Source(
    citation="IMGW-PIB (2023). Rocznik Hydrologiczny 2022",
    locator="pp. 5-8: WQ, SQ, NQ the largest, mean and smallest value of a month, of "
    "the half-years Zima XI-IV and Lato V-X and of the year Rok XI-X; WWQ, SWQ, SSQ, "
    "SNQ, NNQ of a period; 'Wartości ekstremalne opracowane zostały na podstawie "
    "wszystkich dostępnych pomiarów i obserwacji' (p. 7)",
    url="https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/Roczniki/"
    "Rocznik%20hydrologiczny/Rocznik%20Hydrologiczny%202022.pdf",
)
_POLR: Final = Source(
    citation="IMGW-PIB, public hydrological data: POLR_publiczne_format.txt (file of "
    "2026-04-29)",
    locator="PLWSKP 13 winter half-year XI-IV, 14 summer half-year V-X, 15 year; "
    "PLWSKEX 1 minimum, 2 mean, 3 maximum; a value 99999.999 or NULL is a break in "
    "observations",
    url="https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/"
    "dane_hydrologiczne/polroczne_i_roczne/POLR_publiczne_format.txt",
)
_SUMMER_FIRST_MONTH: Final = Constant(
    name="summer_first_month",
    value=Fraction(SUMMER_FIRST_MONTH),
    unit="month",
    source=_ROCZNIK,
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="characteristic_first_degree",
        function="hydrolog.statistics.characteristic.calculate_characteristic_values",
        definition="The first degree of each hydrological year and of its half-years "
        "from a daily series: the minimum, mean and maximum of the days with a value, "
        "each extreme dated by the first day it occurs.",
        convention="Winter XI-IV, summer V-X, year XI-X. The extremes are those of "
        "the daily values, as a rule milder than IMGW-PIB's extremes of all "
        "observations (Kłodzko 2010: WQ 96.0 against 145 m3/s). A year without annual "
        "values (days_of_usable_years) is left out with its half-years: cut by the "
        "record (cut_years) or with too few days (short_years). A year with some days "
        "missing stays with the days it has, given in years_with_missing_days. "
        "IMGW-PIB publishes no characteristic of any of them.",
        source=_ROCZNIK,
        constants=(_SUMMER_FIRST_MONTH,),
    ),
    TierBSpec(
        name="characteristic_second_degree",
        function="hydrolog.statistics.characteristic.calculate_characteristic_values",
        definition="The second degree of the year and of each half-year: the highest "
        "(W), mean (S), median (Z) and lowest (N) over the years of the first-degree "
        "maxima, means and minima, each of the years that have it. WWQ and NNQ are the "
        "highest and the lowest value of the whole period, of all its days.",
        convention="The yearbook (p. 6) calls WWW and NNW the largest and the "
        "smallest value in the period, and SWW, SSW and SNW means of the annual ones: "
        "a flood of a year left out happened and counts in WWQ, but that year has no "
        "annual maximum for SWQ. An extreme that lies in a year without the annual "
        "value (a cut or a short year, or one with one published half-year) is listed "
        "in partial_year_extremes. SWQ is the mean of the annual maxima, never of the "
        "pooled half-year maxima; the medians (ZWQ, ZSQ, ZNQ) and WSQ, NSQ, WNQ, NWQ "
        "follow the pattern of Byczkowski (1996, author-provided); W, S, N of a stage "
        "are WWW ... NNW and of water temperature WWT ... NNT.",
        source=_ROCZNIK,
    ),
    TierBSpec(
        name="characteristic_from_half_years",
        function="hydrolog.statistics.characteristic."
        "characteristic_values_from_half_years",
        definition="The first degree from IMGW-PIB's published half-year "
        "characteristics: the half-years keep their minimum, mean and maximum with "
        "dates; the annual maximum is the larger of the half-year maxima and the "
        "annual minimum the smaller of the minima, with that half-year's date; the "
        "annual mean is the published one.",
        convention="The winter value on a tie; an annual extreme with a half-year "
        "missing (a break in observations) is unknown; a year without any value is "
        "left out; the second degree as from a daily series, WWQ and NNQ from every "
        "half-year.",
        source=_POLR,
    ),
    TierBSpec(
        name="half_year_annual_extremes",
        function="hydrolog.statistics.characteristic.annual_extremes_from_half_years",
        definition="The annual maxima (minima) of IMGW-PIB's half-year "
        "characteristics: the larger (smaller) of the winter and the summer value of "
        "each year that has both.",
        convention="The winter value on a tie, dated from its half-year; a year with "
        "one half-year only is left out and named in incomplete_years.",
        source=_POLR,
    ),
)
"""The characteristic values of the module (CMP-2.2)."""
