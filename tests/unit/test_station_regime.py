"""Station regime analyses of plan 2026-11-13 (S3): published worked examples.

Sources of the expected values:

* Sen's slope, its interval and the Mann-Kendall S: Gilbert, R.O. (1987), Statistical
  Methods for Environmental Pollution Monitoring, Example 16.5 (pp. 218-219) and
  Exercises 16.1-16.3 with their answers (p. 224).
* Dynowska's regime types: the mean Pardé coefficients of the five types in
  Wrzesiński, D. (2018), Badania Fizjograficzne A69, Table 1 (pp. 253-254).
* Walsh and Lawler's (1981) seasonality index: its bounds 0 and 1.83.
* The Lyne and Hollick filter: the data and BFIs of Ladson et al. (2013), Australasian
  Journal of Water Resources 17(1), as published with the authors' code
  (github.com/TonyLadson/BaseflowSeparation_LyneHollick, ``BFI_example.R``).
* Without a published example (computed by hand in the comments): Pardé's coefficients,
  the circular mean date, the harmonics of an exact sinusoid, the recession constant of
  an exponential recession.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pytest

from hydrolog.exceptions import CalculationError, InvalidParameterError
from hydrolog.statistics import (
    annual_cycle,
    circular_mean_date,
    dynowska_regime_type,
    flow_regime,
    lyne_hollick_filter,
    recession_constant,
    seasonality_index,
    sen_slope,
)
from hydrolog.tool import TOOL

# Ladson et al. (2013): 67 daily flows of the Bass River at Loch [ML/d].
BASS_RIVER = [
    5, 7, 108, 117, 57, 36, 26, 95, 1169, 308, 144, 89, 62, 48, 40, 35, 73, 82, 342,
    393, 310, 275, 260, 245, 256, 141, 119, 934, 382, 158, 96, 122, 103, 83, 67, 148,
    366, 161, 119, 82, 330, 294, 261, 266, 153, 247, 703, 498, 286, 163, 124, 85, 94,
    81, 62, 47, 37, 30, 26, 24, 24, 22, 21, 20, 19, 18, 18,
]  # fmt: skip

# Wrzesiński (2018), Table 1: the mean Pardé coefficients (XI-X) of each regime type.
WRZESINSKI_TABLE_1 = {
    1: [1.03, 1.10, 1.12, 1.14, 1.21, 1.12, 0.96, 0.86, 0.85, 0.82, 0.86, 0.93],
    2: [0.93, 1.08, 1.16, 1.25, 1.52, 1.35, 0.95, 0.77, 0.76, 0.71, 0.71, 0.81],
    3: [0.88, 1.12, 1.23, 1.36, 1.90, 1.60, 0.89, 0.62, 0.61, 0.54, 0.55, 0.70],
    4: [0.74, 0.85, 0.85, 0.93, 1.45, 1.46, 1.12, 1.08, 1.15, 0.87, 0.79, 0.69],
    5: [0.71, 0.74, 0.72, 0.76, 1.13, 1.28, 1.27, 1.31, 1.36, 1.04, 0.91, 0.77],
}


def days(first: str, count: int) -> list[str]:
    start = np.datetime64(first, "D")
    return [str(day) for day in start + np.arange(count)]


def envelope(command: str, **options: Any) -> dict[str, Any]:
    return TOOL.run_command(command, options).to_dict()


class TestSenSlope:
    def test_gilbert_example_16_5_with_two_values_in_a_time_period(self):
        times = np.array([1, 1, 1, 2, 3, 3, 4, 5], dtype=float)
        data = np.array([10, 22, 21, 30, 22, 30, 40, 40], dtype=float)
        estimate = sen_slope(data, times, var_s=58.1, alpha=0.10)
        # 24 slopes (the pairs of one time period have none), median 5.5; the 90 %
        # interval interpolates between the 5th and 6th and the 19th and 20th slopes
        assert estimate.n_slopes == 24
        assert estimate.slope == 5.5
        assert estimate.lower == pytest.approx(2.6, abs=0.05)
        assert estimate.upper == pytest.approx(9.3, abs=0.05)


class TestRegime:
    @pytest.mark.parametrize("code", sorted(WRZESINSKI_TABLE_1))
    def test_the_mean_coefficients_of_wrzesinski_2018_give_their_type(self, code):
        assert dynowska_regime_type(WRZESINSKI_TABLE_1[code]).code == code

    def test_the_spring_and_summer_months_that_decide(self):
        # type 4: April 1.46 over March 1.45; July 1.15 is at least the mean flow but
        # below 0.95 of the spring coefficient
        criteria = dynowska_regime_type(WRZESINSKI_TABLE_1[4]).criteria
        assert (criteria.spring_month, criteria.spring_coefficient) == (4, 1.46)
        assert (criteria.summer_month, criteria.summer_coefficient) == (7, 1.15)

    def test_pardé_coefficients_share_and_index_of_a_spring_flood(self):
        # hydrological year 2021 (365 days): 3 m³/s in March and April, 1 otherwise
        dates = np.datetime64("2020-11-01") + np.arange(365)
        months = dates.astype("datetime64[M]").astype(int) % 12 + 1
        flows = np.where((months == 3) | (months == 4), 3.0, 1.0)
        regime = flow_regime(flows, dates)
        annual = (365 + 2 * 61) / 365  # the mean of the days
        assert regime.months == [11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        assert regime.annual_mean == pytest.approx(annual)
        assert regime.parde[4] == pytest.approx(3 / annual)  # March, fifth of XI-X
        assert regime.parde[0] == pytest.approx(1 / annual)
        # volumes, the means times the days of the month (28.25 for February), January
        # to December; 487.25 in all
        volumes = np.array([31, 28.25, 93, 90, 31, 30, 31, 31, 30, 31, 30, 31])
        assert regime.spring_share == pytest.approx((93 + 90) / 487.25)
        assert regime.seasonality_index == pytest.approx(
            np.abs(volumes - 487.25 / 12).sum() / 487.25
        )
        assert regime.regime_type.code == 3  # a spring coefficient of 2.25 > 1.80

    def test_walsh_and_lawler_bounds(self):
        assert seasonality_index([10.0] * 12) == 0.0
        assert seasonality_index([12.0] + [0.0] * 11) == pytest.approx(11 / 6)

    def test_a_month_without_a_value_is_a_calculation_error(self):
        dates = [day for day in days("2020-11-01", 365) if day[5:7] != "07"]
        with pytest.raises(CalculationError) as caught:
            TOOL.run_command(
                "stats regime", {"values": [1.0] * len(dates), "dates": dates}
            )
        assert caught.value.details == {"reason": "missing_months", "months": [7]}

    def test_the_period_and_its_notice(self):
        dates = days("2019-11-01", 731)  # hydrological years 2020 and 2021
        values = [1.0 + (index % 365) / 365 for index in range(731)]
        result = envelope(
            "stats regime", values=values, dates=dates, first_year=2021, last_year=2021
        )
        document = result["result"]
        assert (document["first_year"], document["last_year"]) == (2021, 2021)
        assert document["period_years"] == 1
        assert [n["code"] for n in result["notices"]] == ["short_reference_period"]


class TestSeasonality:
    def test_the_mean_of_dates_symmetric_about_a_day(self):
        mean = circular_mean_date(["2001-03-22", "2001-04-11"])  # days 81 and 101
        # the mean angle is that of day 91 (1 April) of the common year, read back on
        # a year of 365.25 days: (91 - 0.5) * 365.25 / 365 + 0.5
        assert mean.mean_day == pytest.approx(90.5 * 365.25 / 365 + 0.5)
        assert mean.mean_date == "04-01"
        assert mean.concentration == pytest.approx(math.cos(2 * math.pi * 10 / 365))

    def test_the_mean_crosses_the_new_year(self):
        mean = circular_mean_date(["2000-12-27", "2001-01-06"])
        assert mean.mean_date == "01-01"
        assert mean.concentration > 0.99


class TestHarmonics:
    def test_an_exact_sinusoid_is_recovered(self):
        dates, steps = [], []
        for year, length in ((2020, 366), (2021, 365), (2022, 365)):
            dates.append(np.datetime64(f"{year - 1}-11-01") + np.arange(length))
            steps.append(np.arange(length, dtype=float))  # t = 0 on 1 November
        t = np.concatenate(steps)
        values = 10 + 7 * np.cos(2 * np.pi * (t - 200) / 365.25)
        values += 0.5 * np.cos(4 * np.pi * (t - 30) / 365.25)
        cycle = annual_cycle(values, np.concatenate(dates), 2)
        fit = cycle.period
        first, second = fit.harmonics
        assert fit.mean == pytest.approx(10.0)
        assert first.amplitude == pytest.approx(7.0)
        assert first.phase_day == pytest.approx(201.0)  # t = 200 is day 201
        assert second.amplitude == pytest.approx(0.5)
        assert second.phase_day == pytest.approx(31.0)
        assert fit.r_squared == pytest.approx(1.0)
        assert first.explained_variance is not None
        assert second.explained_variance is not None
        assert first.explained_variance + second.explained_variance == pytest.approx(
            1.0
        )
        # the half-year harmonic adds its variance 0.5²/2 of the total 7²/2 + 0.5²/2
        assert second.explained_variance == pytest.approx(0.25 / 49.25, rel=0.01)
        assert [row.year for row in cycle.years] == [2020, 2021, 2022]


class TestBaseflow:
    def test_ladson_2013_bass_river(self):
        flows = np.array(BASS_RIVER, dtype=float)
        base = lyne_hollick_filter(flows, alpha=0.98)
        assert base.sum() / flows.sum() == pytest.approx(0.1965759, abs=5e-8)

    def test_ladson_2013_bass_river_through_the_command(self):
        document = envelope(
            "stats baseflow",
            values=BASS_RIVER,
            dates=days("2020-01-01", len(BASS_RIVER)),
            alpha=0.98,
        )["result"]
        assert document["bfi"] == pytest.approx(0.1965759, abs=5e-8)
        assert (document["n_values"], document["n_spans"]) == (67, 1)

    def test_ladson_2013_missing_values_by_spans(self):
        # BFI_example.R: two spans of the flows parted by missing days, 36 and 33
        # values; their BFIs weighted by their lengths give 0.1411197
        spans = [
            np.array(BASS_RIVER[:36], dtype=float),
            np.array([*BASS_RIVER[36:], 17, 16], dtype=float),
        ]
        weighted = sum(
            span.size * lyne_hollick_filter(span, alpha=0.98).sum() / span.sum()
            for span in spans
        )
        assert weighted / 69 == pytest.approx(0.1411197, abs=5e-8)

    def test_the_recession_constant_of_an_exponential_recession(self):
        recession = recession_constant(10 * 0.9 ** np.arange(20.0))
        assert recession.k == pytest.approx(0.9)
        assert recession.half_life_days == pytest.approx(math.log(2) / -math.log(0.9))
        assert recession.n_segments == 1

    def test_a_rise_or_a_missing_day_ends_a_recession(self):
        flows = np.array(
            [10, 8, 6.4, 5.12, 4.096, 3.2768,  # five falls of 0.8: a segment
             20, 16, 12.8, 10.24, 8.192,  # four falls: too short
             30, 24, 19.2, np.nan, 15.36, 12.288, 9.8304]  # a gap parts five falls
        )  # fmt: skip
        recession = recession_constant(flows)
        assert recession.n_segments == 1
        assert recession.k == pytest.approx(0.8)

    def test_short_spans_years_and_the_series_year(self):
        # 2020 whole (366 days); 2021 without 6 November and 22 December, which leave
        # a span of 45 days between them, too short to filter
        dates = days("2019-11-01", 366 + 365)
        values = [10.0 + 5 * math.sin(index / 9.0) ** 2 for index in range(731)]
        for index in (366 + 51, 366 + 5):
            del dates[index], values[index]
        document = envelope("stats baseflow", values=values, dates=dates)["result"]
        assert document["n_spans"] == 2
        assert document["n_values"] == 731 - 2 - 45
        assert [row["year"] for row in document["years"]] == [2020, 2021]
        assert document["series_year"] == 2020  # the last complete year
        assert len(document["series_dates"]) == 366
        assert None not in document["series_baseflow"]

    def test_the_options_are_checked(self):
        options: dict[str, Any] = {
            "values": BASS_RIVER,
            "dates": days("2020-01-01", 67),
        }
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command("stats baseflow", {**options, "passes": 4})
        assert caught.value.details["reason"] == "odd"
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command("stats baseflow", {**options, "series_year": 2019})
        assert caught.value.details["option"] == "series_year"
        with pytest.raises(CalculationError) as caught:
            TOOL.run_command(
                "stats baseflow",
                {"values": BASS_RIVER[:59], "dates": days("2020-01-01", 59)},
            )
        assert caught.value.details["reason"] == "no_gapless_span"

    def test_an_alpha_beyond_its_sources_is_a_notice_once(self):
        # three spans, one notice: alpha 0.99 lies above the 0.98 of Ladson et al.
        dates = days("2020-11-01", 212)
        values = [3.0 + math.sin(index / 7.0) for index in range(212)]
        for index in (150, 80):
            del dates[index], values[index]
        document = envelope("stats baseflow", values=values, dates=dates, alpha=0.99)
        found = [n for n in document["notices"] if n["code"] == "outside_applicability"]
        assert document["result"]["n_spans"] == 3
        assert [(n["details"]["method"], n["details"]["value"]) for n in found] == [
            ("lyne_hollick", 0.99)
        ]

    def test_a_period_without_flow_or_with_a_negative_flow_is_refused(self):
        # both were computed before: the index NaN (null) and a negative day as flow
        dated = days("2020-11-01", 90)
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command("stats baseflow", {"values": [0.0] * 90, "dates": dated})
        assert caught.value.details["constraint"] == "positive_flow_volume"
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "stats baseflow", {"values": [-1.0] + [2.0] * 89, "dates": dated}
            )
        assert caught.value.details["reason"] == "outside_physical_range"
