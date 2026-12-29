"""Operations of the group ``hydrometrics``: rating curves and water level zones.

Power-law rating curve fitting (:class:`hydrolog.hydrometrics.RatingCurve`) and
Rybczyński water level zones (:class:`hydrolog.hydrometrics.WaterLevelFrequency`) for
inline values or files. Dated stage-discharge pairs (a daily series with H and Q) can
be fitted for a range of hydrological years and for successive periods of it. The
functions are re-exported by :mod:`hydrolog.operations`.
"""

from __future__ import annotations

import dataclasses
import math
import os
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from statystyk import hydrological_year
from szkarpawa import (
    JsonResultMixin,
    Notice,
    OperationOutput,
    capture_warnings,
    check_work,
    cite,
    year_bounds,
)

from hydrolog._field_names import FormerName
from hydrolog.catalog.inputs import (
    HydroVariable,
    parse_dates,
    read_table,
    refuse_gaps,
    refuse_other_quantity,
    unit_assumed_notice,
)
from hydrolog.catalog.notices import notice
from hydrolog.exceptions import CalculationError, InvalidParameterError
from hydrolog.hydrometrics import (
    FrequencyDistributionResult,
    RatingCurve,
    RatingCurveResult,
    WaterLevelFrequency,
    WaterLevelZones,
    rating_curve_plausibility,
)
from hydrolog.operations._analysis import in_years, load_valid_series, require_count

__all__ = [
    "RatingCurveAnalysis",
    "RatingPeriod",
    "WaterLevelAnalysis",
    "hydrometrics_rating_curve",
    "hydrometrics_water_level_zones",
]

_MIN_PAIRS = 3  # the rating curve has three parameters
_MIN_PERIOD_PAIRS = 30  # a period of a dated series is fitted from this many pairs
_MAX_GAUGINGS = 300_000  # for a client of a server; the longest daily series has 60,000
_MAX_BINS = 100_000  # guards the histogram of the water level zones against a tiny bin
_NUMERIC_WARNINGS: tuple[type[Warning], ...] = (UserWarning, RuntimeWarning)
_ALL_PAIRS = "all pairs"  # the curve of all the pairs in implausible_rating_curve


@dataclass
class RatingPeriod(JsonResultMixin):
    """The rating curve of one period of a dated series.

    Attributes
    ----------
    first_year, last_year : int
        First and last hydrological year of the period (cut to the pairs fitted).
    n_pairs : int
        Pairs of the period.
    a, b, h0, r_squared, std_residuals : float or None
        The curve Q = a·(H − H₀)^b and its fit (as ``RatingCurveResult``: ``a`` in
        m³/s per (unit of H)^b, ``h0`` the stage of zero flow in the unit of H);
        ``None`` when the period has no curve (see ``reason``).
    n_points, n_outliers_removed : int or None
        Pairs of the final fit and pairs removed as outliers.
    discharge_at_reference_m3_per_s : float or None
        Q of the period's curve at the result's ``reference_level`` [m³/s]; ``None``
        when that level is not above H₀ or the curve gives no finite Q there.
    level_at_reference_discharge : float or None
        H of the period's curve at the result's ``reference_discharge_m3_per_s``;
        ``None`` when the curve gives no finite level there (a flat curve, ``b`` near 0,
        below that discharge), with the notice ``reference_level_not_computed``.
    reason : str or None
        Why the period has no curve: ``too_few_pairs`` (fewer than 30),
        ``no_least_squares_minimum`` (the least squares of its pairs have no minimum
        within the search's bounds: the discharge rises like an exponential of the
        stage, as the pairs of two ratings in one period do) or ``fit_failed`` (another
        refusal of the fit, such as levels all equal); ``None`` when it has one.
    plausible : bool or None
        Whether the period's curve is plausible for one stage-discharge relation
        (ADR-0041); ``None`` when the period has no curve.
    implausibility_reasons : list of str or None
        Why the curve is not plausible: ``b_out_of_range`` (``b`` outside 1 to 4)
        and ``h0_too_low`` (H₀ below the lowest level of the period's pairs by more
        than the range of their levels); empty for a plausible curve, ``None`` when
        the period has no curve.
    """

    first_year: int
    last_year: int
    n_pairs: int
    a: float | None = None
    b: float | None = None
    h0: float | None = None
    r_squared: float | None = None
    std_residuals: float | None = None
    n_points: int | None = None
    n_outliers_removed: int | None = None
    discharge_at_reference_m3_per_s: float | None = None
    level_at_reference_discharge: float | None = None
    reason: str | None = None
    plausible: bool | None = None
    implausibility_reasons: list[str] | None = None

    discharge_at_reference_m3s = FormerName("discharge_at_reference_m3_per_s")


@dataclass
class RatingCurveAnalysis(RatingCurveResult):
    """A rating curve with the years of its pairs and the curves of its periods.

    The fields of :class:`~hydrolog.hydrometrics.RatingCurveResult` are those of the
    curve of all the pairs fitted.

    Attributes
    ----------
    first_year, last_year : int or None
        First and last hydrological year of the pairs; ``None`` without dates.
    periods : list of RatingPeriod or None
        The curve of each period of ``years_per_period`` years; ``None`` when no
        periods were asked for.
    reference_level : float or None
        Median water level of the pairs, at which the periods' curves are read;
        ``None`` without periods.
    reference_discharge_m3_per_s : float or None
        Median discharge of the pairs [m³/s]; ``None`` without periods.
    plausible : bool or None
        Whether the curve of all the pairs is plausible for one stage-discharge
        relation (ADR-0041); ``None`` in a result made without that check.
    implausibility_reasons : list of str or None
        Why that curve is not plausible, as for :class:`RatingPeriod` (its levels
        are those of all the pairs); empty for a plausible curve.
    level_unit : str or None
        The unit of the levels, of ``h0`` and ``reference_level``, the one the level
        column of ``input_file`` declares (``cm`` of ``H [cm]``); ``None`` inline or
        when the column declares none. The discharges are in m³/s.
    """

    first_year: int | None = None
    last_year: int | None = None
    periods: list[RatingPeriod] | None = None
    reference_level: float | None = None
    reference_discharge_m3_per_s: float | None = None
    plausible: bool | None = None
    implausibility_reasons: list[str] | None = None
    level_unit: str | None = None

    reference_discharge_m3s = FormerName("reference_discharge_m3_per_s")


@dataclass
class WaterLevelAnalysis(JsonResultMixin):
    """Rybczyński water level zones with the frequency distribution behind them.

    Attributes
    ----------
    n_observations : int
        Number of water levels used.
    bin_width : float
        Width of the histogram classes, in the unit of the levels.
    zones : WaterLevelZones
        Upper limit of the low (NTW) and medium (STW) stages and the range of each
        zone, in the unit of the levels.
    frequency : FrequencyDistributionResult
        Histogram of the levels: class edges and centres, counts, relative and
        cumulative frequency [%] and the duration (exceedance) curve [%].
    unit : str or None
        The unit of the levels, the one their column declares (``cm`` of ``H [cm]``,
        the ``unit`` of a ``hydrolog-series/1``); ``None`` inline or when the column
        declares none.
    """

    n_observations: int
    bin_width: float
    zones: WaterLevelZones
    frequency: FrequencyDistributionResult
    unit: str | None = None


def _required_with_file(option: str) -> InvalidParameterError:
    """Error of a column option that is missing next to ``input_file``."""
    return InvalidParameterError(
        f"Option {option!r} is required with 'input_file'",
        details={"option": option, "reason": "missing_option"},
    )


def _inline_numbers(
    option: str, values: Sequence[object] | NDArray[Any]
) -> NDArray[np.float64]:
    """Finite ``float64`` array of an inline list."""
    try:
        array = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError):
        array = np.array([np.nan])
    if array.ndim != 1 or array.size == 0 or not np.all(np.isfinite(array)):
        raise InvalidParameterError(
            f"Option {option!r}: must be a non-empty list of finite numbers",
            details={"option": option, "reason": "wrong_type"},
        )
    return array


def _rating_pairs(
    water_levels: Sequence[object] | NDArray[Any] | None,
    discharges: Sequence[object] | NDArray[Any] | None,
    dates: Sequence[object] | NDArray[Any] | None,
    input_file: str | os.PathLike[str] | None,
    level_column: str | None,
    discharge_column: str | None,
    date_column: str | None,
) -> tuple[
    NDArray[np.float64],
    NDArray[np.float64],
    NDArray[np.datetime64] | None,
    list[Notice],
    str | None,
]:
    """Return the pairs without missing values, their dates, the notices and H's unit.

    The dates are ``None`` when none were given. The discharges of a file are in m³/s:
    converted from the unit their column declares (``Q [l/s]``), refused in a unit
    that is not one of discharge, taken as m³/s with the warning ``unit_assumed`` when
    the column declares none. The unit of the levels is the one their column declares
    (``H [cm]``), ``None`` inline or without one.
    """
    inline = water_levels is not None or discharges is not None or dates is not None
    if inline == (input_file is not None):
        raise InvalidParameterError(
            "Give either inline 'water_levels' with 'discharges_m3_per_s' or "
            "'input_file' with 'level_column' and 'discharge_column'",
            details={
                "option": "input_file" if input_file is not None else "water_levels",
                "reason": "one_of" if inline else "missing_option",
                "groups": [
                    ["water_levels", "discharges_m3_per_s"],
                    ["input_file", "level_column", "discharge_column"],
                ],
            },
        )
    levels: NDArray[np.float64]
    flows: NDArray[np.float64]
    days: NDArray[np.datetime64] | None = None
    level_unit: str | None = None
    notices: list[Notice] = []
    if input_file is not None:
        if level_column is None:
            raise _required_with_file("level_column")
        if discharge_column is None:
            raise _required_with_file("discharge_column")
        table = read_table(input_file)
        levels = table.numbers(level_column, option="level_column")
        level_unit = table.unit_for(level_column, "cm", option="level_column")
        refuse_other_quantity(
            level_unit,
            "H",
            option="level_column",
            path=table.source,
            column=table.resolve_column(level_column, option="level_column"),
        )
        flows, declared = table.numbers_in(
            discharge_column, "m3/s", option="discharge_column"
        )
        if declared is None:
            named = table.resolve_column(discharge_column, option="discharge_column")
            notices.append(unit_assumed_notice("m3/s", named))
        if date_column is not None:
            days = table.dates(date_column, option="date_column")
        measured: tuple[tuple[str, str, HydroVariable], ...] = (
            (level_column, "level_column", "H"),
            (discharge_column, "discharge_column", "Q"),
        )
        for name, option, variable in measured:
            refuse_gaps(
                table.numbers(name, option=option),
                variable,
                option=option,
                unit=table.unit_of(name, option=option),
                path=table.source,
                column=table.resolve_column(name, option=option),
                at=days,
            )
    else:
        for option, column in (
            ("level_column", level_column),
            ("discharge_column", discharge_column),
            ("date_column", date_column),
        ):
            if column is not None:
                raise InvalidParameterError(
                    f"Option {option!r} applies to 'input_file', not to inline values",
                    details={"option": option, "reason": "conflict"},
                )
        if water_levels is None or discharges is None:
            missing = "discharges_m3_per_s" if discharges is None else "water_levels"
            raise InvalidParameterError(
                "Inline 'water_levels' and 'discharges_m3_per_s' must be given "
                "together",
                details={"option": missing, "reason": "missing_option"},
            )
        levels = _inline_numbers("water_levels", water_levels)
        flows = _inline_numbers("discharges_m3_per_s", discharges)
        if levels.shape != flows.shape:
            raise InvalidParameterError(
                "water_levels and discharges_m3_per_s must have the same length, got "
                f"{len(levels)} and {len(flows)}",
                details={
                    "option": "discharges_m3_per_s",
                    "reason": "length_mismatch",
                    "water_levels": len(levels),
                    "discharges_m3_per_s": len(flows),
                },
            )
        if dates is not None:
            days = parse_dates(dates)
            if days.shape != levels.shape:
                raise InvalidParameterError(
                    f"{len(days)} dates for {len(levels)} pairs",
                    details={
                        "option": "dates",
                        "reason": "length_mismatch",
                        "dates": len(days),
                        "water_levels": len(levels),
                    },
                )
        refuse_gaps(levels, "H", option="water_levels", at=days)
        refuse_gaps(flows, "Q", option="discharges_m3_per_s", at=days)
    keep = ~(np.isnan(levels) | np.isnan(flows))
    removed = int(keep.size - np.count_nonzero(keep))
    if removed:
        notices.append(
            notice("missing_pairs_removed", missing=removed, total=int(keep.size))
        )
    days = None if days is None else days[keep]
    return levels[keep], flows[keep], days, notices, level_unit


def _discharge_at(curve: RatingCurveResult, level: float) -> float | None:
    """Q of a curve at a level; ``None`` at or below H0 or when Q is not finite."""
    if level <= curve.h0:
        return None
    try:
        discharge = curve.a * (level - curve.h0) ** curve.b
    except OverflowError:  # a power of floats beyond their range
        return None
    return float(discharge) if math.isfinite(discharge) else None


def _level_at(curve: RatingCurveResult, discharge: float) -> float | None:
    """H of a curve at a discharge; ``None`` when the curve gives no finite H.

    A flat curve (``b`` near 0, the fit of pairs whose discharge does not rise with
    the stage) reaches a discharge above its plateau ``a`` only at a level beyond any
    float: ``(Q / a) ** (1 / b)`` overflows.
    """
    if curve.a <= 0 or curve.b <= 0 or discharge <= 0:
        return None
    try:
        level = curve.h0 + (discharge / curve.a) ** (1.0 / curve.b)
    except OverflowError:  # a power of floats beyond their range
        return None
    return float(level) if math.isfinite(level) else None


def _implausibility(curve: RatingCurveResult, levels: NDArray[np.float64]) -> list[str]:
    """Why a curve is not plausible for one stage-discharge relation (ADR-0041).

    Spec ``rating_curve_plausibility``: a curve of one control has ``b`` from 1 to 4
    and its H₀ at most the range of the levels below the lowest level. A curve fitted
    to the pairs of two relations (a gauge zero moved, a channel changed within a
    period) usually fails both: the least squares bend it with a large ``b`` and an H₀
    far below every level.
    """
    return list(rating_curve_plausibility(levels, curve.b, curve.h0).reasons)


def _rating_periods(
    levels: NDArray[np.float64],
    flows: NDArray[np.float64],
    years: NDArray[np.int_],
    years_per_period: int,
    reference: tuple[float, float],
    fit: Callable[[NDArray[np.float64], NDArray[np.float64]], RatingCurveResult],
) -> list[RatingPeriod]:
    """Fit the curve of each block of ``years_per_period`` hydrological years.

    The blocks start at the years y with (y - 1) mod ``years_per_period`` = 0
    (1951-1960, 1961-1970 for 10), the first and the last cut to the years of the
    pairs.
    """
    first, last = int(years.min()), int(years.max())
    start = first - (first - 1) % years_per_period
    periods: list[RatingPeriod] = []
    while start <= last:
        end = start + years_per_period - 1
        rows = (years >= start) & (years <= end)
        period = RatingPeriod(
            first_year=max(start, first),
            last_year=min(end, last),
            n_pairs=int(rows.sum()),
        )
        if period.n_pairs < _MIN_PERIOD_PAIRS:
            period.reason = "too_few_pairs"
        else:
            try:
                curve = fit(levels[rows], flows[rows])
            except InvalidParameterError as exc:
                period.reason = (
                    "no_least_squares_minimum"
                    if exc.details.get("constraint") == "least_squares_minimum"
                    else "fit_failed"
                )
            except (CalculationError, ArithmeticError):
                period.reason = "fit_failed"
            else:
                for name in (
                    "a",
                    "b",
                    "h0",
                    "r_squared",
                    "std_residuals",
                    "n_points",
                    "n_outliers_removed",
                ):
                    setattr(period, name, getattr(curve, name))
                period.discharge_at_reference_m3_per_s = _discharge_at(
                    curve, reference[0]
                )
                period.level_at_reference_discharge = _level_at(curve, reference[1])
                period.implausibility_reasons = _implausibility(curve, levels[rows])
                period.plausible = not period.implausibility_reasons
        periods.append(period)
        start += years_per_period
    return periods


def hydrometrics_rating_curve(
    *,
    water_levels: Sequence[float] | None = None,
    discharges_m3_per_s: Sequence[float] | None = None,
    dates: Sequence[str] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    level_column: str | None = None,
    discharge_column: str | None = None,
    date_column: str | None = None,
    h0_initial: float | None = None,
    remove_outliers: bool = False,
    outlier_std: float = 2.0,
    years: str | None = None,
    years_per_period: int | None = None,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Power-law rating curve Q = a (H - H0)^b (``hydrometrics rating-curve``).

    Fits the rating curve to pairs of water level ``H`` and discharge ``Q`` by
    non-linear least squares on ``Q`` (spec ``rating_curve_fit`` through
    :class:`hydrolog.hydrometrics.RatingCurve`; ``a >= 0``, ``b`` from 0 to 100, ``H0``
    below every observed level; the least squares profiled over trial values of
    ``H0``, ``h0_initial`` one of them, by default chosen from the levels so that it
    works for stages at or below zero, then a trust region search from their end).
    Least squares without a minimum within those bounds, of pairs whose discharge rises
    like an exponential of the stage (the pairs of two ratings, a moved gauge zero),
    are refused (``least_squares_minimum``). With ``remove_outliers`` the pairs whose
    residual exceeds ``outlier_std`` standard deviations are dropped after the first
    fit and the curve is fitted again (when at least 3 pairs remain). Fewer than 12
    pairs, the least of WMO-No. 1044 (sect. 1.5.1), give the notice
    ``outside_applicability`` of ``gaugings``.

    Dated pairs (a daily series of H and Q) may be limited to the hydrological
    ``years``; with ``years_per_period`` the curve of each block
    of that many years is fitted too (a block with fewer than 30 pairs has no curve,
    nor one whose least squares have no minimum: ``reason``) and read at the median
    level and the median discharge of all the pairs, so that the shift of the curve
    between periods is a number.

    Each curve is checked as the curve of one stage-discharge relation (ADR-0041,
    spec ``rating_curve_plausibility``, Hydrolog's own rule, hence the notice
    ``unreferenced_formula``): ``b`` from 1 to 4 and H0 at most the range of its
    levels below its lowest level. A curve that fails it is still given, with
    ``plausible`` false, its ``implausibility_reasons`` and the notice
    ``implausible_rating_curve``.

    Parameters
    ----------
    water_levels : sequence of float, optional
        Inline water levels H (cm or m).
    discharges_m3_per_s : sequence of float, optional
        Inline discharges Q [m3/s], one per water level.
    dates : sequence of str, optional
        ISO dates of the inline pairs, one per pair.
    input_file : str or os.PathLike, optional
        CSV or JSON file with the pairs (instead of the inline lists).
    level_column : str, optional
        Column of ``input_file`` with the water levels.
    discharge_column : str, optional
        Column of ``input_file`` with the discharges.
    date_column : str, optional
        Column of ``input_file`` with the dates of the pairs.
    h0_initial : float, optional
        Initial guess of H0, the level of zero flow, in the unit of the levels; below
        the lowest observed level. By default it is chosen from the data: the lowest
        level minus a tenth of the range of the levels (at least one unit), whatever
        the sign of the levels.
    remove_outliers : bool, optional
        Drop outlying pairs and refit, by default ``False``.
    outlier_std : float, optional
        Residual threshold of the outliers in standard deviations, positive, by
        default 2.0.
    years : str, optional
        The hydrological years of the pairs fitted, ``"1991-2020"``, ``"1991-"``,
        ``"-2020"`` or ``"2024"``; need dates.
    years_per_period : int, optional
        Also fit the curve of each block of this many hydrological years, at least 1;
        needs dates.
    attribution : list of str, optional
        Lines of the providers of the pairs (ADR-0028); the envelope carries them,
        with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`RatingCurveAnalysis`; the notices report pairs
        removed for a missing value (``missing_pairs_removed``), fewer than 12
        gaugings (``outside_applicability``, ``parameter`` ``gaugings``), periods
        whose curve gives no finite level at the reference discharge
        (``reference_level_not_computed``), implausible curves
        (``implausible_rating_curve``), the unreferenced rule of plausibility
        (``unreferenced_formula``, info) and the warnings of NumPy and SciPy
        (``runtime_warning``, ``user_warning``).

    Raises
    ------
    InvalidParameterError
        If the pairs are given inconsistently or differ in length, ``outlier_std`` is
        not positive, the years or periods are asked for without dates,
        ``years`` are not one period or ``years_per_period`` is below 1;
        and the refusals of spec ``rating_curve_fit`` (``details.reason``
        ``precondition_failed``): a given ``h0_initial`` not below the lowest water
        level (``details.constraint`` ``start_below_levels``, ``details.option``
        ``h0_initial``), levels or discharges all equal, or least squares without a
        minimum within the search's bounds (``least_squares_minimum``), also of all
        the pairs when ``years_per_period`` is given.
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If fewer than 3 pairs are left or the years have no pair.
    """
    cite(attribution)
    if not math.isfinite(outlier_std) or outlier_std <= 0:
        raise InvalidParameterError(
            f"Option 'outlier_std': must be a positive number, got {outlier_std!r}",
            details={
                "option": "outlier_std",
                "reason": "out_of_range",
                "value": str(outlier_std),
            },
        )
    first_year, last_year = year_bounds(years)
    if years_per_period is not None and years_per_period < 1:
        raise InvalidParameterError(
            f"Option 'years_per_period': must be at least 1, got {years_per_period}",
            details={
                "option": "years_per_period",
                "reason": "out_of_range",
                "minimum": 1,
            },
        )
    levels, flows, days, notices, level_unit = _rating_pairs(
        water_levels,
        discharges_m3_per_s,
        dates,
        input_file,
        level_column,
        discharge_column,
        date_column,
    )
    pair_years: NDArray[np.int_] | None = None
    if days is None:
        asked = [
            name
            for name, value in (
                ("years", years),
                ("years_per_period", years_per_period),
            )
            if value is not None
        ]
        if asked:
            raise InvalidParameterError(
                f"Option {asked[0]!r} needs the dates of the pairs",
                details={
                    "option": "dates" if input_file is None else "date_column",
                    "reason": "missing_option",
                },
                hint="Give the dates of the pairs (dates, or date_column of the file).",
            )
    else:
        pair_years = hydrological_year(days)
        keep = np.ones(pair_years.size, dtype=bool)
        if first_year is not None:
            keep &= pair_years >= first_year
        if last_year is not None:
            keep &= pair_years <= last_year
        if pair_years.size and not keep.any():
            raise CalculationError(
                f"No pair{in_years(first_year, last_year)}",
                details={
                    "reason": "no_values_in_period",
                    "first_year": first_year,
                    "last_year": last_year,
                    "available": [int(pair_years.min()), int(pair_years.max())],
                },
                hint="Choose hydrological years that the pairs cover.",
            )
        levels, flows, pair_years = levels[keep], flows[keep], pair_years[keep]
    check_work("water_levels", len(levels), _MAX_GAUGINGS, "pairs")
    require_count(
        len(levels), _MIN_PAIRS, "Rating curve fitting", unit="measurement pairs"
    )

    def fit(
        levels: NDArray[np.float64], flows: NDArray[np.float64]
    ) -> RatingCurveResult:
        return RatingCurve(levels, flows).fit(
            h0_initial=h0_initial,
            remove_outliers=remove_outliers,
            outlier_std=outlier_std,
        )

    with capture_warnings(_NUMERIC_WARNINGS) as numeric:
        curve = fit(levels, flows)
        reasons = _implausibility(curve, levels)
        periods: list[RatingPeriod] | None = None
        reference: tuple[float, float] | None = None
        if years_per_period is not None and pair_years is not None:
            reference = (float(np.median(levels)), float(np.median(flows)))
            periods = _rating_periods(
                levels, flows, pair_years, years_per_period, reference, fit
            )
            unreached = [
                f"{period.first_year}-{period.last_year}"
                for period in periods
                if period.reason is None and period.level_at_reference_discharge is None
            ]
            if unreached:
                notices.append(
                    notice(
                        "reference_level_not_computed",
                        periods=unreached,
                        reference_discharge_m3_per_s=reference[1],
                    )
                )
    implausible = [(_ALL_PAIRS, curve.b, curve.h0)] if reasons else []
    implausible += [
        (f"{period.first_year}-{period.last_year}", period.b, period.h0)
        for period in periods or ()
        if period.plausible is False and period.b is not None and period.h0 is not None
    ]
    if implausible:
        # b and H0 as the message writes them (six significant digits, as :g)
        notices.append(
            notice(
                "implausible_rating_curve",
                curves=[label for label, _, _ in implausible],
                b=[float(f"{b:.6g}") for _, b, _ in implausible],
                h0=[float(f"{h0:.6g}") for _, _, h0 in implausible],
            )
        )
    result = RatingCurveAnalysis(
        **{
            field.name: getattr(curve, field.name)
            for field in dataclasses.fields(curve)
        },
        first_year=None if pair_years is None else int(pair_years.min()),
        last_year=None if pair_years is None else int(pair_years.max()),
        periods=periods,
        reference_level=None if reference is None else reference[0],
        reference_discharge_m3_per_s=None if reference is None else reference[1],
        plausible=not reasons,
        implausibility_reasons=reasons,
        level_unit=level_unit,
    )
    return OperationOutput(result, [*notices, *numeric])


def hydrometrics_water_level_zones(
    *,
    values: Sequence[float] | None = None,
    input_file: str | os.PathLike[str] | None = None,
    value_column: str | None = None,
    bin_width: float = 10.0,
    attribution: list[str] | None = None,
) -> OperationOutput:
    """Rybczyński water level zones (``hydrometrics water-level-zones``).

    Builds the histogram of the water levels (classes of ``bin_width`` between
    whole multiples of the width), its duration curve, and delimits the zones of low
    (NTW), medium (STW) and high (WTW) stages by Rybczyński's method
    (:class:`hydrolog.hydrometrics.WaterLevelFrequency`, spec ``rybczynski_zones``):
    NTW ends at the centre of the most frequent class, STW at the class limit where the
    line parallel to the chord of the duration curve touches the curve (Pomianowski,
    Rybczyński and Wóycicki 1939). The highest stage of the series is an end of the
    chord, so one extraordinary flood raises the limit of STW.

    Parameters
    ----------
    values : sequence of float, optional
        Inline water levels (cm or m).
    input_file : str or os.PathLike, optional
        CSV or JSON file with the water levels (instead of ``values``).
    value_column : str, optional
        Column of ``input_file`` with the water levels.
    bin_width : float, optional
        Width of the histogram classes, in the unit of the levels, positive, by
        default 10.0.
    attribution : list of str, optional
        Lines of the providers of the levels (ADR-0028); the envelope carries them,
        with those of ``input_file``.

    Returns
    -------
    OperationOutput
        ``result`` is a :class:`WaterLevelAnalysis`; the notices report removed
        missing values.

    Raises
    ------
    InvalidParameterError
        If the series options are inconsistent, ``bin_width`` is not positive or so
        small that the histogram would exceed 100000 classes.
    NotFoundError, InputDataError
        If the file does not exist or cannot be read.
    CalculationError
        If every value is missing.
    """
    cite(attribution)
    if not math.isfinite(bin_width) or bin_width <= 0:
        raise InvalidParameterError(
            f"Option 'bin_width': must be a positive number, got {bin_width!r}",
            details={
                "option": "bin_width",
                "reason": "out_of_range",
                "value": str(bin_width),
            },
        )
    series, notices = load_valid_series(
        values=values, input_file=input_file, value_column=value_column, variable="H"
    )
    span = float(np.max(series.values)) - float(np.min(series.values))
    least = span / _MAX_BINS
    if bin_width < least:
        raise InvalidParameterError(
            f"Option 'bin_width': {bin_width:g} is too small for water levels spanning "
            f"{span:g} (more than {_MAX_BINS} classes)",
            details={
                "option": "bin_width",
                "reason": "out_of_range",
                "minimum": least,
                "value": str(bin_width),
            },
            hint="Use a larger bin_width.",
        )
    analysis = WaterLevelFrequency(series.values, bin_width=bin_width)
    with capture_warnings() as warned:
        frequency = analysis.frequency_distribution()
        zones = analysis.rybczynski_zones()
    result = WaterLevelAnalysis(
        n_observations=len(series),
        bin_width=float(bin_width),
        zones=zones,
        frequency=frequency,
        unit=series.unit,
    )
    return OperationOutput(result, [*notices, *warned])
