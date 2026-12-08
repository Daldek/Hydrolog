"""The regime of a station against its specs (Nogat CMP §6).

Range, type and property tests are generated from the four specs (CMP-6.5); the
limits hold their oracles: exact fractions of the Pardé means, of the spring share and
of the seasonality index and the criteria of Dynowska's types on the printed decimals
(CMP-6.2). The reference cases (``tests/fixtures/formulas/regime-cases.json``) are
IMGW-PIB's means of Kłodzko in 2010, the mean coefficients of Wrzesiński's (2017,
2018) Tables 1, Kłodzko's type of Perz (2019) and the seasonality indices of Sumner et
al. (2001) (CMP-6.1). The generic strategies draw the arrays of a series apart, so
they rarely draw days with their months: the strategy below draws series the formulas
compute, for the properties.
"""

import calendar
import csv
import math
from datetime import date
from fractions import Fraction
from pathlib import Path

import hypothesis.strategies as st
import numpy as np
import pytest
from hypothesis import given
from szkarpawa import recording_formulas
from szkarpawa.testing.formulas import ERRORS

from hydrolog.exceptions import InvalidParameterError
from hydrolog.nogat_formulas import (
    Case,
    ReferenceCase,
    assert_case,
    assert_limits,
    assert_properties,
    assert_property_contract,
    assert_within,
    load_cases,
    range_cases,
    run_case,
    strategies,
    type_cases,
)
from hydrolog.statistics.regime import (
    DYNOWSKA_REGIME_TYPE,
    HYDROLOGICAL_MONTHS,
    PARDE_COEFFICIENTS,
    SEASONALITY_INDEX,
    SPRING_SHARE,
    _calendar_months,
    _rational_means,
    dynowska_regime_type,
    flow_regime,
    parde_coefficients,
    seasonality_index,
    spring_share,
)

pytestmark = pytest.mark.formula

FIXTURES = Path(__file__).parents[1] / "fixtures"
CASES = FIXTURES / "formulas" / "regime-cases.json"
KLODZKO = FIXTURES / "imgw_klodzko"

FORMULAS = (
    (PARDE_COEFFICIENTS, parde_coefficients),
    (SPRING_SHARE, spring_share),
    (DYNOWSKA_REGIME_TYPE, dynowska_regime_type),
    (SEASONALITY_INDEX, seasonality_index),
)


def _generated() -> list:
    return [
        pytest.param(spec, function, param.values[0], id=f"{spec.name}:{param.id}")
        for spec, function in FORMULAS
        for param in range_cases(spec) + type_cases(spec)
    ]


@pytest.mark.parametrize(("spec", "function", "case"), _generated())
def test_ranges_and_types(spec, function, case: Case):
    run_case(spec, function, case, ERRORS)


@pytest.mark.parametrize(
    ("spec", "function"), FORMULAS, ids=[spec.name for spec, _ in FORMULAS]
)
def test_limits_and_oracles(spec, function):
    assert_limits(spec, function, ERRORS)


@pytest.mark.parametrize(
    ("spec", "function", "case"),
    [
        pytest.param(spec, function, case, id=case.case_id)
        for spec, function in FORMULAS
        for case in load_cases(CASES, spec.name)
    ],
)
def test_reference_cases(spec, function, case: ReferenceCase):
    assert_case(spec, function, case, ERRORS)


@given(inputs=strategies(PARDE_COEFFICIENTS))
def test_properties_of_parde_coefficients(inputs):
    assert_property_contract(PARDE_COEFFICIENTS, parde_coefficients, inputs, ERRORS)
    assert_properties(PARDE_COEFFICIENTS, parde_coefficients, inputs, ERRORS)


@given(inputs=strategies(SPRING_SHARE))
def test_properties_of_spring_share(inputs):
    assert_property_contract(SPRING_SHARE, spring_share, inputs, ERRORS)
    assert_properties(SPRING_SHARE, spring_share, inputs, ERRORS)


@given(inputs=strategies(DYNOWSKA_REGIME_TYPE))
def test_properties_of_dynowska_regime_type(inputs):
    assert_property_contract(DYNOWSKA_REGIME_TYPE, dynowska_regime_type, inputs, ERRORS)
    assert_properties(DYNOWSKA_REGIME_TYPE, dynowska_regime_type, inputs, ERRORS)


@given(inputs=strategies(SEASONALITY_INDEX))
def test_properties_of_seasonality_index(inputs):
    assert_property_contract(SEASONALITY_INDEX, seasonality_index, inputs, ERRORS)
    assert_properties(SEASONALITY_INDEX, seasonality_index, inputs, ERRORS)


# --- strategies of series the formulas compute -------------------------------------


@st.composite
def daily_series(draw) -> dict[str, np.ndarray]:
    """One to three years of daily discharge from a seeded gamma, some days missing."""
    rng = np.random.default_rng(draw(st.integers(0, 2**32 - 1)))
    start = draw(st.dates(min_value=date(1951, 1, 1), max_value=date(2020, 12, 31)))
    count = draw(st.integers(365, 3 * 365 + 40))
    days = np.datetime64(start) + np.arange(count)
    flows = rng.gamma(draw(st.floats(0.3, 3.0)), draw(st.floats(0.5, 80.0)), count)
    flows[rng.random(count) < draw(st.floats(0.0, 0.3))] = np.nan
    if draw(st.booleans()):
        flows[rng.integers(0, count)] = 0.0  # a dry day
    return {"values": flows, "month": _calendar_months(days)}


@given(inputs=daily_series())
def test_properties_of_daily_series(inputs):
    assert_property_contract(PARDE_COEFFICIENTS, parde_coefficients, inputs, ERRORS)
    assert_properties(PARDE_COEFFICIENTS, parde_coefficients, inputs, ERRORS)


# --- Pardé's coefficients ------------------------------------------------------------


def _kłodzko_2010() -> tuple[list[float], list[float]]:
    rows = list(
        csv.reader((KLODZKO / "imgw_150160180_codz_2010.csv").open(encoding="utf-8"))
    )[1:]
    days = []
    for row in rows:
        month = int(row[9])
        year = int(row[3]) - 1 if month >= 11 else int(row[3])
        days.append((date(year, month, int(row[5])), float(row[7])))
    days.sort()
    return [flow for _, flow in days], [float(day.month) for day, _ in days]


def test_the_coefficients_do_not_sum_to_twelve():
    """The convention of the annual mean: the coefficients weighted by the days of
    their months average one (Σ n_m K_m = N), so twelve of them sum to 12 only when
    every month has as many days; a gapless year of Kłodzko sums to 12.00029."""
    values, month = _kłodzko_2010()
    out = parde_coefficients(values, month)
    monthly, annual = _rational_means(values, month)
    exact_sum = sum((mean / annual for mean in monthly), Fraction(0))

    assert exact_sum != 12
    assert_within(
        math.fsum(out.parde.tolist()),
        float(exact_sum),
        rel=2e-15,
        reason="twelve coefficients of three roundings each against their exact sum",
    )
    assert abs(float(exact_sum) - 12.0) > 1e-4


def test_the_perz_coefficients_are_those_of_the_imgw_monthly_means():
    """The inputs of Perz's case come from the monthly means in the fixture: each
    month's mean of its years over the mean of all months weighted by their days."""
    rows = list(
        csv.reader(
            (KLODZKO / "imgw_150160180_mies_1971_2015.csv").open(encoding="utf-8")
        )
    )[1:]
    means: dict[int, list[Fraction]] = {month: [] for month in HYDROLOGICAL_MONTHS}
    weighted, days = Fraction(0), 0
    for row in rows:
        if row[5].strip() != "2" or float(row[7]) >= 99999:
            continue
        year, month, flow = int(row[3]), int(row[9]), Fraction(row[7])
        means[month].append(flow)
        calendar_year = year - 1 if month >= 11 else year
        length = calendar.monthrange(calendar_year, month)[1]
        weighted += flow * length
        days += length
    annual = weighted / days
    exact = [sum(means[m], Fraction(0)) / len(means[m]) / annual for m in means]
    (case,) = [
        case
        for case in load_cases(CASES, "dynowska_regime_type")
        if case.case_id == "perz2019_nysa_klodzka_klodzko_1971_2015"
    ]

    assert {len(years) for years in means.values()} == {44}
    assert_within(
        case.inputs["parde"],
        [float(value) for value in exact],
        rel=5e-15,
        reason="the audit's sequential float sums of 44 monthly means, up to 44 "
        "roundings, against exact fractions",
    )


def test_a_tiny_or_vanishing_mean():
    """Trap singular_at_bound: Q̄ divides every coefficient."""
    month = [float(m) for m in HYDROLOGICAL_MONTHS for _ in range(2)]
    tiny = parde_coefficients([0.0] * 23 + [1e-300], month)
    with pytest.raises(InvalidParameterError) as no_flow:
        parde_coefficients([0.0] * 24, month)
    with pytest.raises(InvalidParameterError) as underflow:
        parde_coefficients([0.0] * 23 + [5e-324], month)

    assert_within(
        tiny.parde[-1],
        12.0,
        rel=4.5e-16,
        reason="October holds the whole flow of its two days: (q/2)/(q/24), two "
        "roundings",
    )
    assert np.isfinite(tiny.parde).all()
    for refused in (no_flow, underflow):
        assert refused.value.details["reason"] == "precondition_failed"
        assert refused.value.details["constraint"] == "positive_mean"


def test_gaps_are_left_out_of_both_means():
    """Trap gap_propagation: a day without a value counts in neither mean."""
    values, month = _kłodzko_2010()
    gaps = np.array(values)
    gaps[::7] = np.nan
    kept = ~np.isnan(gaps)
    with_gaps = parde_coefficients(gaps, month)
    without = parde_coefficients(gaps[kept], np.array(month)[kept])

    assert np.array_equal(with_gaps.parde, without.parde)
    assert with_gaps.annual_mean == without.annual_mean


def test_a_century_of_days_keeps_the_exact_means():
    """Trap many_small_terms: 36,525 days summed by math.fsum against fractions."""
    rng = np.random.default_rng(20261119)
    days = np.arange(np.datetime64("1920-11-01"), np.datetime64("2020-11-01"))
    values = np.round(rng.gamma(2.0, 9.0, days.size), 3)
    month = _calendar_months(days)
    out = parde_coefficients(values, month)
    monthly, annual = _rational_means(values.tolist(), month.tolist())

    assert days.size == 36525
    assert_within(
        [*out.monthly_mean.tolist(), out.annual_mean],
        [*(float(mean) for mean in monthly), float(annual)],
        rel=4.5e-16,
        reason="a correctly rounded sum and one division against exact fractions",
    )


def test_flow_regime_refuses_a_negative_or_infinite_discharge():
    """A negative discharge was averaged and an infinite one taken for a gap (0.8)."""
    dates = np.datetime64("2020-11-01") + np.arange(365)
    for wrong in (-1.0, math.inf):
        flows = np.ones(365)
        flows[40] = wrong
        with pytest.raises(InvalidParameterError) as refused:
            flow_regime(flows, dates)

        assert refused.value.details["reason"] == "outside_physical_range"


# --- Dynowska's type -----------------------------------------------------------------


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(case, id=case.case_id)
        for case in load_cases(CASES, "dynowska_regime_type")
        if case.case_id.startswith("wrzesinski")
    ],
)
def test_the_rows_of_the_tables_lie_beyond_their_rounding_from_every_limit(
    case: ReferenceCase,
):
    """The class of a printed row holds at every corner of its rounding (CMP-6.1)."""
    half = case.printed_precision["parde"] / 2
    parde = np.array(case.inputs["parde"])
    deciding = [HYDROLOGICAL_MONTHS.index(m) for m in (3, 4, 6, 7, 8)]
    for corner in range(2 ** len(deciding)):
        moved = parde.copy()
        for bit, index in enumerate(deciding):
            moved[index] += half if corner >> bit & 1 else -half
        assert dynowska_regime_type(moved).code == case.expected["code"]


def test_the_formulas_record_their_versions():
    month = [float(m) for m in HYDROLOGICAL_MONTHS for _ in range(2)]
    with recording_formulas() as used:
        parde_coefficients([3.0] * 24, month)
        spring_share([10.0] * 12)
        dynowska_regime_type([1.0] * 12)
        seasonality_index([10.0] * 11 + [20.0])

    assert used == {spec.name: spec.formula_version for spec, _ in FORMULAS}
