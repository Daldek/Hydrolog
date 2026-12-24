"""The hydrological year of IMGW-PIB (1 November - 31 October) and its calendar.

The hydrological year runs from 1 November to 31 October and is named after the
calendar year in which it ends; its winter half-year is November to April (XI-IV)
and its summer half-year May to October (V-X) (IMGW-PIB, ``hydrologia_info_ogolne.txt``
of its public hydrological data; Rocznik Hydrologiczny 2022, p. 5; ČHMÚ's
Hydrologická ročenka counts the year alike). These conventions are the Tier B
formulas of :data:`TIER_B` (Nogat's computation standard, CMP-2.2), shown with their
sources in ``docs/FORMULAS.md``.

Which years have annual values is Statystyk's rule (:func:`statystyk.usable_years`,
ADR-0087), one for every command: a year with a value on at least
:data:`statystyk.MIN_YEAR_DAYS` days, unless the record begins or ends inside it.
:func:`days_of_usable_years` applies it to a series and refuses one without such a year.

The default is wider than what the sources use. KZGW (2017, pp. 6-9) defines the annual
maximum as the highest value in the year and asks for 30 of them, without a rule for a
year with missing days; WMO-No. 1029 (2009, p. 27) reports limits of 5 or 10 % of
missing days (347 or 329 days with a value) and leaves the choice to the study; IMGW-PIB
publishes no characteristic of a period with a break. 366 takes only years with every
day.

Examples
--------
>>> import numpy as np
>>> days = np.array(["2019-11-01", "2020-02-29", "2020-10-31"], dtype="datetime64[D]")
>>> hydrological_year(days).tolist()
[2020, 2020, 2020]
>>> hydrological_day_of_year(days).tolist()
[1, 121, 366]
>>> days_in_hydrological_year(np.array([2020, 2021, 2100])).tolist()
[366, 365, 365]
>>> str(hydrological_year_start(2020))
'2019-11-01'
"""

from __future__ import annotations

from collections.abc import Sequence
from fractions import Fraction
from typing import Final

import numpy as np
from numpy.typing import NDArray
from statystyk import MIN_YEAR_DAYS, UsableYears, usable_years
from szkarpawa.nogat_formulas import Constant, FormulaSpec, Source, TierBSpec

from hydrolog.exceptions import CalculationError

FIRST_MONTH: Final = 11
"""November, the first month of the hydrological year."""

SUMMER_FIRST_MONTH: Final = 5
"""May, the first month of the summer half-year (V-X); the winter half-year is XI-IV."""

_IMGW_INFO: Final = Source(
    citation="IMGW-PIB, public hydrological data: hydrologia_info_ogolne.txt (file of "
    "2020-06-23)",
    locator="'rok hydrologiczny 2016 to okres od 1.11.2015 r. do 31.10.2016 r.'; "
    "'półrocze zimowe odpowiada okresowi 1.11.2015-30.04.2016, natomiast półrocze "
    "letnie - okresowi 1.05.2016-31.10.2016'",
    url="https://danepubliczne.imgw.pl/data/dane_pomiarowo_obserwacyjne/"
    "dane_hydrologiczne/hydrologia_info_ogolne.txt",
)
_STATION_ANALYSES: Final = Source(
    citation="Hydrolog, ADR-0029: station analyses for Obserwator",
    locator="docs/decisions/0029-station-analyses-for-obserwator.md: a day whose date "
    "is absent or whose value is empty has no value",
)
_ADR_0087: Final = Source(
    citation="Hydrolog, ADR-0087: how complete a year must be to count",
    locator="docs/decisions/0087-how-complete-a-year-must-be-to-count.md, points 1 and "
    "2, after Statystyk's ADR-005 with the test on 40 complete records",
)
_MIN_YEAR_DAYS: Final = Constant(
    name="min_year_days", value=Fraction(MIN_YEAR_DAYS), unit="day", source=_ADR_0087
)
_FIRST_MONTH: Final = Constant(
    name="first_month",
    value=Fraction(FIRST_MONTH),
    unit="month",
    source=_IMGW_INFO,
)

SPECS: Final[tuple[FormulaSpec, ...]] = ()
"""No Tier A formula: the calendar is Tier B (:data:`TIER_B`)."""

TIER_B: Final[tuple[TierBSpec, ...]] = (
    TierBSpec(
        name="hydrological_year",
        function="hydrolog.statistics._hydrological_year.hydrological_year",
        definition="The hydrological year of a date: its calendar year, one more for "
        "November and December.",
        convention="IMGW-PIB's year 1 November - 31 October, named after the calendar "
        "year in which it ends (2016 = 1.11.2015 - 31.10.2016); ČHMÚ's the same "
        "(Hydrologická ročenka České republiky 2010, introduction).",
        source=_IMGW_INFO,
        constants=(_FIRST_MONTH,),
    ),
    TierBSpec(
        name="hydrological_day_of_year",
        function="hydrolog.statistics._hydrological_year.hydrological_day_of_year",
        definition="The day of a date in its hydrological year: the days since 1 "
        "November, plus one.",
        convention="1 November is day 1 and 29 February day 121; from 1 March a leap "
        "year's days are one higher than a common year's (1 March is day 122 or 121, "
        "31 October day 366 or 365): a day number names no calendar date.",
        source=_IMGW_INFO,
        constants=(_FIRST_MONTH,),
    ),
    TierBSpec(
        name="days_in_hydrological_year",
        function="hydrolog.statistics._hydrological_year.days_in_hydrological_year",
        definition="The calendar days of a hydrological year: 366 when its name is a "
        "leap year, else 365.",
        convention="A year holds 29 February of the calendar year it is named after; "
        "leap years of the Gregorian calendar, a multiple of 4 but not of 100 unless "
        "of 400 (2000 leap, 2100 common).",
        source=_IMGW_INFO,
    ),
    TierBSpec(
        name="hydrological_year_start",
        function="hydrolog.statistics._hydrological_year.hydrological_year_start",
        definition="The first day of a hydrological year: 1 November of the calendar "
        "year before its name.",
        convention="The year named after the calendar year in which it ends.",
        source=_IMGW_INFO,
        constants=(_FIRST_MONTH,),
    ),
    TierBSpec(
        name="daily_calendar",
        function="hydrolog.statistics._hydrological_year.on_daily_calendar",
        definition="Every day from the first to the last date of a series, with its "
        "value.",
        convention="A day whose date is absent or whose value is NaN has no value "
        "(NaN); no value is filled in.",
        source=_STATION_ANALYSES,
    ),
    TierBSpec(
        name="days_of_usable_years",
        function="hydrolog.statistics._hydrological_year.days_of_usable_years",
        definition="The hydrological years of a daily series that have an annual "
        "minimum, mean and maximum: a value on at least min_year_days of their days, "
        "and not the year the record begins or ends inside (unless its first day is 1 "
        "November, its last 31 October).",
        convention="Statystyk's rule (usable_years). The record is the whole input, "
        "whatever years of it are asked for: the days a cut year lacks are a season, "
        "not a chance gap. The limit counts days, wherever in the year the missing "
        "ones lie. It is wider than those in use: 5 or 10 % of missing days (WMO-No. "
        "1029, p. 27), no gap at all in IMGW-PIB's characteristics; KZGW (2017, pp. "
        "6-9) has no rule for a year with missing days. 366 asks for every day.",
        source=_ADR_0087,
        constants=(_MIN_YEAR_DAYS,),
    ),
)
"""The calendar of the hydrological year (CMP-2.2)."""


def hydrological_year(dates: NDArray[np.datetime64]) -> NDArray[np.int_]:
    """Assign hydrological year to each date.

    Parameters
    ----------
    dates : NDArray
        Array of dates (dtype datetime64[D] or similar).

    Returns
    -------
    NDArray[np.int_]
        Hydrological year for each date. Months XI–XII belong to the
        next calendar year's hydrological year.
    """
    months = dates.astype("datetime64[M]").astype(int) % 12 + 1
    years = dates.astype("datetime64[Y]").astype(int) + 1970
    # November and December belong to the next calendar year's hydrological year
    return np.where(months >= FIRST_MONTH, years + 1, years)


def hydrological_day_of_year(dates: NDArray[np.datetime64]) -> NDArray[np.int_]:
    """Compute day-of-year within the hydrological year.

    Parameters
    ----------
    dates : NDArray
        Array of dates (dtype datetime64[D]).

    Returns
    -------
    NDArray[np.int_]
        Day number (1 = 1 November, up to 365 or 366); from 1 March a leap year's
        days are one higher than a common year's (29 February is day 121).
    """
    hydro_years = hydrological_year(dates)
    # Start of each hydrological year is Nov 1 of the previous calendar year.
    # Construct Nov 1 by advancing 10 months from Jan 1 of (hydro_year - 1).
    prev_years = hydro_years - 1
    nov1 = prev_years.astype("U4").astype("datetime64[Y]") + np.timedelta64(
        FIRST_MONTH - 1, "M"
    )
    days: NDArray[np.int64] = (dates - nov1).astype(np.int64) + 1
    return days


def days_in_hydrological_year(years: NDArray[np.int_]) -> NDArray[np.int_]:
    """Count calendar days of hydrological years.

    Parameters
    ----------
    years : NDArray[np.int_]
        Hydrological years, named after the calendar year in which they end.

    Returns
    -------
    NDArray[np.int_]
        365, or 366 for a hydrological year that contains 29 February, that is
        when its name is a leap year (1 November 2019 - 31 October 2020 holds
        29 February 2020 and has 366 days).
    """
    names: NDArray[np.int_] = np.asarray(years, dtype=np.int_)
    leap = (names % 4 == 0) & ((names % 100 != 0) | (names % 400 == 0))
    days: NDArray[np.int_] = (365 + leap).astype(np.int_)
    return days


def hydrological_year_start(year: int) -> np.datetime64:
    """Return the first day of a hydrological year.

    Parameters
    ----------
    year : int
        Hydrological year, named after the calendar year in which it ends.

    Returns
    -------
    numpy.datetime64
        1 November of the calendar year before ``year`` (``datetime64[D]``).
    """
    return np.datetime64(f"{year - 1:04d}-{FIRST_MONTH:02d}-01", "D")


def days_of_usable_years(
    days: NDArray[np.datetime64],
    *,
    min_year_days: int = MIN_YEAR_DAYS,
    cut_years: Sequence[int] | None = None,
) -> UsableYears:
    """Tell which hydrological years of a series have annual values; refuse none.

    Parameters
    ----------
    days : NDArray
        The days with a value (``datetime64[D]``), at least one.
    min_year_days : int, optional
        The least number of days with a value, 1 to 366, by default 300; 366 asks for
        every day.
    cut_years : sequence of int, optional
        The years the record cuts, when ``days`` are a part of it; by default those
        of ``days`` (:func:`statystyk.record_cut_years`).

    Returns
    -------
    statystyk.UsableYears
        The years with a value, their days and which of them count.

    Raises
    ------
    CalculationError
        If no year has annual values (``details.reason`` ``no_whole_year``, with
        ``min_year_days``, ``cut_years``, ``short_years``, ``first_date`` and
        ``last_date``).
    """
    years = usable_years(days, min_year_days=min_year_days, cut_years=cut_years)
    if not years.used.any():
        first, last = str(days.min()), str(days.max())
        raise CalculationError(
            f"The days with a value, {first} to {last}, hold no hydrological year (1 "
            f"November - 31 October) with at least {min_year_days} of them that the "
            "record neither begins nor ends inside, so there are no annual values",
            details={
                "reason": "no_whole_year",
                "min_year_days": min_year_days,
                "cut_years": years.years[years.cut].tolist(),
                "short_years": years.years[~years.cut].tolist(),
                "first_date": first,
                "last_date": last,
            },
            hint="Give a longer record, or lower min_year_days for years with gaps.",
        )
    return years


def on_daily_calendar(
    values: NDArray[np.float64], dates: NDArray[np.datetime64]
) -> tuple[NDArray[np.datetime64], NDArray[np.float64]]:
    """Lay a dated series on the calendar of its days.

    Parameters
    ----------
    values : NDArray[np.float64]
        Values of the series; ``NaN`` marks a missing value.
    dates : NDArray
        Their dates, strictly increasing (days may be absent).

    Returns
    -------
    tuple of NDArray
        Every day from the first to the last date (``datetime64[D]``) and its value,
        ``NaN`` on a day whose date is absent or whose value is missing.
    """
    days = np.asarray(dates).astype("datetime64[D]")
    first = days[0]
    count = int((days[-1] - first).astype(np.int64)) + 1
    daily = np.full(count, np.nan)
    daily[(days - first).astype(np.int64)] = np.asarray(values, dtype=np.float64)
    calendar: NDArray[np.datetime64] = first + np.arange(count)
    return calendar, daily
