"""The low flows against the computation standard (Nogat CMP §6).

The Fisher-Tippett distribution of annual minima is a Tier A formula: range, type and
property tests are generated from the spec (CMP-6.5); the limit holds the
maximum-likelihood GEV of the negated minima; R's evd and extRemes are compared in
``test_maximum_likelihood.py``. The function is given to the assertions through
:func:`as_standard` (ADR-0050, point 3). The smoke cases of the computations it
delegates to SciPy (CMP-1.2) follow it.

The low-flow sequences with their deficit volumes are Tier B (CMP-2.2): the generator
has no spec to work from, so their reference cases
(``tests/fixtures/formulas/daily-cases.json``, CMP-6.1) and their oracles (runs found
day by day in a loop, sums in exact rational arithmetic, dates in :mod:`datetime`) are
written here by hand, on small samples, ties at the threshold, zeros, constant series
and seeded series with gaps (CMP-6.7).
"""

import math
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from hypothesis import given
from scipy.stats import genextreme, kstest, uniform
from szkarpawa import recording_formulas
from szkarpawa.testing.formulas import ERRORS, as_standard

from hydrolog._warnings import NegativeQuantiles
from hydrolog.nogat_formulas import (
    UNITS,
    Case,
    ReferenceCase,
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
from hydrolog.operations import stats_low_flow_sequences
from hydrolog.statistics.low_flows import (
    FISHER_TIPPETT,
    LowFlowAnalysis,
    fisher_tippett_minima,
)

pytestmark = pytest.mark.formula

CASES = Path(__file__).parents[1] / "fixtures" / "formulas" / "daily-cases.json"
DAY = UNITS["d"].factor  # 86,400 s, exact
SEED = 20261119


@pytest.mark.parametrize(
    "case",
    [
        pytest.param(case.values[0], id=case.id)
        for case in range_cases(FISHER_TIPPETT) + type_cases(FISHER_TIPPETT)
    ],
)
def test_ranges_and_types(case: Case):
    run_case(FISHER_TIPPETT, as_standard(fisher_tippett_minima), case, ERRORS)


def test_limits_and_oracles():
    assert_limits(FISHER_TIPPETT, as_standard(fisher_tippett_minima), ERRORS)


@given(inputs=strategies(FISHER_TIPPETT))
def test_fisher_tippett_properties(inputs):
    function = as_standard(fisher_tippett_minima)
    assert_property_contract(FISHER_TIPPETT, function, inputs, ERRORS)
    assert_properties(FISHER_TIPPETT, function, inputs, ERRORS)


def test_negative_discharges_are_gaps_and_negative_stages_are_kept():
    """A gap where a discharge would be below 0, with the notice; a stage keeps it."""
    minima = [0.0562, 0.0261, 0.0226, 0.0567, 0.0203, 0.0386, 0.0455, 0.0176, 0.06]
    minima += [0.0429, 0.049, 0.03, 0.0334, 0.0388, 0.0369, 0.0541, 0.0452, 0.0331]
    minima += [0.0007, 0.0678]
    periods = [10.0, 100.0]

    with pytest.warns(NegativeQuantiles):
        discharge = fisher_tippett_minima(minima, periods, "discharge")
    stage = fisher_tippett_minima(minima, periods, "stage")

    assert np.isnan(discharge.quantiles[1])
    assert stage.quantiles[1] < 0.0
    assert discharge.quantiles[0] == stage.quantiles[0] > 0.0


def test_the_formula_records_its_version():
    with recording_formulas() as used:
        fisher_tippett_minima([27.3, 38.0, 72.9, 53.6, 45.7, 6.0], [10.0], "stage")

    assert used["fisher_tippett_minima"] == FISHER_TIPPETT.formula_version


# --- the computations delegated to SciPy (CMP-1.2) -----------------------------------


def test_the_delegated_ks_test_gives_the_exact_statistic_and_p():
    """DELEGATED kolmogorov_smirnov_test: D and the exact p of three values."""
    found = kstest([0.05, 0.1, 0.2], uniform.cdf)

    assert_within(
        [found.statistic, found.pvalue],
        [0.8, 2.0 * 0.2**3],
        rel=1e-12,
        reason="D = 1 - 0.2 by hand; p = 2 (1 - D)**3, the exact distribution of D of "
        "three values for D >= 2/3, which scipy computes for small samples",
    )


def test_the_delegated_distribution_function_is_the_closed_form():
    """DELEGATED distribution_functions: F of the GEV at one point."""
    assert_within(
        genextreme.cdf(1.0, 0.5),
        math.exp(-0.25),
        rel=1e-14,
        reason="exp(-(1 - c x)**(1/c)) by hand, within a few ulp",
    )


# --- the low-flow sequences and their volumes (Tier B) --------------------------------


def _days(first: str, count: int) -> np.ndarray:
    return np.datetime64(first, "D") + np.arange(count)


def _runs_by_loop(
    flags: list[bool], min_duration: int, max_gap: int
) -> list[tuple[int, int]]:
    """Runs found day by day: the open run grows over a flagged day that follows it
    directly or after fewer than ``max_gap`` other days."""
    runs: list[tuple[int, int]] = []
    start = end = -1
    for day, flag in enumerate(flags):
        if not flag:
            continue
        if start >= 0 and (day == end + 1 or day - end - 1 < max_gap):
            end = day
            continue
        if start >= 0:
            runs.append((start, end))
        start = end = day
    if start >= 0:
        runs.append((start, end))
    return [(first, last) for first, last in runs if last - first + 1 >= min_duration]


def _hydrological_year(day: date) -> int:
    return day.year + 1 if day.month >= 11 else day.year


def _seeded_record(count: int, seed: int) -> tuple[list[date], list[float]]:
    """Daily flows of ``count`` days from 2019-10-15 with NaN gaps and absent dates,
    rounded to 0.1 m3/s so that ties and values at a threshold occur."""
    rng = np.random.default_rng(seed)
    flows = np.round(rng.gamma(1.2, 2.0, count), 1)
    flows[rng.random(count) < 0.05] = np.nan
    flows[rng.random(count) < 0.03] = 0.0
    first = date(2019, 10, 15)
    kept = rng.random(count) >= 0.04  # the absent dates
    days = [first + timedelta(days=i) for i in range(count) if kept[i]]
    return days, [float(v) for v, keep in zip(flows, kept, strict=True) if keep]


def _calendar(days: list[date], values: list[float]) -> tuple[list[date], list[float]]:
    """Every day from the first to the last, NaN where none is given."""
    given_on = dict(zip(days, values, strict=True))
    span = (days[-1] - days[0]).days + 1
    every = [days[0] + timedelta(days=i) for i in range(span)]
    return every, [given_on.get(day, math.nan) for day in every]


def _sequences_by_loop(
    values: list[float], threshold: float, min_duration: int, max_gap: int
) -> list[tuple[int, int, int, float, Fraction, Fraction, int]]:
    """Low-flow sequences of a calendar series: runs day by day, deficits and means in
    exact rational arithmetic, over the days with a value."""
    below = [not math.isnan(v) and v < threshold for v in values]
    out = []
    for first, last in _runs_by_loop(below, min_duration, max_gap):
        known = [Fraction(v) for v in values[first : last + 1] if not math.isnan(v)]
        deficit = sum(
            (max(Fraction(threshold) - v, Fraction(0)) for v in known), Fraction(0)
        )
        out.append(
            (
                first,
                last,
                last - first + 1,
                float(min(known)),
                sum(known, Fraction(0)) / len(known),
                deficit,
                last - first + 1 - len(known),
            )
        )
    return out


@pytest.mark.parametrize(
    "case", load_cases(CASES, "low_flow_sequences"), ids=lambda case: case.case_id
)
def test_reference_cases_of_the_low_flow_sequences(case: ReferenceCase):
    inputs: dict[str, Any] = dict(case.inputs)
    flows = [math.nan if v is None else v for v in inputs["flows"]]

    found = LowFlowAnalysis(np.array(flows), _days("2021-06-01", len(flows)))
    result = found.detect_sequences(
        threshold=inputs["threshold"],
        min_duration_days=inputs["min_duration_days"],
        max_gap_days=inputs["max_gap_days"],
    )

    assert [s.duration_days for s in result.sequences] == case.expected["duration_days"]
    assert [s.min_flow for s in result.sequences] == case.expected["min_flow"]


@pytest.mark.parametrize(
    ("flows", "threshold"),
    [
        ([1.0, 1.0, 1.0, 10.0, 1.0, 1.0, 1.0], 2.0),  # lfstat's test: deficit 6
        ([2.0, 2.0, 2.0, 2.0, 2.0], 2.0),  # a constant series at the threshold
        ([0.5, 0.5, 0.5, 0.5, 0.5], 2.0),  # a constant series below it
        ([0.0, 0.0, 3.0, 0.0, math.nan, 0.0], 1.0),  # zeros and a gap
        ([0.3], 1.0),  # one day
    ],
)
def test_small_samples_ties_zeros_and_constant_series(flows, threshold):
    expected = _sequences_by_loop(flows, threshold, 1, 4)

    result = LowFlowAnalysis(
        np.array(flows), _days("2021-06-01", len(flows))
    ).detect_sequences(threshold=threshold, min_duration_days=1, max_gap_days=4)

    assert [
        (s.start_index, s.end_index, s.duration_days, s.min_flow, s.missing_days)
        for s in result.sequences
    ] == [(first, last, d, low, gaps) for first, last, d, low, _, _, gaps in expected]
    assert_within(
        [[s.mean_flow, s.deficit_volume] for s in result.sequences] or np.empty((0, 2)),
        [[float(mean), float(deficit)] for *_, mean, deficit, _ in expected]
        or np.empty((0, 2)),
        rel=4.5e-16,
        reason="a few values of one decimal digit: the means and deficits round once "
        "or twice",
    )


@pytest.mark.parametrize("seed", [SEED, SEED + 1])
def test_the_sequences_and_their_deficits_are_the_exact_ones(seed):
    days, values = _seeded_record(1500, seed)
    every, daily = _calendar(days, values)
    expected = _sequences_by_loop(daily, 2.4, 5, 4)

    result = LowFlowAnalysis(
        np.array(values), np.array(days, dtype="datetime64[D]")
    ).detect_sequences(threshold=2.4)

    assert [
        (str(days[s.start_index]), str(days[s.end_index]), s.duration_days)
        for s in result.sequences
    ] == [
        # a sequence starts and ends on a day below the threshold, which has a date
        (str(every[first]), str(every[last]), d)
        for first, last, d, *_ in expected
    ]
    assert [(s.min_flow, s.missing_days) for s in result.sequences] == [
        (low, gaps) for _, _, _, low, _, _, gaps in expected
    ]
    assert_within(
        [[s.mean_flow, s.deficit_volume] for s in result.sequences],
        [[float(mean), float(deficit)] for *_, mean, deficit, _ in expected],
        rel=1e-14,
        reason="NumPy's pairwise sums of up to a few hundred terms of one rounding "
        "each against the exact rational sums",
    )
    assert_within(
        result.total_deficit,
        float(sum((deficit for *_, deficit, _ in expected), Fraction(0))),
        rel=1e-14,
        reason="the deficits summed in a Python loop, each within 1e-14",
    )


def test_the_deficit_volumes_in_m3_are_the_exact_ones():
    days, values = _seeded_record(1500, SEED)
    every, daily = _calendar(days, values)
    expected = _sequences_by_loop(daily, 2.4, 5, 4)

    result = stats_low_flow_sequences(
        values=[None if math.isnan(v) else v for v in values],
        dates=[str(day) for day in days],
        threshold=2.4,
        parameter="Q",
    ).result

    assert_within(
        [s.deficit_volume_m3 for s in result.sequences],
        [float(deficit * DAY) for *_, deficit, _ in expected],
        rel=1e-14,
        reason="the deficit in m3/s x d times the exact 86,400 s/d: the deficit's "
        "pairwise sum within 1e-14 and one rounding of the product",
    )
    yearly: dict[int, Fraction] = {}
    for first, *_, deficit, _ in expected:
        year = _hydrological_year(every[first])
        yearly[year] = yearly.get(year, Fraction(0)) + deficit
    assert_within(
        [y.deficit_volume_m3 for y in result.years],
        [float(yearly.get(y.year, Fraction(0)) * DAY) for y in result.years],
        rel=1e-14,
        abs=0.0,
        reason="the deficits of the sequences that start in the year, summed, times "
        "the day",
    )
    assert_within(
        result.total_deficit_volume_m3,
        float(sum((deficit for *_, deficit, _ in expected), Fraction(0)) * DAY),
        rel=1e-14,
        reason="the sum of the deficits times the day",
    )
