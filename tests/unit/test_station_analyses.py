"""Station analyses of plan 2026-11-13 (S1): hand-computed series for each method."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from hydrolog.exceptions import CalculationError, InputDataError, InvalidParameterError
from hydrolog.operations import stats_low_flow_sequences
from hydrolog.statistics import (
    calculate_characteristic_values,
    duration_curve,
    runoff_volumes,
    threshold_events,
    threshold_runs,
)
from hydrolog.tool import TOOL

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def days(first: str, count: int) -> np.ndarray:
    return np.datetime64(first, "D") + np.arange(count)


class TestThresholdRuns:
    def test_runs_merge_across_gaps_shorter_than_the_limit(self):
        beyond = np.array([1, 1, 0, 0, 1, 0, 0, 0, 0, 1, 1, 1], dtype=bool)
        starts, ends = threshold_runs(beyond, min_duration_days=1, max_gap_days=3)
        # the gap of 2 days merges, the gap of 4 does not
        assert starts.tolist() == [0, 9]
        assert ends.tolist() == [4, 11]

    def test_zero_gap_merges_nothing_and_the_duration_filters(self):
        beyond = np.array([1, 0, 1, 1, 1, 0, 1], dtype=bool)
        starts, ends = threshold_runs(beyond, min_duration_days=2, max_gap_days=0)
        assert (starts.tolist(), ends.tolist()) == ([2], [4])


class TestThresholdEvents:
    def test_a_missing_day_ends_an_event_and_peaks_are_dated(self):
        values = np.array([1.0, 5.0, 7.0, np.nan, 6.0, 2.0, 5.0])
        result = threshold_events(values, days("2020-10-30", 7), threshold=5.0)
        assert [e.start_date for e in result.events] == [
            "2020-10-31",
            "2020-11-03",
            "2020-11-05",
        ]
        first = result.events[0]
        assert (first.duration_days, first.peak, first.peak_date) == (
            2,
            7.0,
            "2020-11-01",
        )
        assert first.open_end and not first.open_start
        # 2020-10-31 is in hydrological year 2020, 2020-11-03 in 2021
        assert [(y.year, y.days_beyond, y.n_events) for y in result.years] == [
            (2020, 1, 1),
            (2021, 3, 2),
        ]
        assert result.n_missing_days == 1

    def test_below_counts_values_under_the_threshold_and_bridges_gaps(self):
        values = np.array([0.5, 2.0, 0.2, 3.0, 0.8])
        result = threshold_events(
            values,
            days("2021-01-01", 5),
            threshold=1.0,
            direction="below",
            max_gap_days=2,
        )
        assert result.n_events == 1
        event = result.events[0]
        assert (event.duration_days, event.days_beyond, event.peak) == (5, 3, 0.2)


class TestCharacteristicValues:
    def test_first_and_second_degree_of_years_and_half_years(self):
        dates = days("2019-11-01", 731)  # hydrological years 2020 and 2021
        values = np.arange(731, dtype=float)
        values[10] = -5.0  # the winter minimum of 2020
        result = calculate_characteristic_values(values, dates, parameter="H")
        first = result.years[0]
        assert (first.winter.min, first.winter.min_date) == (-5.0, "2019-11-11")
        assert first.winter.days == 182 and first.summer.days == 184
        assert first.annual.max == 365.0  # 2020-10-31, the last day of 2020
        assert result.labels["wwx"] == "WWW" and result.labels["snx"] == "SNW"
        assert result.wwx == 730.0 and result.nwx == 365.0
        assert result.swx == pytest.approx((365.0 + 730.0) / 2)
        assert result.winter is not None
        assert result.winter.wwx == 546.0  # 30 April 2021 is day 546
        assert result.incomplete_years == []  # 366 and 365 days, all with values
        assert result.period_years == 2

    def test_half_year_file_gives_the_larger_half_year_maximum(self, tmp_path):
        path = tmp_path / "half.csv"
        path.write_text(
            "year,period,Q_min [m3/s],Q_mean [m3/s],Q_max [m3/s],Q_max_start\n"
            "2020,winter,1.0,5.0,40.0,2020-03-01T07:00:00\n"
            "2020,summer,0.5,4.0,90.0,2020-06-24T18:00:00\n"
            "2020,annual,,4.5,,\n"
            "2021,winter,2.0,6.0,50.0,2021-02-02\n"
            "2021,summer,,,,\n"
            "2021,annual,,5.5,,\n",
            encoding="utf-8",
        )
        result = TOOL.run_command(
            "stats characteristic", {"half_year_file": str(path)}
        ).to_dict()["result"]
        years = result["years"]
        assert years[0]["annual"] == {
            "min": 0.5,
            "mean": 4.5,
            "max": 90.0,
            "min_date": None,
            "max_date": "2020-06-24",
            "days_with_data": None,
            "days": None,
        }
        # a missing half-year leaves the annual extremes unknown
        assert years[1]["annual"]["max"] is None
        assert (result["wwx"], result["ssx"]) == (90.0, 5.0)
        assert result["winter"]["wwx"] == 50.0

    def test_half_year_file_errors_are_data_errors(self, tmp_path):
        path = tmp_path / "half.csv"
        path.write_text(
            "year,period,Q_min,Q_mean,Q_max\n2020,spring,1,2,3\n", encoding="utf-8"
        )
        with pytest.raises(InputDataError) as caught:
            TOOL.run_command("stats characteristic", {"half_year_file": str(path)})
        assert caught.value.details["reason"] == "bad_period"

    def test_the_period_selects_years_and_notes_a_short_one(self):
        envelope = TOOL.run_command(
            "stats characteristic",
            {
                "input_file": str(FIXTURES / "station_daily.csv"),
                "value_column": "Q",
                "date_column": "date",
                "first_year": 2021,
                "last_year": 2021,
            },
        ).to_dict()
        assert envelope["result"]["period_years"] == 1
        codes = [item["code"] for item in envelope["notices"]]
        assert "short_reference_period" in codes
        with pytest.raises(CalculationError) as caught:
            TOOL.run_command(
                "stats characteristic",
                {
                    "input_file": str(FIXTURES / "station_daily.csv"),
                    "value_column": "Q",
                    "date_column": "date",
                    "first_year": 1990,
                    "last_year": 1991,
                },
            )
        assert caught.value.details["reason"] == "no_values_in_period"


class TestDurationCurve:
    def test_classes_from_a_multiple_of_the_width_with_cumulative_days(self):
        values = np.array([31.0, 38.0, 45.0, 45.0, 52.0])
        dates = np.array(
            ["2020-11-01", "2020-12-01", "2021-01-01", "2021-05-01", "2021-10-31"],
            dtype="datetime64[D]",
        )
        result = duration_curve(values, dates, bin_width=10.0)
        assert [(c.lower, c.days) for c in result.classes] == [
            (50.0, 1),
            (40.0, 2),
            (30.0, 2),
        ]
        assert [c.days_with_higher for c in result.classes] == [1, 3, 5]
        assert [c.days_with_lower for c in result.classes] == [5, 4, 2]
        assert result.classes[1].months == [0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 0, 0]
        # 30-40 and 40-50 hold two days each: the lower one is modal
        assert result.modal_class is not None
        assert result.modal_class.lower == 30.0

    @pytest.mark.parametrize(
        ("options", "option"),
        [
            ({"bin_method": "width", "bin_count": 20}, "bin_count"),
            ({"bin_method": "log", "bin_width": 10}, "bin_width"),
        ],
    )
    def test_an_option_of_the_other_bin_method_is_refused(self, options, option):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "stats duration-curve",
                {
                    "input_file": str(FIXTURES / "station_daily.csv"),
                    "value_column": "Q",
                    "date_column": "date",
                    **options,
                },
            )
        assert caught.value.details == {"option": option, "reason": "not_applicable"}


class TestRunoffVolumes:
    def test_volumes_of_complete_and_incomplete_years(self):
        dates = days("2019-11-01", 366 + 365)  # 2020 (leap) and 2021
        flows = np.ones(dates.size)
        flows[400] = np.nan
        result = runoff_volumes(flows, dates)
        assert result.years[0].volume_m3 == pytest.approx(366 * 86_400.0)
        assert result.years[0].complete and not result.years[1].complete
        assert result.mean_annual_volume_m3 == pytest.approx(366 * 86_400.0)
        assert result.cumulative_year == 2020
        assert result.monthly_mean_volume_m3[0] == pytest.approx(30 * 86_400.0)


class TestLowFlowSequencesWithGaps:
    def test_sequences_bridge_missing_days_and_years_are_summarised(self):
        dates = days("2020-11-01", 20)
        values = np.full(20, 10.0)
        values[3:7] = 1.0
        values[7] = np.nan  # a missing day inside the dry spell
        values[8:10] = 1.0
        result = stats_low_flow_sequences(
            values=[None if np.isnan(v) else v for v in values.tolist()],
            dates=[str(d) for d in dates],
            threshold=2.0,
            min_duration_days=5,
            max_gap_days=4,
        ).result.to_dict()
        sequence = result["sequences"][0]
        assert (sequence["duration_days"], sequence["missing_days"]) == (7, 1)
        assert sequence["deficit_volume"] == pytest.approx(6.0)
        assert sequence["deficit_volume_m3"] == pytest.approx(6.0 * 86_400.0)
        assert result["years"][0]["n_events"] == 1

    @pytest.mark.parametrize(
        ("options", "option"),
        [
            ({"threshold": 2.0, "threshold_method": "exceedance"}, "threshold"),
            ({"threshold": 2.0, "exceedance_percent": 90}, "exceedance_percent"),
            (
                {"threshold_method": "mean_annual_minimum", "exceedance_percent": 90},
                "exceedance_percent",
            ),
        ],
    )
    def test_an_option_of_another_threshold_method_is_refused(self, options, option):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "stats low-flow-sequences",
                {
                    "input_file": str(FIXTURES / "station_daily.csv"),
                    "value_column": "Q",
                    "date_column": "date",
                    **options,
                },
            )
        assert caught.value.details == {"option": option, "reason": "not_applicable"}


@pytest.mark.parametrize(
    ("command", "options", "option", "index"),
    [
        (
            "stats duration-curve",
            {"exceedance_percents": [50, 100]},
            "exceedance_percents",
            1,
        ),
        (
            "stats low-flow-sequences",
            {"threshold_method": "exceedance", "exceedance_percent": 100},
            "exceedance_percent",
            None,
        ),
    ],
)
def test_an_exceedance_percentage_of_100_is_refused_by_the_catalog(
    command, options, option, index
):
    """The declared range is the computation's open interval (0, 100): the catalog
    declared an inclusive maximum of 100, which the commands refuse (research
    flood-frequency §4.1); it refuses 100 before the command runs."""
    with pytest.raises(InvalidParameterError) as caught:
        TOOL.run_command(
            command,
            {
                "input_file": str(FIXTURES / "station_daily.csv"),
                "value_column": "Q",
                "date_column": "date",
                **options,
            },
        )
    details = caught.value.details
    assert (details["option"], details["reason"], details["exclusive_maximum"]) == (
        option,
        "exclusive_maximum",
        100,
    )
    assert details.get("index") == index
    schema = TOOL.get_command(command).option(option).json_schema(tool=TOOL.name)
    bound = schema if index is None else schema["items"]
    assert (bound["exclusiveMaximum"], "maximum" in bound) == (100, False)


def _two_hydrological_years(low: dict[int, float], base: float) -> dict[str, list]:
    """Daily values of 2019-11-01 to 2021-10-31 at ``base`` with ``low`` days."""
    values = np.full(731, base)
    for day, value in low.items():
        values[day] = value
    return {
        "values": values.tolist(),
        "dates": [str(d) for d in days("2019-11-01", 731)],
    }


class TestLowFlowThresholdFromTheSeries:
    def test_a_stage_threshold_below_the_gauge_zero_is_a_threshold(self):
        """SNW below the gauge zero (ČHMÚ 0-203-1-212600: -1.95 cm) was refused with
        threshold_not_positive; stages below the zero are normal."""
        low = dict.fromkeys(range(100, 110), -12.0)  # 2020: minimum -12 cm
        low |= dict.fromkeys(range(465, 475), -8.0)  # 2021: minimum -8 cm
        output = stats_low_flow_sequences(
            **_two_hydrological_years(low, base=20.0),
            parameter="H",
            threshold_method="mean_annual_minimum",
        )
        result = output.result
        assert result.threshold == pytest.approx(-10.0)  # SNW
        [sequence] = result.sequences
        assert (sequence.start_date, sequence.duration_days) == ("2020-02-09", 10)
        assert sequence.deficit_volume == pytest.approx(10 * 2.0)
        assert sequence.deficit_volume_m3 is None
        assert "zero_flow_threshold" not in [n.code for n in output.notices]

    def test_a_river_that_runs_dry_every_year_has_a_discharge_threshold_of_0(self):
        """SNQ 0 (IMGW 152170160) was refused with threshold_not_positive: no day lies
        below it, which the notice says."""
        low = dict.fromkeys((*range(250, 270), *range(600, 640)), 0.0)
        output = stats_low_flow_sequences(
            **_two_hydrological_years(low, base=1.5),
            threshold_method="mean_annual_minimum",
        )
        assert (output.result.threshold, output.result.n_events) == (0.0, 0)
        assert output.result.sequences == []
        [zero] = [n for n in output.notices if n.code == "zero_flow_threshold"]
        assert (zero.level, zero.details) == (
            "warning",
            {"threshold_method": "mean_annual_minimum"},
        )

    def test_a_negative_discharge_threshold_is_still_refused(self):
        low = dict.fromkeys(range(100, 110), -0.5)
        low |= dict.fromkeys(range(465, 475), -0.3)
        with pytest.raises(CalculationError) as caught:
            stats_low_flow_sequences(
                **_two_hydrological_years(low, base=1.5),
                threshold_method="mean_annual_minimum",
            )
        assert caught.value.details["reason"] == "threshold_not_positive"


class TestRatingCurvePeriods:
    def test_periods_without_enough_pairs_have_no_curve(self):
        result = TOOL.run_command(
            "hydrometrics rating-curve",
            {
                "input_file": str(FIXTURES / "station_daily.csv"),
                "level_column": "H",
                "discharge_column": "Q",
                "date_column": "date",
                "years_per_period": 10,
            },
        ).to_dict()["result"]
        assert [(p["first_year"], p["last_year"]) for p in result["periods"]] == [
            (2019, 2020),
            (2021, 2023),
        ]
        assert all(p["reason"] is None for p in result["periods"])

    def test_a_flat_period_has_no_level_at_the_reference_discharge(self):
        """A period whose discharge falls as the stage rises fits a flat curve (b near
        0): above its plateau it reaches the reference discharge at no finite level.
        (Q / a) ** (1 / b) overflowed into an internal error (IMGW 150189997, 1991)."""
        rising = np.linspace(50.0, 150.0, 40)
        falling = np.linspace(40.0, 90.0, 40)
        envelope = TOOL.run_command(
            "hydrometrics rating-curve",
            {
                "water_levels": [*rising, *falling],
                "discharges": [
                    *(0.01 * (rising - 20.0) ** 1.5),
                    *np.linspace(1.0, 0.5, 40),
                ],
                "dates": [
                    str(day)
                    for day in (*days("2001-01-01", 40), *days("2002-01-01", 40))
                ],
                "years_per_period": 1,
            },
        ).to_dict()
        result = envelope["result"]
        rated, flat = result["periods"]
        assert rated["level_at_reference_discharge"] is not None
        assert flat["reason"] is None and flat["b"] < 1e-3
        assert flat["a"] < result["reference_discharge_m3s"]
        assert flat["level_at_reference_discharge"] is None
        notice = next(
            n
            for n in envelope["notices"]
            if n["code"] == "reference_level_not_computed"
        )
        assert notice["details"] == {
            "periods": ["2002-2002"],
            "reference_discharge_m3s": result["reference_discharge_m3s"],
        }

    def test_a_period_that_mixes_two_stage_regimes_is_implausible(self):
        """Daily pairs that span a change of the stage-discharge relation (zero flow at
        20 cm, from 2004 at 60 cm) fit a curve of neither: b above 4 and H0 far below
        the stages, as IMGW-PIB 150170070 in 1981-1990 (b = 6.50, H0 = -88 cm). Such a
        curve is given but flagged; the curves of one relation are not. (With zero flow
        at 80 cm from 2004 the least squares of the mixed pairs have no minimum.)"""
        before = np.linspace(40.0, 160.0, 40)
        after = np.linspace(85.0, 160.0, 40)
        levels, discharges, dates = [], [], []
        for year in range(2001, 2007):
            stages, zero = (before, 20.0) if year < 2004 else (after, 60.0)
            levels += [*stages]
            discharges += [*(0.01 * (stages - zero) ** 1.6)]
            dates += [str(day) for day in days(f"{year}-01-01", 40)]
        envelope = TOOL.run_command(
            "hydrometrics rating-curve",
            {
                "water_levels": [*levels, *before[:10]],
                "discharges": [*discharges, *(0.01 * (before[:10] - 20.0) ** 1.6)],
                "dates": [*dates, *(str(day) for day in days("2007-01-01", 10))],
                "years_per_period": 2,
            },
        ).to_dict()
        result = envelope["result"]
        one, mixed, other, short = result["periods"]
        assert (mixed["first_year"], mixed["last_year"]) == (2003, 2004)
        assert mixed["b"] > 4 and min(levels) - mixed["h0"] > np.ptp(levels)
        assert [p["plausible"] for p in result["periods"]] == [True, False, True, None]
        assert [p["implausibility_reasons"] for p in result["periods"]] == [
            [],
            ["b_out_of_range", "h0_too_low"],
            [],
            None,
        ]
        assert short["reason"] == "too_few_pairs"
        assert (one["b"], other["b"]) == (pytest.approx(1.6), pytest.approx(1.6))
        # the curve of all the pairs mixes both relations too
        assert result["plausible"] is False
        assert result["implausibility_reasons"] == ["b_out_of_range", "h0_too_low"]
        notice = next(
            n for n in envelope["notices"] if n["code"] == "implausible_rating_curve"
        )
        assert notice["level"] == "warning"
        assert notice["details"] == {
            "curves": ["all pairs", "2003-2004"],
            "b": pytest.approx([result["b"], mixed["b"]], rel=1e-5),
            "h0": pytest.approx([result["h0"], mixed["h0"]], rel=1e-5),
        }

    def test_a_curve_of_one_relation_is_plausible_without_a_notice(self):
        envelope = TOOL.run_command(
            "hydrometrics rating-curve",
            {
                "input_file": str(FIXTURES / "station_daily.csv"),
                "level_column": "H",
                "discharge_column": "Q",
                "date_column": "date",
                "years_per_period": 2,
            },
        ).to_dict()
        result = envelope["result"]
        assert (result["plausible"], result["implausibility_reasons"]) == (True, [])
        assert all(p["plausible"] for p in result["periods"])
        assert "implausible_rating_curve" not in {
            n["code"] for n in envelope["notices"]
        }

    def test_a_period_whose_least_squares_have_no_minimum_says_so(self):
        """A year of pairs that rise as an exponential of the stage, Q = 0.6 e^(0.03 H),
        has no curve Q = a (H - H0)^b: its least squares fall toward the exponential as
        H0 goes to minus infinity. Its period was `fit_failed` (0.9.0.dev4) and is now
        `no_least_squares_minimum`; the years of one power law keep their curves."""
        stages = np.linspace(40.0, 160.0, 40)
        levels, discharges, dates = [], [], []
        for year in (2001, 2002, 2003):
            power = year < 2003
            levels += [*stages]
            discharges += [
                *(
                    0.01 * (stages - 20.0) ** 1.6
                    if power
                    else 0.6 * np.exp(0.03 * stages)
                )
            ]
            dates += [str(day) for day in days(f"{year}-01-01", 40)]
        result = TOOL.run_command(
            "hydrometrics rating-curve",
            {
                "water_levels": levels,
                "discharges": discharges,
                "dates": dates,
                "years_per_period": 1,
            },
        ).to_dict()["result"]
        assert [p["reason"] for p in result["periods"]] == [
            None,
            None,
            "no_least_squares_minimum",
        ]
        assert [p["b"] for p in result["periods"]] == [
            pytest.approx(1.6),
            pytest.approx(1.6),
            None,
        ]

    def test_years_need_dates(self):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "hydrometrics rating-curve",
                {
                    "water_levels": [60, 80, 100, 120],
                    "discharges": [1.0, 3.0, 6.0, 10.0],
                    "first_year": 2020,
                },
            )
        assert caught.value.details == {"option": "dates", "reason": "required"}
