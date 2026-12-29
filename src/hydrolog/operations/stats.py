"""Operations of the group ``stats``: statistics of hydrological series.

Characteristic values, runoff volumes, the flow regime, baseflow, low-flow frequency
and sequences. Every operation loads its series from inline values or from a file
(:func:`hydrolog.catalog.inputs.load_series`), drops missing values with a notice or
keeps them as gaps in the record, and composes the classes of
:mod:`hydrolog.statistics`; the library's own warnings (short series, ...) become the
notices of the returned :class:`~szkarpawa.OperationOutput`. The functions are
re-exported by :mod:`hydrolog.operations`.

Years are the Polish hydrological years (1 November - 31 October, named after the
calendar year in which they end), the same convention as
:func:`hydrolog.statistics.calculate_characteristic_values`. ``years`` chooses
the hydrological years of a daily series (by default the whole record); a result that
describes the period as a whole carries the notice ``short_reference_period`` when it
has fewer than 30 years with values.

A hydrological year of a daily series has annual values when at least ``min_year_days``
of its days have one, unless the record begins or ends inside it (ADR-0087, Statystyk's
rule: :func:`statystyk.usable_years`). ``stats characteristic``, ``stats low-flow``, the
threshold SNQ of ``stats low-flow-sequences`` and ``stats regime`` leave the other years
out and name them (``record_cuts_years``, ``short_years_left_out``), and name the years
used with missing days (``years_with_missing_days``). A calendar-year export loses its
first and last hydrological year.
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
from numpy.typing import NDArray
from statystyk import (
    MIN_YEAR_DAYS,
    AnnualExtremes,
    LowFlowEmpiricalFrequency,
    YearDays,
    compute_non_exceedance_positions,
    confidence_levels,
    exceedance_values,
    hydrological_year,
)
from szkarpawa import (
    JsonResultMixin,
    Notice,
    OperationOutput,
    capture_warnings,
    check_work,
    cite,
    year_bounds,
)

from hydrolog.catalog.inputs import (
    HydroVariable,
    Series,
    load_half_years,
    load_series,
    to_unit,
)
from hydrolog.catalog.notices import notice
from hydrolog.exceptions import CalculationError, HydrologError, InvalidParameterError
from hydrolog.operations._analysis import (
    check_choice,
    check_open_unit_interval,
    cut_years_of,
    extremes_of_years,
    half_year_notices,
    in_years,
    load_valid_series,
    reference_period_notices,
    require_count,
    require_values,
    select_years,
    year_notices,
)
from hydrolog.operations._common import forbid_options
from hydrolog.statistics import (
    BaseflowSeparation,
    CharacteristicValues,
    FlowRegime,
    HalfYearExtremes,
    HalfYearValues,
    LowFlowAnalysis,
    LowFlowFrequencyResult,
    RunoffVolumes,
    annual_extremes_from_half_years,
    baseflow_separation,
    calculate_characteristic_values,
    characteristic_values_from_half_years,
    fit_fisher_tippett_minima,
    flow_regime,
    runoff_volumes,
)
from hydrolog.statistics._hydrological_year import (
    days_of_usable_years,
    on_daily_calendar,
)
from hydrolog.statistics.baseflow import (
    BASEFLOW_ALPHA,
    BASEFLOW_PASSES,
    MIN_SPAN_DAYS,
)
from hydrolog.statistics.baseflow import (
    MIN_YEAR_DAYS as BASEFLOW_MIN_YEAR_DAYS,
)
from hydrolog.statistics.volumes import DAY_SECONDS

__all__ = [
    "DEFAULT_RETURN_PERIODS",
    "LowFlowEvent",
    "LowFlowFrequencyAnalysis",
    "LowFlowSequencesResult",
    "LowFlowYear",
    "stats_baseflow",
    "stats_characteristic",
    "stats_low_flow",
    "stats_low_flow_sequences",
    "stats_regime",
    "stats_runoff_volume",
]

DEFAULT_RETURN_PERIODS: tuple[float, ...] = (
    2.0,
    5.0,
    10.0,
    20.0,
    50.0,
    100.0,
    500.0,
    1000.0,
)
"""Return periods [years] used when none are given (the library default)."""

# Three parameters cannot be estimated from fewer than three annual values; the
# maximum likelihood of the low-flow fit needs more values than parameters.
_MIN_ANNUAL_VALUES = 3
_MIN_ANNUAL_MINIMA = 4
_NUMERIC_WARNINGS: tuple[type[Warning], ...] = (UserWarning, RuntimeWarning)
_DEFAULT_EXCEEDANCE_PERCENT = 70.0  # stats low-flow-sequences, threshold "exceedance"


# --- results --------------------------------------------------------------------------


@dataclass
class LowFlowFrequencyAnalysis(JsonResultMixin):
    """Low-flow frequency analysis of annual minima.

    Attributes
    ----------
    n_years : int
        Number of annual minima the distribution was fitted to: hydrological years of a
        daily series that count (``min_year_days``), or years of the half-year file with
        both half-years.
    hydrological_years : list of int
        Hydrological year of every annual minimum.
    annual_minima : list of float
        Annual minima in the unit of the series, one per year.
    fisher_tippett : LowFlowFrequencyResult
        Fitted Fisher-Tippett distribution of smallest values (GEV for minima):
        parameters, low-flow quantiles for the return periods and K-S statistics.
    empirical : LowFlowEmpiricalFrequency
        Empirical non-exceedance frequency of the annual minima (Weibull plotting
        positions): ``values_ascending``, ``non_exceedance_probabilities``
        ``F = m / (n + 1)`` and ``return_periods`` ``T = 1 / F``, in the same
        convention as ``fisher_tippett`` (the deepest low flow has the smallest
        ``F`` and the longest ``T``).
    incomplete_years : list of int
        Hydrological years left out: of a daily series, because the record cuts them or
        they have fewer than ``min_year_days`` days with a value; of the half-year
        file, because one half-year has no minimum (empty when none was).
    years_with_missing_days : list of statystyk.YearDays
        The years used that have days without a value, and their days with one.
    source : str
        Where the annual minima come from: ``"daily"`` (a daily series) or
        ``"half_years"`` (IMGW-PIB's half-year file).
    unit : str or None
        The unit of the minima and the quantiles, the one the series or the
        half-year file declares (``m3/s`` of ``Q [m3/s]``); ``None`` when it declares
        none.
    """

    n_years: int
    hydrological_years: list[int]
    annual_minima: list[float]
    fisher_tippett: LowFlowFrequencyResult
    empirical: LowFlowEmpiricalFrequency
    incomplete_years: list[int] = field(default_factory=list)
    years_with_missing_days: list[YearDays] = field(default_factory=list)
    source: str = "daily"
    unit: str | None = None


@dataclass
class LowFlowEvent(JsonResultMixin):
    """One low-flow (drought) sequence of a daily series.

    Attributes
    ----------
    start_date, end_date : str
        First and last day of the sequence (ISO ``YYYY-MM-DD``, inclusive).
    start_index, end_index : int
        Zero-based positions of those days in the series of the period.
    duration_days : int
        Length of the sequence [days], bridged gap days included.
    min_flow, mean_flow : float
        Minimum and mean of the series values inside the sequence (the days with a
        value), in the unit of the result.
    deficit_volume : float
        Sum of ``threshold - value`` over the days below the threshold, in the unit of
        the result times days.
    missing_days : int
        Days of the sequence without a value.
    deficit_volume_m3 : float or None
        The deficit as a volume, ``deficit_volume`` times 86,400 s [m³], for a
        discharge series (``parameter="Q"``, in m³/s); ``None`` for stages.
    hydrological_year : int
        Hydrological year of the first day; the yearly summary counts the sequence
        there.
    open_start, open_end : bool
        The day before the first (after the last) has no value: the sequence may
        have begun earlier (lasted longer).
    """

    start_date: str
    end_date: str
    start_index: int
    end_index: int
    duration_days: int
    min_flow: float
    mean_flow: float
    deficit_volume: float
    missing_days: int = 0
    deficit_volume_m3: float | None = None
    hydrological_year: int | None = None
    open_start: bool = False
    open_end: bool = False


@dataclass
class LowFlowYear(JsonResultMixin):
    """Low-flow sequences that start in one hydrological year.

    Attributes
    ----------
    year : int
        Hydrological year.
    n_events : int
        Sequences that start in the year.
    duration_days : int
        Their total duration [days] (a sequence may reach into the next year).
    max_duration_days : int
        Duration of the longest of them; 0 without one.
    deficit : float
        Sum of their deficits, in the unit of the result times days.
    deficit_volume_m3 : float or None
        The same as a volume [m³] for discharge (``None`` for stages).
    missing_days : int
        Days of the year without a value, within the period of the series.
    """

    year: int
    n_events: int
    duration_days: int
    max_duration_days: int
    deficit: float
    deficit_volume_m3: float | None
    missing_days: int


@dataclass
class LowFlowSequencesResult(JsonResultMixin):
    """Low-flow sequences of a daily series (threshold level method).

    Attributes
    ----------
    threshold : float
        Threshold used, in ``unit``.
    min_duration_days : int
        Shortest sequence reported [days].
    max_gap_days : int
        Gaps shorter than this many days between two runs below the threshold are
        bridged.
    n_days : int
        Calendar days of the series, from its first to its last date.
    n_events : int
        Number of sequences found.
    total_deficit : float
        Sum of the deficits of all sequences.
    max_duration_days : int
        Duration of the longest sequence [days]; 0 without sequences.
    sequences : list of LowFlowEvent
        The sequences in time order.
    threshold_method : str
        Where the threshold comes from: ``"value"`` (given),
        ``"mean_annual_minimum"`` (SNQ or SNW of the period) or ``"exceedance"``
        (the value of the duration curve at ``exceedance_percent``).
    exceedance_percent : float or None
        The percentage of ``"exceedance"``; ``None`` for the other methods.
    parameter : str
        ``"Q"`` (discharge, deficits also in m³) or ``"H"`` (stage).
    first_year, last_year : int or None
        First and last hydrological year with a value.
    period_years : int
        Hydrological years with a value.
    n_missing_days : int
        Days of ``n_days`` without a value.
    total_deficit_volume_m3 : float or None
        ``total_deficit`` as a volume [m³] for discharge; ``None`` for stages.
    years : list of LowFlowYear
        Every hydrological year with a value, in order.
    threshold_years : list of int or None
        The hydrological years whose minima give the threshold
        ``"mean_annual_minimum"``; ``None`` for the other methods.
    unit : str or None
        The unit of the threshold, the flows and the deficits (per day): ``m3/s``
        for discharge, a series in another unit of discharge (``l/s``) converted to
        it; for a stage, the unit the series declares (``cm``), ``None`` when it
        declares none.
    """

    threshold: float
    min_duration_days: int
    max_gap_days: int
    n_days: int
    n_events: int
    total_deficit: float
    max_duration_days: int
    sequences: list[LowFlowEvent]
    threshold_method: str = "value"
    exceedance_percent: float | None = None
    parameter: str = "Q"
    first_year: int | None = None
    last_year: int | None = None
    period_years: int = 0
    n_missing_days: int = 0
    total_deficit_volume_m3: float | None = None
    years: list[LowFlowYear] = field(default_factory=list)
    threshold_years: list[int] | None = None
    unit: str | None = None


# --- helpers --------------------------------------------------------------------------


def _dates_of(series: Series) -> NDArray[np.datetime64]:
    """Dates of a series loaded with ``require_dates=True``."""
    if series.dates is None:
        raise InvalidParameterError(
            "The series has no dates",
            details={"option": "dates", "reason": "missing_option"},
        )
    return series.dates


def _return_periods(return_periods: Sequence[float]) -> NDArray[np.float64]:
    """Return periods as an array; each must be a finite number above 1 year."""
    problem = {
        "option": "return_periods_years",
        "reason": "out_of_range",
        "value": str(return_periods),
    }
    try:
        periods = np.asarray(return_periods, dtype=np.float64)
    except (TypeError, ValueError):
        periods = np.array([np.nan])
    if (
        periods.ndim != 1
        or periods.size == 0
        or not np.all(np.isfinite(periods))
        or np.any(periods <= 1.0)
    ):
        raise InvalidParameterError(
            "Option 'return_periods_years': must be a non-empty list of finite "
            "numbers greater than 1",
            details=problem,
        )
    return periods


_MAX_LISTED_YEARS = 10
# What a client of a server may ask for (szkarpawa.check_work)
_MAX_DAYS = 500_000  # the longest daily series has 92,000
_MAX_PASSES = 99  # Ladson et al. (2013) use 3 for days and 9 for hours

_YEAR_HINT = (
    "A hydrological year counts with a value on at least `min_year_days` days, unless "
    "the record begins or ends inside it; fill the gaps, provide a longer series or "
    "lower `min_year_days`."
)


def _require_years(
    extremes: AnnualExtremes, what: str, *, min_year_days: int, minimum: int
) -> None:
    """Require ``minimum`` hydrological years that count.

    Parameters
    ----------
    extremes : statystyk.AnnualExtremes
        Annual extremes of the years of the series.
    what : str
        Name of the analysis for the message.
    min_year_days : int
        The least number of days with a value of a year that counts.
    minimum : int
        Number of years required.

    Raises
    ------
    CalculationError
        If fewer are available (``details``: ``count``, ``minimum``, ``min_year_days``
        and, when years were left out, ``incomplete_years``).
    """
    count = len(extremes.years)
    if count >= minimum:
        return
    message = (
        f"{what} needs at least {minimum} hydrological years with annual values, got "
        f"{count}"
    )
    details: dict[str, Any] = {
        "count": count,
        "minimum": minimum,
        "min_year_days": min_year_days,
    }
    hint = "Provide a longer series."
    if extremes.left_out:
        listed = ", ".join(
            f"{item.year} ({item.days_with_data} of {item.days_in_year} days)"
            for item in extremes.left_out[:_MAX_LISTED_YEARS]
        )
        hidden = len(extremes.left_out) - _MAX_LISTED_YEARS
        more = f", and {hidden} more" if hidden > 0 else ""
        message += f"; years left out: {listed}{more}"
        details["incomplete_years"] = extremes.incomplete_years
        hint = _YEAR_HINT
    raise CalculationError(message, details=details, hint=hint)


def _partial_year_notices(values: CharacteristicValues) -> list[Notice]:
    """Return the notice of WWQ and NNQ that lie in a year without that annual value."""
    found = values.partial_year_extremes
    if not found:
        return []
    months = {"annual": "", "winter": " (XI-IV)", "summer": " (V-X)"}
    return [
        notice(
            "extremes_of_partial_years",
            extremes=[f"{item.label}{months[item.part]}" for item in found],
            years=sorted({item.year for item in found}),
        )
    ]


def _fit(what: str, fit: Callable[[], Any]) -> Any:
    """Run a fit; a numerical failure is a ``CalculationError``.

    Errors of Hydrolog itself pass unchanged (``InvalidParameterError`` is also a
    ``ValueError``, which would otherwise be reported as a numerical failure).
    """
    try:
        return fit()
    except HydrologError:
        raise
    except (ArithmeticError, ValueError, RuntimeError) as exc:
        raise CalculationError(
            f"Fitting {what} failed: {exc}",
            details={"fit": what},
            hint="Check the series for constant or implausible values.",
        ) from exc


# --- characteristic values and daily / monthly statistics -----------------------------

_PARAMETERS: tuple[str, ...] = ("Q", "H", "T")


def _half_years_of_period(
    half_year_file: str | os.PathLike[str] | None,
    half_years: Sequence[Mapping[str, Any]] | None,
    parameter: HydroVariable,
    first_year: int | None,
    last_year: int | None,
    **daily: object,
) -> HalfYearValues:
    """IMGW-PIB's half-year values of the period, of ``half_year_file`` or inline.

    ``half_years`` are the records of a JSON ``half_year_file``, read the same way
    (:func:`hydrolog.catalog.inputs.load_half_years`). ``daily`` holds the options of
    a daily series, which the half-years exclude.
    """
    option = "half_year_file" if half_year_file is not None else "half_years"
    given = [name for name, value in daily.items() if value is not None]
    if given:
        raise InvalidParameterError(
            f"Give either a daily series or {option!r}, not both",
            details={"option": option, "reason": "conflict", "given": given},
            hint=f"Remove the options of the daily series or {option}.",
        )
    whole = load_half_years(half_year_file, parameter, records=half_years)
    half = whole.select(first_year, last_year)

    def known(values: HalfYearValues) -> NDArray[np.bool_]:
        parts = (values.winter, values.summer)
        found = np.isfinite(values.annual_mean)
        for part in parts:
            found |= np.isfinite(part.min) | np.isfinite(part.mean)
            found |= np.isfinite(part.max)
        return found

    if not known(half).any():
        present = whole.years[known(whole)]
        raise CalculationError(
            f"The half-years ({option}) have no value of {parameter}"
            f"{in_years(first_year, last_year)}",
            details={
                "reason": "no_values_in_period",
                "first_year": first_year,
                "last_year": last_year,
                "available": (
                    [int(present.min()), int(present.max())] if present.size else None
                ),
            },
            hint="Choose another parameter or years that the half-years cover.",
        )
    return half


# The variables of the frequency commands' half-year file.
_FREQUENCY_PARAMETERS: tuple[str, ...] = ("Q", "H")


def _half_year_extremes(
    half_year_file: str | os.PathLike[str] | None,
    half_years: Sequence[Mapping[str, Any]] | None,
    parameter: HydroVariable,
    first_year: int | None,
    last_year: int | None,
    kind: Literal["max", "min"],
    **daily: object,
) -> tuple[HalfYearExtremes, str | None]:
    """Annual extremes of the years of the period with both half-year values.

    ``daily`` holds the options of a daily series, which the half-years exclude.
    Returns the extremes and the unit their file declares (``None`` without one).
    """
    half = _half_years_of_period(
        half_year_file, half_years, parameter, first_year, last_year, **daily
    )
    return annual_extremes_from_half_years(half, kind), half.unit


def stats_characteristic(
    *,
    values: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    half_year_file: str | os.PathLike[str] | None = None,
    half_years: Sequence[Mapping[str, Any]] | None = None,
    parameter: Literal["Q", "H", "T"] = "Q",
    years: str | None = None,
    min_year_days: int = MIN_YEAR_DAYS,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Characteristic values of the first and second degree (``stats characteristic``).

    Takes the minimum, mean and maximum of each hydrological year (1 November - 31
    October) and of its half-years (XI-IV, V-X) of the period, the first degree
    (``years`` lists the years used), and the highest, mean, median and lowest of each
    over the years, the second degree (WWQ ... NNQ for discharge, WWW ... NNW for the
    stage, WWT ... NNT for water temperature). The first degree comes from a daily
    series (:func:`hydrolog.statistics.calculate_characteristic_values`): the extremes
    of the daily values, without the years that the record begins or ends inside or that
    have fewer than ``min_year_days`` days with a value (only WWQ and NNQ, the highest
    and the lowest value of the period, are of all days), so that its maxima are as a
    rule lower and its minima higher than IMGW-PIB's, which come from all observations;
    or from IMGW-PIB's published half-year characteristics, whose annual maximum is the
    larger of the half-year maxima
    (:func:`hydrolog.statistics.characteristic_values_from_half_years`), the mode that
    gives IMGW-PIB's characteristic values.

    Parameters
    ----------
    values : sequence of float, optional
        Inline daily values in time order; needs ``dates``.
    dates : sequence of str, optional
        ISO dates ``YYYY-MM-DD``, strictly increasing, one per value.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series (instead of ``values`` and ``dates``).
    value_column : str, optional
        Column of ``input_file`` with the values.
    date_column : str, optional
        Column of ``input_file`` with the dates.
    half_year_file : str or os.PathLike, optional
        Obserwator's export of IMGW-PIB's half-year characteristics
        (``pl.imgw.hydro_semiannual``), instead of a daily series
        (:func:`hydrolog.catalog.inputs.load_half_years`).
    half_years : sequence of Mapping, optional
        The records of a JSON ``half_year_file`` inline, instead of it.
    parameter : {"Q", "H", "T"}, optional
        The variable: discharge ``"Q"``, stage ``"H"`` or water temperature ``"T"``,
        by default ``"Q"``. It names the labels and the columns of
        ``half_year_file`` or ``half_years``.
    years : str, optional
        The hydrological years of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    min_year_days : int, optional
        The least number of days with a value of a hydrological year of a daily series
        that has annual values, 1 to 366, by default 300, which is wider than the limits
        in use (ADR-0087); 366 asks for every day, as IMGW-PIB does. A year that the
        record begins or ends inside has none.
    attribution : list of str, optional
        Lines of the providers of the series (ADR-0028); the envelope carries them,
        with those of ``input_file`` or ``half_year_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~hydrolog.statistics.CharacteristicValues`; the notices
        report removed missing values, years left out because the record cuts them
        (``record_cuts_years``) or for too few days (``short_years_left_out``), years
        used with missing days (``years_with_missing_days``) and a period shorter than
        30 years (``short_reference_period``).

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent (a daily series with
        ``half_year_file`` or ``half_years``), ``parameter`` is not allowed,
        ``years`` are not one period or a value is no measurement of
        ``parameter`` (``gap_code``, ``outside_physical_range``).
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If every value is missing, the period has no value or none of its years has
        annual values (``details.reason`` ``no_whole_year``).
    """
    cite(attribution)
    first_year, last_year = year_bounds(years)
    check_choice("parameter", parameter, _PARAMETERS)
    notices: list[Notice]
    result: CharacteristicValues
    if half_year_file is not None or half_years is not None:
        half = _half_years_of_period(
            half_year_file,
            half_years,
            parameter,
            first_year,
            last_year,
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
        )
        result = characteristic_values_from_half_years(half, parameter)
        result.unit = half.unit
        notices = []
    else:
        series, notices = load_valid_series(
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
            require_dates=True,
            variable=parameter,
        )
        record, series = series, select_years(series, first_year, last_year)
        cut, cut_notices = cut_years_of(record, series)
        result = calculate_characteristic_values(
            series.values,
            _dates_of(series),
            parameter=parameter,
            min_year_days=min_year_days,
            cut_years=cut,
        )
        result.unit = series.unit
        notices += cut_notices
        notices += year_notices(
            short_years=result.short_years,
            with_missing_days=result.years_with_missing_days,
            used=result.period_years,
            min_year_days=min_year_days,
        )
    notices += _partial_year_notices(result)
    notices.extend(
        reference_period_notices(
            result.period_years, int(result.first_year or 0), int(result.last_year or 0)
        )
    )
    return OperationOutput(result, notices)


# --- low flows ------------------------------------------------------------------------


def stats_low_flow(
    *,
    values: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    half_year_file: str | os.PathLike[str] | None = None,
    half_years: Sequence[Mapping[str, Any]] | None = None,
    parameter: Literal["Q", "H"] = "Q",
    return_periods_years: Sequence[float] = DEFAULT_RETURN_PERIODS,
    years: str | None = None,
    min_year_days: int = MIN_YEAR_DAYS,
    confidence_level: float | Sequence[float] = 0.95,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Low-flow frequency analysis (``stats low-flow``).

    Takes the annual minima of the hydrological years of a daily series that count
    (``min_year_days``), or of IMGW-PIB's half-year characteristics (the smaller of the
    winter and summer minima of a year with both), fits the Fisher-Tippett distribution
    of smallest values (GEV for minima) to them and estimates the low-flow quantile of
    every return period: the value not exceeded once in ``T`` years, with non-exceedance
    probability ``1 / T`` (:class:`hydrolog.statistics.LowFlowAnalysis`; WMO No. 1029,
    2009; Tallaksen and van Lanen, 2004). The three parameters are estimated by maximum
    likelihood, which needs 4 annual minima. A discharge cannot be negative: a quantile
    of Q below 0 is null with the notice ``negative_quantiles`` (stages, ``parameter`` H
    of ``half_year_file``, keep theirs). The empirical block uses the same convention
    (ascending annual minima with non-exceedance probabilities ``F = m / (n + 1)`` and
    return periods ``T = 1 / F``).

    Parameters
    ----------
    values : sequence of float, optional
        Inline daily values in time order; needs ``dates``.
    dates : sequence of str, optional
        ISO dates ``YYYY-MM-DD``, strictly increasing, one per value.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series (instead of ``values`` and ``dates``).
    value_column : str, optional
        Column of ``input_file`` with the values.
    date_column : str, optional
        Column of ``input_file`` with the dates.
    half_year_file : str or os.PathLike, optional
        Obserwator's export of IMGW-PIB's half-year characteristics
        (``pl.imgw.hydro_semiannual``), instead of a daily series.
    half_years : sequence of Mapping, optional
        The records of a JSON ``half_year_file`` inline, instead of it.
    parameter : {"Q", "H"}, optional
        The variable of the half-years (their columns), by default ``"Q"``; a daily
        series is taken as discharges.
    return_periods_years : sequence of float, optional
        Return periods [years], each greater than 1, by default
        ``DEFAULT_RETURN_PERIODS``.
    years : str, optional
        The hydrological years of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    confidence_level : float or sequence of float, optional
        Confidence level of the intervals of the quantiles, in (0, 1), or a list of
        distinct levels, by default 0.95.
    min_year_days : int, optional
        The least number of days with a value of a hydrological year of a daily series
        that has annual values, 1 to 366, by default 300, which is wider than the
        limits in use (ADR-0087); 366 asks for every day. A year that the record
        begins or ends inside has none.
    attribution : list of str, optional
        Lines of the providers of the series (ADR-0028); the envelope carries them,
        with those of ``input_file`` or ``half_year_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`LowFlowFrequencyAnalysis`; its ``fisher_tippett``
        block carries ``intervals``, one per level in the order asked (delta
        method). The notices report removed missing values, the years left out
        (``record_cuts_years``, ``short_years_left_out``, for the half-years
        ``years_with_one_half_left_out``; ``extreme_left_out`` when one had a lower
        minimum than every year used), the years used with missing days
        (``years_with_missing_days``) and the warnings of the fit (fewer than 10 years:
        ``small_sample``; quantiles that would be negative discharges, null:
        ``negative_quantiles``; intervals or bounds that are not computed, null:
        ``interval_not_computed``).

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent, ``parameter`` is not allowed, a
        return period is not greater than 1, ``years`` are not one period,
        ``confidence_level`` is not a level in (0, 1) or a list of distinct levels
        (``details.reason`` ``wrong_type``, ``empty``, ``out_of_range``,
        ``duplicate_level``), or the annual minima are refused by the spec
        ``fisher_tippett_minima``: ``details.reason`` ``precondition_failed`` with
        ``details.constraint`` ``values_not_all_equal`` or ``likelihood_has_a_maximum``
        (no maximum of the likelihood inside the shapes searched), with
        ``details.zero_minima`` when annual minima of 0 are among them; or a value is no
        measurement of the variable (``gap_code``, ``outside_physical_range``).
    NotFoundError, InputDataError
        If a file does not exist or cannot be read.
    CalculationError
        If there are fewer than 4 annual minima, the period has no value or the fit
        fails.
    """
    cite(attribution)
    first_year, last_year = year_bounds(years)
    check_choice("parameter", parameter, _FREQUENCY_PARAMETERS)
    periods = _return_periods(return_periods_years)
    levels = confidence_levels(confidence_level)
    notices: list[Notice]
    if half_year_file is not None or half_years is not None:
        half, unit = _half_year_extremes(
            half_year_file,
            half_years,
            parameter,
            first_year,
            last_year,
            "min",
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
        )
        minima = half.values
        notices = half_year_notices(half.left_out, minima, "min")
        used, left_out = half.years, half.incomplete_years
        gaps: list[YearDays] = []
        source, discharge = "half_years", parameter == "Q"
        require_count(
            len(minima),
            _MIN_ANNUAL_MINIMA,
            "Low-flow frequency analysis",
            unit="annual minima",
        )
    else:
        series, notices = load_valid_series(
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
            require_dates=True,
            variable="Q",
        )
        extremes, found = extremes_of_years(
            series, select_years(series, first_year, last_year), "min", min_year_days
        )
        _require_years(
            extremes,
            "Low-flow frequency analysis",
            min_year_days=min_year_days,
            minimum=_MIN_ANNUAL_MINIMA,
        )
        notices += found
        minima, unit = extremes.values, series.unit
        used, left_out = extremes.years, extremes.incomplete_years
        gaps = list(extremes.with_missing_days)
        source, discharge = "daily", True
    with capture_warnings(_NUMERIC_WARNINGS) as numeric:
        fitted: LowFlowFrequencyResult = _fit(
            "the Fisher-Tippett distribution",
            lambda: fit_fisher_tippett_minima(
                minima, periods, discharge=discharge, confidence_level=levels
            ),
        )
    result = LowFlowFrequencyAnalysis(
        n_years=len(minima),
        hydrological_years=[int(year) for year in used],
        annual_minima=[float(value) for value in minima],
        fisher_tippett=fitted,
        empirical=compute_non_exceedance_positions(minima),
        incomplete_years=left_out,
        years_with_missing_days=gaps,
        source=source,
        unit=unit,
    )
    return OperationOutput(result, [*notices, *numeric])


_THRESHOLD_METHODS: tuple[str, ...] = ("value", "mean_annual_minimum", "exceedance")


def _low_flow_threshold(
    record: Series,
    series: Series,
    threshold: float | None,
    threshold_method: str,
    parameter: str,
    exceedance_percent: float,
    min_year_days: int,
) -> tuple[float, list[int] | None, list[Notice]]:
    """Return the low-flow threshold: the given one or one from the series.

    With it the years whose minima the threshold ``mean_annual_minimum`` averages
    (``None`` for the other methods) and the notices about the years left out and used
    (:func:`extremes_of_years`).
    """
    if threshold_method == "value":
        if threshold is None:
            raise InvalidParameterError(
                "Option 'threshold' is required with threshold_method 'value'",
                details={"option": "threshold", "reason": "missing_option"},
                hint=(
                    "Give threshold, or threshold_method mean_annual_minimum or "
                    "exceedance to take it from the series."
                ),
            )
        # a stage may lie at or below the gauge zero
        if not math.isfinite(threshold) or (parameter == "Q" and threshold <= 0):
            wanted = "a positive" if parameter == "Q" else "a finite"
            raise InvalidParameterError(
                f"Option 'threshold': must be {wanted} number, got {threshold!r}",
                details={
                    "option": "threshold",
                    "reason": "out_of_range",
                    "value": str(threshold),
                },
            )
        return float(threshold), None, []
    if threshold_method == "mean_annual_minimum":
        extremes, notices = extremes_of_years(record, series, "min", min_year_days)
        if not len(extremes.years):
            days_of_usable_years(  # raises: no year has an annual minimum
                _dates_of(series)[~np.isnan(series.values)],
                min_year_days=min_year_days,
                cut_years=[item.year for item in extremes.left_out if item.cut],
            )
        return float(np.mean(extremes.values)), extremes.years.tolist(), notices
    known = ~np.isnan(series.values)
    level = exceedance_values(series.values[known], [exceedance_percent])[0]
    return float(level), None, []


def stats_low_flow_sequences(
    *,
    values: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    threshold: float | None = None,
    threshold_method: Literal["value", "mean_annual_minimum", "exceedance"] = "value",
    exceedance_percent: float | None = None,
    parameter: Literal["Q", "H"] = "Q",
    min_duration_days: int = 5,
    max_gap_days: int = 4,
    years: str | None = None,
    min_year_days: int = MIN_YEAR_DAYS,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Low-flow sequences by the threshold level method (``stats low-flow-sequences``).

    A sequence is a run of days with a value below the threshold; two runs separated
    by a gap shorter than ``max_gap_days`` days are merged, and only sequences lasting
    at least ``min_duration_days`` days are kept
    (:meth:`hydrolog.statistics.LowFlowAnalysis.detect_sequences`; Tallaksen and van
    Lanen, 2004). The series may have gaps (missing values, absent dates): a day
    without a value is never below the threshold and counts as a gap day. The
    threshold is given, or the mean of the annual minima of the period (SNQ, SNW:
    :func:`statystyk.annual_extremes`, of the years that count by ``min_year_days``), or
    the
    value of the duration curve exceeded on ``exceedance_percent`` % of the days
    (Q70, Q90: :func:`statystyk.exceedance_values`). The yearly summary
    counts a sequence in the hydrological year in which it starts.

    Parameters
    ----------
    values : sequence of float, optional
        Inline daily values in time order; needs ``dates``.
    dates : sequence of str, optional
        ISO dates ``YYYY-MM-DD``, strictly increasing, one per value.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series (instead of ``values`` and ``dates``).
    value_column : str, optional
        Column of ``input_file`` with the values.
    date_column : str, optional
        Column of ``input_file`` with the dates.
    threshold : float, optional
        Threshold in the unit of the series, positive for a discharge, any number for
        a stage; required with ``threshold_method="value"`` and only with it.
    threshold_method : {"value", "mean_annual_minimum", "exceedance"}, optional
        Where the threshold comes from, by default ``"value"``.
    exceedance_percent : float, optional
        Only for ``threshold_method="exceedance"``: the exceedance percentage [%], in
        (0, 100), by default 70.
    parameter : {"Q", "H"}, optional
        Discharge in m³/s (the deficits are also volumes in m³) or stage, by default
        ``"Q"``.
    min_duration_days : int, optional
        Shortest sequence reported [days], at least 1, by default 5.
    max_gap_days : int, optional
        Gaps shorter than this [days] between two runs are bridged, by default 4.
    years : str, optional
        The hydrological years of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    min_year_days : int, optional
        The least number of days with a value of a hydrological year of a daily series
        that has annual values, 1 to 366, by default 300, which is wider than the
        limits in use (ADR-0087); 366 asks for every day. A year that the record
        begins or ends inside has none. Only for ``threshold_method``
        ``mean_annual_minimum``.
    attribution : list of str, optional
        Lines of the providers of the series (ADR-0028); the envelope carries them,
        with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`LowFlowSequencesResult`; with a threshold from the
        series, the notices report a period shorter than 30 years
        (``short_reference_period``) and a discharge threshold of 0, below which no
        day lies (``zero_flow_threshold``); for the mean annual minimum also the years
        left out (``record_cuts_years``, ``short_years_left_out``,
        ``extreme_left_out``) and those used with missing days
        (``years_with_missing_days``).

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent, ``threshold`` is missing or no positive
        discharge, a choice is not allowed, ``threshold`` or ``exceedance_percent`` is
        given with another method (``details.reason`` ``not_applicable``),
        ``exceedance_percent`` is not in (0, 100), ``min_duration_days`` is below 1,
        ``max_gap_days`` below 0, ``years`` not one period or a value is no
        measurement of ``parameter`` (``gap_code``, ``outside_physical_range``).
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If every value is missing, the period has no value, or the mean annual minimum
        is asked for and no year has one (``details.reason`` ``no_whole_year``).
    """
    cite(attribution)
    first_year, last_year = year_bounds(years)
    check_choice("threshold_method", threshold_method, _THRESHOLD_METHODS)
    check_choice("parameter", parameter, ("Q", "H"))
    if threshold_method == "exceedance":
        if exceedance_percent is None:
            exceedance_percent = _DEFAULT_EXCEEDANCE_PERCENT
        _check_percent("exceedance_percent", exceedance_percent)
    else:
        forbid_options(
            {"exceedance_percent": exceedance_percent},
            context=f"threshold_method is {threshold_method!r}",
            hint="exceedance_percent belongs to threshold_method 'exceedance'.",
        )
        exceedance_percent = _DEFAULT_EXCEEDANCE_PERCENT
    if threshold_method != "value":
        forbid_options(
            {"threshold": threshold},
            context=f"threshold_method is {threshold_method!r}",
            hint="threshold belongs to threshold_method 'value'.",
        )
    _check_days(min_duration_days, max_gap_days)
    series = require_values(
        load_series(
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
            require_dates=True,
            unit="m3/s" if parameter == "Q" else None,
            variable=parameter,
        )
    )
    record, series = series, select_years(series, first_year, last_year)
    dates_array = _dates_of(series)
    if dates_array.size:
        span = int((dates_array[-1] - dates_array[0]) // np.timedelta64(1, "D")) + 1
        check_work("dates", span, _MAX_DAYS, "days from the first to the last")
    level, threshold_years, year_notices = _low_flow_threshold(
        record,
        series,
        threshold,
        threshold_method,
        parameter,
        exceedance_percent,
        min_year_days,
    )
    if threshold_method == "value" and series.declared_unit and series.unit:
        # the given threshold is in the unit of the series, as its values were read
        level = float(
            to_unit(
                np.array([level]), series.declared_unit, series.unit, option="threshold"
            )[0]
        )
    # A threshold from the series may be a discharge of 0 where the river runs dry.
    found = LowFlowAnalysis(series.values, dates_array).detect_sequences(
        threshold=level,
        min_duration_days=min_duration_days,
        max_gap_days=max_gap_days,
    )
    volumes = parameter == "Q"

    def volume(deficit: float) -> float | None:
        return deficit * DAY_SECONDS if volumes else None

    events = [
        LowFlowEvent(
            start_date=str(dates_array[sequence.start_index]),
            end_date=str(dates_array[sequence.end_index]),
            start_index=sequence.start_index,
            end_index=sequence.end_index,
            duration_days=sequence.duration_days,
            min_flow=sequence.min_flow,
            mean_flow=sequence.mean_flow,
            deficit_volume=sequence.deficit_volume,
            missing_days=sequence.missing_days,
            deficit_volume_m3=volume(sequence.deficit_volume),
            hydrological_year=int(
                hydrological_year(
                    dates_array[sequence.start_index : sequence.start_index + 1]
                )[0]
            ),
            open_start=sequence.open_start,
            open_end=sequence.open_end,
        )
        for sequence in found.sequences
    ]
    calendar, daily = on_daily_calendar(series.values, dates_array)
    calendar_years = hydrological_year(calendar)
    known = ~np.isnan(daily)
    yearly: list[LowFlowYear] = []
    for year in np.unique(calendar_years[known]).tolist():
        mine = [event for event in events if event.hydrological_year == year]
        deficit = float(sum(event.deficit_volume for event in mine))
        yearly.append(
            LowFlowYear(
                year=int(year),
                n_events=len(mine),
                duration_days=sum(event.duration_days for event in mine),
                max_duration_days=max(
                    (event.duration_days for event in mine), default=0
                ),
                deficit=deficit,
                deficit_volume_m3=volume(deficit),
                missing_days=int((~known[calendar_years == year]).sum()),
            )
        )
    result = LowFlowSequencesResult(
        threshold=found.threshold,
        min_duration_days=min_duration_days,
        max_gap_days=max_gap_days,
        n_days=int(daily.size),
        n_events=found.n_events,
        total_deficit=found.total_deficit,
        max_duration_days=found.max_duration_days,
        sequences=events,
        threshold_method=threshold_method,
        exceedance_percent=(
            float(exceedance_percent) if threshold_method == "exceedance" else None
        ),
        parameter=parameter,
        first_year=yearly[0].year,
        last_year=yearly[-1].year,
        period_years=len(yearly),
        n_missing_days=int((~known).sum()),
        total_deficit_volume_m3=volume(found.total_deficit),
        years=yearly,
        threshold_years=threshold_years,
        unit=series.unit,
    )
    notices: list[Notice] = [*series.unit_notices(), *year_notices]
    if parameter == "Q" and level == 0:
        notices.append(notice("zero_flow_threshold", threshold_method=threshold_method))
    if threshold_method != "value":
        reference = threshold_years or [row.year for row in yearly]
        notices += reference_period_notices(len(reference), reference[0], reference[-1])
    return OperationOutput(result, notices)


def _check_percent(option: str, value: float) -> float:
    """Require a percentage in the open interval (0, 100)."""
    if not (math.isfinite(value) and 0.0 < value < 100.0):
        raise InvalidParameterError(
            f"Option {option!r}: must be a percentage in the open interval (0, 100), "
            f"got {value!r}",
            details={"option": option, "reason": "out_of_range", "value": str(value)},
        )
    return float(value)


def _check_days(min_duration_days: int, max_gap_days: int) -> None:
    """Require ``min_duration_days`` >= 1 and ``max_gap_days`` >= 0."""
    for option, value, minimum in (
        ("min_duration_days", min_duration_days, 1),
        ("max_gap_days", max_gap_days, 0),
    ):
        if value < minimum:
            raise InvalidParameterError(
                f"Option {option!r}: must be at least {minimum}, got {value}",
                details={
                    "option": option,
                    "reason": "out_of_range",
                    "minimum": minimum,
                    "value": str(value),
                },
            )


# --- runoff volumes -------------------------------------------------------------------


def stats_runoff_volume(
    *,
    values: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    years: str | None = None,
    cumulative_year: int | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Annual and monthly runoff volumes (``stats runoff-volume``).

    The volume V = Σ Q · 86,400 s [m³] of each hydrological year of the period and of
    its months, their means over the complete years and months, and the cumulative
    volume of one year beside the mean cumulative volume of the complete years
    (:func:`hydrolog.statistics.runoff_volumes`). A year that the record begins or ends
    inside keeps its volume in ``years`` with ``complete`` false; its whole months count
    in the monthly means, and the annual mean and the mean cumulative volume are those
    of the complete years.

    Parameters
    ----------
    values : sequence of float, optional
        Inline daily discharges [m³/s] in time order; needs ``dates``.
    dates : sequence of str, optional
        ISO dates ``YYYY-MM-DD``, strictly increasing, one per value.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series (instead of ``values`` and ``dates``).
    value_column : str, optional
        Column of ``input_file`` with the discharges.
    date_column : str, optional
        Column of ``input_file`` with the dates.
    years : str, optional
        The hydrological years of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    cumulative_year : int, optional
        The hydrological year of the cumulative volume, by default the last complete
        year of the period.
    attribution : list of str, optional
        Lines of the providers of the discharges (ADR-0028); the envelope carries
        them, with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~hydrolog.statistics.RunoffVolumes`; the notices
        report the years the record cuts (``record_cuts_years``) and a period shorter
        than 30 years (``short_reference_period``).

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent, ``years`` are not one
        period or ``cumulative_year`` has no value in the period.
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If every value is missing or the period has no value.
    """
    cite(attribution)
    first_year, last_year = year_bounds(years)
    series = require_values(
        load_series(
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
            require_dates=True,
            unit="m3/s",
            variable="Q",
        )
    )
    record, series = series, select_years(series, first_year, last_year)
    _, cut_notices = cut_years_of(record, series)
    dates_array = _dates_of(series)
    if cumulative_year is not None:
        known = hydrological_year(dates_array[~np.isnan(series.values)])
        if cumulative_year not in set(known.tolist()):
            raise InvalidParameterError(
                f"Option 'cumulative_year': {cumulative_year} has no value in the "
                "period",
                details={
                    "option": "cumulative_year",
                    "reason": "out_of_range",
                    "minimum": int(known.min()),
                    "maximum": int(known.max()),
                },
                hint="Choose a hydrological year of the period that has values.",
            )
    result: RunoffVolumes = runoff_volumes(
        series.values, dates_array, cumulative_year=cumulative_year
    )
    notices = [
        *series.unit_notices(),
        *cut_notices,
        *reference_period_notices(
            result.period_years, result.first_year, result.last_year
        ),
    ]
    return OperationOutput(result, notices)


# --- regime, baseflow -----------------------------------------------------------------


def _years_left_out(series: Series, kept: Sequence[int], minimum: int) -> list[Notice]:
    """Return the notice of the years with a value that ``years`` leaves out."""
    present = hydrological_year(_dates_of(series)[~np.isnan(series.values)])
    left_out = sorted(set(present.tolist()) - set(kept))
    if not left_out:
        return []
    return [
        notice(
            "short_years_left_out",
            count=len(left_out),
            minimum=minimum,
            years=left_out,
        )
    ]


def stats_regime(
    *,
    values: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    years: str | None = None,
    min_year_days: int = MIN_YEAR_DAYS,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Flow regime of a daily discharge series (``stats regime``).

    The mean flow of each month (November to October) over the mean annual flow,
    Pardé's coefficients, Dynowska's (1997) regime type by the criteria of
    Wrzesiński (2018), the March–April share of the annual volume and Walsh and
    Lawler's (1981) seasonality index of the monthly volumes
    (:func:`hydrolog.statistics.flow_regime`). The means are those of the
    hydrological years that count (``min_year_days``; ``hydrological_years`` lists
    them).

    Parameters
    ----------
    values : sequence of float, optional
        Inline daily discharges [m³/s] in time order; needs ``dates``.
    dates : sequence of str, optional
        ISO dates ``YYYY-MM-DD``, strictly increasing, one per value.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series (instead of ``values`` and ``dates``).
    value_column : str, optional
        Column of ``input_file`` with the discharges.
    date_column : str, optional
        Column of ``input_file`` with the dates.
    years : str, optional
        The hydrological years of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    min_year_days : int, optional
        The least number of days with a value of a hydrological year of a daily series
        that has annual values, 1 to 366, by default 300, which is wider than the
        limits in use (ADR-0087); 366 asks for every day. A year that the record
        begins or ends inside has none.
    attribution : list of str, optional
        Lines of the providers of the discharges (ADR-0028); the envelope carries
        them, with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~hydrolog.statistics.FlowRegime`; the notices report
        removed missing values, the years left out (``record_cuts_years``,
        ``short_years_left_out``) and used with missing days
        (``years_with_missing_days``) and a period shorter than 30 years
        (``short_reference_period``).

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent or ``years`` are not one period.
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If every value is missing, the period has no value, none of its years
        counts (``details.reason`` ``no_whole_year``), a calendar month of the
        years used has no value (``missing_months``) or the mean flow is not positive
        (``non_positive_mean``).
    """
    cite(attribution)
    first_year, last_year = year_bounds(years)
    series, notices = load_valid_series(
        values=values,
        dates=dates,
        input_file=input_file,
        value_column=value_column,
        date_column=date_column,
        unit="m3/s",
        require_dates=True,
        variable="Q",
    )
    record, series = series, select_years(series, first_year, last_year)
    cut, cut_notices = cut_years_of(record, series)
    notices += cut_notices
    counted = days_of_usable_years(
        _dates_of(series), min_year_days=min_year_days, cut_years=cut
    )
    notices += year_notices(
        short_years=counted.years[~counted.cut & ~counted.used].tolist(),
        with_missing_days=counted.with_missing_days(),
        used=int(counted.used.sum()),
        min_year_days=min_year_days,
    )
    series = series.select(counted.holds(_dates_of(series)))
    dates_array = _dates_of(series)
    months = dates_array.astype("datetime64[M]").astype(np.int64) % 12 + 1
    absent = [month for month in range(1, 13) if not (months == month).any()]
    if absent:
        raise CalculationError(
            "The regime needs values in every calendar month; no values in "
            f"month(s): {', '.join(str(month) for month in absent)}",
            details={"reason": "missing_months", "months": absent},
            hint="Provide a series that covers at least one full year.",
        )
    mean = float(np.mean(series.values))
    if not mean > 0:
        raise CalculationError(
            f"The mean flow of the period is {mean:g}: Pardé's coefficients need a "
            "positive mean",
            details={"reason": "non_positive_mean", "mean": mean},
            hint="Give a discharge series.",
        )
    result: FlowRegime = flow_regime(
        series.values, dates_array, min_year_days=min_year_days, cut_years=[]
    )
    notices.extend(
        reference_period_notices(
            result.period_years, result.first_year, result.last_year
        )
    )
    return OperationOutput(result, notices)


def stats_baseflow(
    *,
    values: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    date_column: str | None = None,
    years: str | None = None,
    alpha: float = BASEFLOW_ALPHA,
    passes: int = BASEFLOW_PASSES,
    series_year: int | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Baseflow by the Lyne and Hollick filter (``stats baseflow``).

    The filter of Lyne and Hollick (1979) passed forward, backward and forward over
    each gapless span of at least 60 days of the daily discharge (Nathan and McMahon,
    1990), in the standard of Ladson et al. (2013): the baseflow index of the period
    and of each year with at least 300 days with a baseflow, the recession constant
    of the total flow (the median daily ratio on falls of 5 days or more, quickflow
    included) and the daily baseflow of one year
    (:func:`hydrolog.statistics.baseflow_separation`).

    Parameters
    ----------
    values : sequence of float, optional
        Inline daily discharges [m³/s] in time order; needs ``dates``.
    dates : sequence of str, optional
        ISO dates ``YYYY-MM-DD``, strictly increasing, one per value.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the series (instead of ``values`` and ``dates``).
    value_column : str, optional
        Column of ``input_file`` with the discharges.
    date_column : str, optional
        Column of ``input_file`` with the dates.
    years : str, optional
        The hydrological years of the period, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``, by default those of the record.
    alpha : float, optional
        Filter parameter in (0, 1), by default 0.925.
    passes : int, optional
        Odd number of passes, at least 3, by default 3.
    series_year : int, optional
        Hydrological year of the daily baseflow in the result, by default the last
        complete year of the period (or the last year with a baseflow).
    attribution : list of str, optional
        Lines of the providers of the discharges (ADR-0028); the envelope carries
        them, with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`~hydrolog.statistics.BaseflowSeparation`; the notices
        report an ``alpha`` outside the values its sources validated
        (``outside_applicability``, spec ``lyne_hollick``), years with too few days
        for an index of their own (``short_years_left_out``) and a period shorter
        than 30 years (``short_reference_period``).

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent, ``alpha`` is outside (0, 1),
        ``passes`` is not an odd number of at least 3, ``years`` are not one
        period or ``series_year`` has no value in the period; if a
        discharge is negative (``outside_physical_range``) or no water flowed on
        the days with a baseflow (``precondition_failed``, constraint
        ``positive_flow_volume``).
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If every value is missing, the period has no value or no gapless span of 60
        days (``details.reason`` ``no_gapless_span``).
    """
    cite(attribution)
    first_year, last_year = year_bounds(years)
    level = check_open_unit_interval("alpha", alpha)
    if isinstance(passes, bool) or passes < 3 or passes % 2 == 0:
        raise InvalidParameterError(
            f"Option 'passes': must be an odd number of at least 3, got {passes!r}",
            details={"option": "passes", "reason": "odd", "value": str(passes)},
            hint="Use 3 (forward, backward, forward), 5, 7 ...",
        )
    check_work("passes", passes, _MAX_PASSES, "passes of the filter")
    series = require_values(
        load_series(
            values=values,
            dates=dates,
            input_file=input_file,
            value_column=value_column,
            date_column=date_column,
            require_dates=True,
            unit="m3/s",
            variable="Q",
        )
    )
    series = select_years(series, first_year, last_year)
    dates_array = _dates_of(series)
    if series_year is not None:
        known = hydrological_year(dates_array[~np.isnan(series.values)])
        if series_year not in set(known.tolist()):
            raise InvalidParameterError(
                f"Option 'series_year': {series_year} has no value in the period",
                details={
                    "option": "series_year",
                    "reason": "out_of_range",
                    "minimum": int(known.min()),
                    "maximum": int(known.max()),
                },
                hint="Choose a hydrological year of the period that has values.",
            )
    _, daily = on_daily_calendar(series.values, dates_array)
    padded = np.concatenate(([False], np.isfinite(daily), [False]))
    edges = np.diff(padded.astype(np.int8))
    longest = int(np.max(np.flatnonzero(edges == -1) - np.flatnonzero(edges == 1)))
    if longest < MIN_SPAN_DAYS:
        raise CalculationError(
            f"The filter needs a gapless span of at least {MIN_SPAN_DAYS} days; the "
            f"longest has {longest}",
            details={
                "reason": "no_gapless_span",
                "longest_days": longest,
                "minimum": MIN_SPAN_DAYS,
            },
            hint="Fill the gaps of the series or choose other years.",
        )
    with capture_warnings() as warned:
        result: BaseflowSeparation = baseflow_separation(
            series.values,
            dates_array,
            alpha=level,
            passes=passes,
            series_year=series_year,
        )
    notices = [
        *series.unit_notices(),
        *warned,
        *_years_left_out(
            series, [row.year for row in result.years], BASEFLOW_MIN_YEAR_DAYS
        ),
    ]
    notices.extend(
        reference_period_notices(
            result.period_years, result.first_year, result.last_year
        )
    )
    return OperationOutput(result, notices)
