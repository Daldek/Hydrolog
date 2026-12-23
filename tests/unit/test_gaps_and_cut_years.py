"""Values that are no measurement and years the record cuts (ADR-0085)."""

from __future__ import annotations

import numpy as np
import pytest

from hydrolog.catalog.inputs import GAP_CODES, load_series
from hydrolog.exceptions import CalculationError, InvalidParameterError
from hydrolog.operations import (
    hydrometrics_rating_curve,
    hydrometrics_water_level_zones,
    route_lag,
    stats_baseflow,
    stats_characteristic,
    stats_low_flow,
    stats_low_flow_sequences,
    stats_regime,
    stats_runoff_volume,
)
from hydrolog.statistics._hydrological_year import record_cut_years


def _daily(first: str, last: str, seed: int = 1) -> dict[str, list]:
    dates = np.arange(
        np.datetime64(first), np.datetime64(last) + np.timedelta64(1, "D")
    )
    flows = np.round(np.random.default_rng(seed).uniform(1.0, 9.0, dates.size), 2)
    return {"values": flows.tolist(), "dates": [str(day) for day in dates]}


def _codes(output) -> list[str]:
    return [item.code for item in output.notices]


DISCHARGE_COMMANDS = (
    stats_baseflow,
    stats_characteristic,
    stats_low_flow,
    stats_low_flow_sequences,
    stats_regime,
    stats_runoff_volume,
)


class TestRefusedValues:
    @pytest.mark.parametrize("command", DISCHARGE_COMMANDS)
    @pytest.mark.parametrize(
        ("value", "reason"),
        [
            (99999.999, "gap_code"),
            (-999, "gap_code"),
            (-0.5, "outside_physical_range"),
        ],
    )
    def test_every_command_of_a_discharge_series(self, command, value, reason):
        series = _daily("2015-11-01", "2020-10-31")
        series["values"][400] = series["values"][900] = value
        with pytest.raises(InvalidParameterError) as caught:
            command(**series)
        details = caught.value.details
        assert (details["reason"], details["count"]) == (reason, 2)
        assert (details["first_date"], details["value"]) == ("2016-12-05", value)

    @pytest.mark.parametrize(
        ("variable", "unit", "value", "refused"),
        [
            ("H", "cm", 9999, True),
            ("H", None, 9999, True),
            ("H", "mm", 9999, False),  # a stage of 10 m
            ("H", "cm", -999, False),  # a stage may be negative
            ("T", "degC", 99.9, True),
            ("T", "degC", -0.1, False),
            ("Q", "m3/s", 9999, False),  # a flood of a large river
            ("Q", "m3/s", 99999.99, False),  # near a code is no code
            ("Q", "l/s", 99999.999, True),  # compared before the conversion
        ],
    )
    def test_a_code_is_the_providers_number_in_its_unit(
        self, tmp_path, variable, unit, value, refused
    ):
        header = variable if unit is None else f"{variable} [{unit}]"
        path = tmp_path / "series.csv"
        path.write_text(f"date,{header}\n2020-01-01,1\n2020-01-02,{value}\n")
        options = {
            "input_file": path,
            "value_column": variable,
            "date_column": "date",
            "variable": variable,
            "unit": "m3/s" if variable == "Q" else None,
        }
        if not refused:
            assert len(load_series(**options)) == 2
            return
        with pytest.raises(InvalidParameterError) as caught:
            load_series(**options)
        assert caught.value.details["reason"] == "gap_code"
        assert caught.value.details["first_date"] == "2020-01-02"

    def test_half_years_carry_one_code_for_every_variable(self):
        rows = [
            {"year": 2019, "period": p, "H_min": 40, "H_mean": 60, "H_max": 90}
            for p in ("winter", "summer")
        ]
        rows[1]["H_max"] = 99999.999
        with pytest.raises(InvalidParameterError) as caught:
            stats_characteristic(half_years=rows, parameter="H")
        details = caught.value.details
        assert (details["reason"], details["first_date"]) == ("gap_code", "2019-05-01")
        assert (details["option"], details["column"]) == ("half_years", "H_max")

    def test_stages_pairs_and_hydrographs(self):
        with pytest.raises(InvalidParameterError, match="gap in H"):
            hydrometrics_water_level_zones(values=[100, 120, 9999, 130])
        with pytest.raises(InvalidParameterError, match="gap in Q"):
            hydrometrics_rating_curve(
                water_levels=[100, 120, 130, 140], discharges=[1, 2, -999, 4]
            )
        with pytest.raises(InvalidParameterError) as caught:
            route_lag(
                times_min=[0, 10, 20], discharge_m3s=[1, 99999.999, 1], lag_min=10
            )
        assert caught.value.details["first_time_min"] == 10.0

    def test_every_code_names_its_document(self):
        assert all(code.source.startswith("https://") for code in GAP_CODES)


class TestYearsTheRecordCuts:
    @pytest.mark.parametrize(
        ("first", "last", "cut"),
        [
            ("2015-11-01", "2018-10-31", []),
            ("2015-11-02", "2018-10-31", [2016]),
            ("2015-11-01", "2018-10-30", [2018]),
            ("2016-01-01", "2018-12-31", [2016, 2019]),
            ("2016-02-01", "2016-03-01", [2016]),
        ],
    )
    def test_the_years_at_the_ends(self, first, last, cut):
        days = np.arange(
            np.datetime64(first), np.datetime64(last) + np.timedelta64(1, "D")
        )
        assert record_cut_years(days) == cut

    def test_the_values_are_those_of_the_whole_years(self):
        cut = _daily("2016-01-01", "2020-12-31")
        inside = slice(
            cut["dates"].index("2016-11-01"), cut["dates"].index("2020-10-31") + 1
        )
        whole = {name: values[inside] for name, values in cut.items()}
        given, expected = stats_characteristic(**cut), stats_characteristic(**whole)
        assert given.result.cut_years == [2016, 2021]
        assert given.result.years == expected.result.years
        assert given.result.snx == expected.result.snx
        assert "record_cuts_years" in _codes(given)
        assert "record_cuts_years" not in _codes(expected)

        given, expected = stats_regime(**cut), stats_regime(**whole)
        assert given.result == expected.result
        assert given.result.hydrological_years == [2017, 2018, 2019, 2020]
        assert "record_cuts_years" in _codes(given)

        snq = stats_low_flow_sequences(**cut, threshold_method="mean_annual_minimum")
        assert snq.result.threshold_years == [2017, 2018, 2019, 2020]
        assert snq.result.threshold == stats_characteristic(**whole).result.snx
        assert "record_cuts_years" in _codes(snq)

    def test_a_volume_of_a_cut_year_stays_and_is_named(self):
        output = stats_runoff_volume(**_daily("2016-01-01", "2018-12-31"))
        assert [(y.year, y.complete) for y in output.result.years] == [
            (2016, False),
            (2017, True),
            (2018, True),
            (2019, False),
        ]
        [cut] = [n for n in output.notices if n.code == "record_cuts_years"]
        assert cut.details["years"] == [2016, 2019]

    def test_chosen_years_of_a_longer_record_are_not_cut(self):
        """The first chosen year lacks its first day: a gap inside the record."""
        series = _daily("2015-11-01", "2020-10-31")
        series["values"][series["dates"].index("2016-11-01")] = None
        output = stats_characteristic(**series, first_year=2017)
        assert output.result.cut_years == []
        assert output.result.incomplete_years == [2017]

    @pytest.mark.parametrize(
        "command", [stats_characteristic, stats_regime, stats_low_flow_sequences]
    )
    def test_a_record_without_a_whole_year_is_refused(self, command):
        options = (
            {"threshold_method": "mean_annual_minimum"}
            if command is stats_low_flow_sequences
            else {}
        )
        with pytest.raises(CalculationError) as caught:
            command(**_daily("2016-01-01", "2016-12-31"), **options)
        details = caught.value.details
        assert (details["reason"], details["cut_years"]) == (
            "no_whole_year",
            [2016, 2017],
        )


def test_the_low_flow_error_names_a_river_that_runs_dry():
    rows = [
        {"year": 2000 + i, "period": p, "Q_min": low, "Q_mean": 2, "Q_max": 9}
        for i, low in enumerate([0, 0.3, 0, 0.2, 0.4, 0, 0.1, 0.25])
        for p in ("winter", "summer")
    ]
    with pytest.raises(InvalidParameterError) as caught:
        stats_low_flow(half_years=rows)
    assert (caught.value.details["zero_minima"], caught.value.details["minima"]) == (
        3,
        8,
    )
    assert "runs dry" in str(caught.value)
