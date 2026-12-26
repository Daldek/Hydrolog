"""The characteristic values and the hydrological year against their sources.

The Tier B formulas of :mod:`hydrolog.statistics.characteristic` and
:mod:`hydrolog.statistics._hydrological_year`, the hydrological year of IMGW-PIB and
the characteristic values, are checked against the cases of IMGW-PIB's public data
and yearbooks in ``tests/fixtures/formulas/characteristic-cases.json``, on the station
files of ``tests/oracles/characteristic/`` (IMGW-PIB's data, processed: its
attribution lies beside them); the reference module asserts Tier A cases only, so
these are compared here within the printed precision of their source.
"""

import csv
import math
import statistics
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest
from numpy.typing import NDArray
from statystyk import (
    days_in_hydrological_year,
    hydrological_year,
    hydrological_year_start,
)

from hydrolog.nogat_formulas import ReferenceCase, assert_within, load_cases
from hydrolog.statistics._hydrological_year import hydrological_day_of_year
from hydrolog.statistics.characteristic import (
    HalfYearPart,
    HalfYearValues,
    annual_extremes_from_half_years,
    calculate_characteristic_values,
    characteristic_values_from_half_years,
)

pytestmark = pytest.mark.formula

ROOT = Path(__file__).parents[2]
CASES = ROOT / "tests" / "fixtures" / "formulas" / "characteristic-cases.json"
ORACLES = ROOT / "tests" / "oracles" / "characteristic"


# --- Tier B: the hydrological year and the characteristic values -------------------


def _case(formula: str, case_id: str) -> ReferenceCase:
    (found,) = [c for c in load_cases(CASES, formula) if c.case_id == case_id]
    return found


def _within_print(case: ReferenceCase, name: str, actual: float) -> None:
    """Assert an output within half a unit of its printed digit and the tolerance."""
    expected = float(case.expected[name])  # type: ignore[arg-type]
    allowed = case.printed_precision.get(name, 0.0) / 2
    if case.tolerance is not None:
        allowed += (case.tolerance.abs or 0.0) + (case.tolerance.rel or 0.0) * abs(
            expected
        )
    assert_within(
        actual,
        expected,
        abs=allowed,
        reason=f"{case.case_id}: half a unit of the printed {name} (CMP-6.1)",
    )


def test_the_hydrological_calendar_is_imgw_pibs():
    dates = np.array(
        _case("hydrological_year", "imgw_hydrological_year_calendar").inputs["dates"],
        dtype="datetime64[D]",
    )
    year = _case("hydrological_year", "imgw_hydrological_year_calendar")
    day = _case("hydrological_day_of_year", "imgw_hydrological_year_calendar")
    length = _case("days_in_hydrological_year", "imgw_hydrological_year_calendar")
    start = _case("hydrological_year_start", "imgw_year_and_half_year_starts")

    assert hydrological_year(dates).tolist() == year.expected["hydrological_year"]
    assert hydrological_day_of_year(dates).tolist() == day.expected["day_of_year"]
    years = np.array(length.inputs["years"])
    assert days_in_hydrological_year(years).tolist() == length.expected["days_in_year"]
    starts = [str(hydrological_year_start(y)) for y in start.inputs["years"]]
    assert starts == start.expected["start"]


def _rows(name: str) -> list[dict[str, str]]:
    with (ORACLES / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def _daily_flows() -> tuple[NDArray[np.float64], NDArray[np.datetime64]]:
    """The daily discharges of a CODZ file, by calendar date."""
    days, flows = [], []
    for row in _rows("imgw_150160180_codz_2010.csv"):
        hydro, month = int(row["COROKH"]), int(row["COMSCK"])
        year = hydro - 1 if month >= 11 else hydro
        days.append(f"{year:04d}-{month:02d}-{int(row['CODZIEN']):02d}")
        flows.append(float(row["COPRZP"]))
    dates = np.array(days, dtype="datetime64[D]")
    order = np.argsort(dates)
    return np.array(flows)[order], dates[order]


def _half_years(name: str) -> HalfYearValues:
    """IMGW-PIB's half-year characteristics of a POLR file.

    PLWSKP 13 is the winter, 14 the summer, 15 the year; PLWSKEX 1 the minimum, 2 the
    mean, 3 the maximum; a repeated extremum keeps the date of its first row, and an
    extremum dated by its month alone (repeated on many days) has no date.
    """
    found: dict[int, dict[tuple[str, str], tuple[float, str | None]]] = {}
    for row in _rows(name):
        value = float(row["PLWLKS"])
        if value >= 99999.0:  # a break in observations
            continue
        start = (row["PLRKKLOD"], row["PLMCOD"], row["PLDZOD"])
        date = (
            "{:04d}-{:02d}-{:02d}".format(*(int(part) for part in start))
            if all(part.strip() for part in start)
            else None
        )
        key = (row["PLWSKP"].strip(), row["PLWSKEX"].strip())
        found.setdefault(int(row["PLROKH"]), {}).setdefault(key, (value, date))
    years = sorted(found)
    blank: tuple[float, str | None] = (math.nan, None)

    def values(part: str, kind: str) -> NDArray[np.float64]:
        return np.array([found[y].get((part, kind), blank)[0] for y in years])

    def dates(part: str, kind: str) -> tuple[str | None, ...]:
        return tuple(found[y].get((part, kind), blank)[1] for y in years)

    def half(part: str) -> HalfYearPart:
        return HalfYearPart(
            values(part, "1"),
            values(part, "2"),
            values(part, "3"),
            dates(part, "1"),
            dates(part, "3"),
        )

    return HalfYearValues(
        np.array(years, dtype=np.int64), half("13"), half("14"), values("15", "2")
    )


def test_the_daily_means_of_klodzko_are_imgw_pibs():
    case = _case(
        "characteristic_first_degree", "imgw_klodzko_hy2010_means_daily_vs_published"
    )
    flows, dates = _daily_flows()

    (year,) = calculate_characteristic_values(flows, dates, "Q").years

    _within_print(case, "SQ_winter", year.winter.mean or math.nan)
    _within_print(case, "SQ_summer", year.summer.mean or math.nan)
    _within_print(case, "SQ_year", year.annual.mean or math.nan)
    assert (year.winter.days, year.summer.days, year.annual.days) == (
        case.expected["days_winter"],
        case.expected["days_summer"],
        case.expected["days_year"],
    )
    assert year.annual.days_with_data == year.annual.days


def test_the_daily_extremes_of_klodzko_are_milder_than_imgw_pibs():
    """The declared discrepancy (CMP-5.2) holds as its cause says: IMGW-PIB's
    extremes are of all observations, so they bound those of the daily means."""
    case = _case(
        "characteristic_first_degree",
        "imgw_klodzko_hy2010_extremes_daily_vs_published",
    )
    flows, dates = _daily_flows()

    (year,) = calculate_characteristic_values(flows, dates, "Q").years

    assert case.status == "discrepancy"
    published = case.expected
    assert (year.summer.max or 0.0) < published["WQ_summer"]
    assert (year.winter.max or 0.0) < published["WQ_winter"]
    assert (year.winter.min or 0.0) > published["NQ_winter"]
    assert (year.summer.min or 0.0) > published["NQ_summer"]


def test_the_half_years_of_klodzko_give_imgw_pibs_annual_values():
    case = _case("characteristic_from_half_years", "imgw_klodzko_hy2010_half_years")

    result = characteristic_values_from_half_years(
        _half_years("imgw_150160180_polr_Q_2010.csv"), "Q"
    )

    (year,) = result.years
    assert (year.annual.max, year.annual.max_date) == (
        case.expected["WQ_year"],
        case.expected["WQ_year_date"],
    )
    assert (year.annual.min, year.annual.min_date) == (
        case.expected["NQ_year"],
        case.expected["NQ_year_date"],
    )
    assert year.annual.mean == case.expected["SQ_year"]
    assert year.winter.max == case.expected["WQ_winter"]
    assert year.summer.min == case.expected["NQ_summer"]


def test_the_annual_stages_of_the_yearbook_are_the_larger_half_year_maximum():
    case = _case(
        "characteristic_from_half_years", "rh2024_raciborz_miedonia_half_years"
    )
    winter, summer = case.inputs["winter"], case.inputs["summer"]

    def part(values: dict[str, float]) -> HalfYearPart:
        return HalfYearPart(
            np.array([values["min"]]),
            np.array([values["mean"]]),
            np.array([values["max"]]),
            (None,),
            (None,),
        )

    half = HalfYearValues(
        np.array([2024]),
        part(winter),
        part(summer),
        np.array([case.inputs["annual_mean"]], dtype=np.float64),
    )
    (year,) = characteristic_values_from_half_years(half, "H").years

    assert year.annual.max == case.expected["WW_year"]
    assert year.annual.min == case.expected["NW_year"]
    assert year.annual.mean == case.expected["SW_year"]


def test_the_second_degree_of_klodzko_1971_2015_is_exact():
    """The annual maxima, means and minima of IMGW-PIB's half-years of 1971-2015 (no
    hydrological year 1997 in the file): the larger half-year maximum and the smaller
    minimum taken here row by row, their highest, mean, median and lowest by the
    statistics module and exact fractions."""
    half = _half_years("imgw_150160180_polr_Q_1971_2015.csv")
    result = characteristic_values_from_half_years(half, "Q")
    maxima = annual_extremes_from_half_years(half, "max")
    both = np.isfinite(half.winter.max) & np.isfinite(half.summer.max)
    oracle = {
        "w": [max(w, s) for w, s in zip(half.winter.max, half.summer.max, strict=True)],
        "s": half.annual_mean.tolist(),
        "n": [min(w, s) for w, s in zip(half.winter.min, half.summer.min, strict=True)],
    }

    assert 1997 not in half.years.tolist() and half.years.size == 44
    assert maxima.years.tolist() == half.years[both].tolist()
    assert maxima.values.tolist() == [
        v for v, b in zip(oracle["w"], both, strict=True) if b
    ]
    for letter, annual in oracle.items():
        known = [float(v) for v in annual if math.isfinite(v)]
        exact_mean = float(sum(map(Fraction, known), Fraction(0)) / len(known))
        assert getattr(result, f"w{letter}x") == max(known)
        assert getattr(result, f"n{letter}x") == min(known)
        assert getattr(result, f"z{letter}x") == statistics.median(known)
        assert_within(
            getattr(result, f"s{letter}x"),
            exact_mean,
            rel=1e-15,
            reason="the exact mean of 44 values against numpy's pairwise sum: a few "
            "ulp",
        )
