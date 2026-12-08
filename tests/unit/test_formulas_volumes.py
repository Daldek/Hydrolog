"""The runoff volumes against the computation standard (Nogat CMP §6).

The runoff volumes are Tier B (CMP-2.2): the generator has no spec to work from, so
their reference cases (``tests/fixtures/formulas/daily-cases.json``, CMP-6.1) and their
oracles (sums in exact rational arithmetic, dates in :mod:`datetime`) are written here
by hand, on a seeded record with gaps and absent dates (CMP-6.7).
"""

import math
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import numpy as np
import pytest

from hydrolog.exceptions import InvalidParameterError
from hydrolog.nogat_formulas import UNITS, ReferenceCase, assert_within, load_cases
from hydrolog.statistics import runoff_volumes

pytestmark = pytest.mark.formula

CASES = Path(__file__).parents[1] / "fixtures" / "formulas" / "daily-cases.json"
DAY = UNITS["d"].factor  # 86,400 s, exact
SEED = 20261119


def _hydrological_year(day: date) -> int:
    return day.year + 1 if day.month >= 11 else day.year


def _calendar(days: list[date], values: list[float]) -> tuple[list[date], list[float]]:
    """Every day from the first to the last, NaN where none is given."""
    given_on = dict(zip(days, values, strict=True))
    span = (days[-1] - days[0]).days + 1
    every = [days[0] + timedelta(days=i) for i in range(span)]
    return every, [given_on.get(day, math.nan) for day in every]


@pytest.mark.parametrize(
    "case", load_cases(CASES, "runoff_volumes"), ids=lambda case: case.case_id
)
def test_reference_cases_of_the_volumes(case: ReferenceCase):
    days = np.arange(np.datetime64("2019-11-01"), np.datetime64("2021-11-01"))

    result = runoff_volumes(np.ones(days.size), days)

    assert [y.volume_m3 for y in result.years] == case.expected["volume_m3"]
    assert result.mean_annual_volume_m3 == case.expected["mean_annual_volume_m3"]


def test_the_volumes_are_the_exact_sums():
    """Three hydrological years from 2019-11-01: 2020 (366 days) and 2021 complete,
    2022 with gaps and absent dates."""
    rng = np.random.default_rng(SEED + 2)
    flows = np.round(rng.gamma(1.2, 2.0, 1096), 2)
    later = np.arange(1096) >= 731
    flows[later & (rng.random(1096) < 0.05)] = np.nan
    kept = ~later | (rng.random(1096) >= 0.04)
    all_days = [date(2019, 11, 1) + timedelta(days=i) for i in range(1096)]
    days = [day for day, keep in zip(all_days, kept, strict=True) if keep]
    flows = flows[kept]
    every, daily = _calendar(days, flows.tolist())

    result = runoff_volumes(flows, np.array(days, dtype="datetime64[D]"))

    for row in result.years:
        mine = [
            (d, v)
            for d, v in zip(every, daily, strict=True)
            if _hydrological_year(d) == row.year
        ]
        known = [Fraction(v) * DAY for _, v in mine if not math.isnan(v)]
        start = date(row.year - 1, 11, 1)
        calendar_days = (date(row.year, 11, 1) - start).days
        complete = len(known) == calendar_days
        assert (row.days, row.days_with_data, row.complete) == (
            calendar_days,
            len(known),
            complete,
        )
        assert_within(
            row.volume_m3,
            float(sum(known, Fraction(0))),
            rel=4e-15,
            reason="a pairwise sum of up to 366 volumes, each the correctly rounded "
            "product of a flow and the exact day",
        )
        for month in row.months:
            days_of = [
                v for d, v in mine if d.month == month.month and not math.isnan(v)
            ]
            if not days_of:
                assert month.volume_m3 is None
                continue
            assert_within(
                month.volume_m3,
                float(sum((Fraction(v) * DAY for v in days_of), Fraction(0))),
                rel=4e-15,
                reason="a pairwise sum of up to 31 volumes",
            )
    complete_years = [row for row in result.years if row.complete]
    assert complete_years, "the seeded record keeps its first year complete"
    assert_within(
        result.mean_annual_volume_m3,
        float(
            sum((Fraction(row.volume_m3) for row in complete_years), Fraction(0))
            / len(complete_years)
        ),
        rel=4.5e-16,
        reason="the mean of the complete years' volumes rounds once",
    )
    cumulative = [
        (d, v)
        for d, v in zip(every, daily, strict=True)
        if _hydrological_year(d) == result.cumulative_year
    ]
    running = Fraction(0)
    expected = []
    for _, v in cumulative:
        running += Fraction(0) if math.isnan(v) else Fraction(v) * DAY
        expected.append(float(running))
    start = date(result.cumulative_year - 1, 11, 1)
    lead = (cumulative[0][0] - start).days  # days of the year before the record
    assert_within(
        result.cumulative_volume_m3[lead:],
        expected,
        rel=1e-13,
        reason="NumPy's cumsum adds the days in order: up to 366 roundings of a "
        "growing sum",
    )


def test_dates_that_do_not_increase_are_refused():
    """Before 0.9.0 a repeated date let the later value overwrite the earlier, without
    a word."""
    dates = np.array(["2021-01-01", "2021-01-02", "2021-01-02"], dtype="datetime64[D]")

    with pytest.raises(InvalidParameterError, match="increase strictly"):
        runoff_volumes(np.array([1.0, 2.0, 3.0]), dates)
