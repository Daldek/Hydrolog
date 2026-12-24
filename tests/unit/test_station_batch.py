"""Hydrolog's commands in a batch and IMGW-PIB's half-years in frequency commands.

``commands batch`` is the framework's (Szkarpawa's
``tests/unit/test_batch.py``); here only the calls of Hydrolog's commands that a batch
refuses: one that writes a file and Hydrolog's server (``gui serve``).
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from hydrolog import run_command as run
from hydrolog.catalog.inputs import read_table
from hydrolog.exceptions import CalculationError, InvalidParameterError
from hydrolog.statistics import fit_fisher_tippett_minima
from hydrolog.tool import TOOL

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
DAILY = "station_daily.csv"
HALF_YEARS = "station_half_years.csv"
# A synthetic station of 15 complete years (2009-2023): five are too few for the
# maximum likelihood of the low-flow fit (no maximum on station_half_years.csv).
HALF_YEARS_15Y = "station_half_years_15y.csv"
# The winter and summer maxima and minima of Q in station_half_years.csv, 2019-2023.
Q_MAXIMA = [72.18, 132.13, 102.57, 41.19, 76.55]
# The smaller of the winter and summer minima of Q in station_half_years_15y.csv.
Q_MINIMA_15Y = [0.94, 0.77, 1.03, 1.35, 1.36, 0.67, 1.12, 2.01, 1.29, 1.22, 1.02]
Q_MINIMA_15Y += [1.11, 1.6, 1.26, 1.65]


@pytest.fixture
def station(tmp_path: Path) -> Path:
    """A directory with the station's files, as Obserwator would write them."""
    for name in (DAILY, HALF_YEARS, HALF_YEARS_15Y):
        shutil.copy(FIXTURES / name, tmp_path / name)
    return tmp_path


def write_calls(directory: Path, *lines: object) -> Path:
    """A JSON Lines file of calls; a ``str`` line is written as it is."""
    path = directory / "calls.jsonl"
    text = [line if isinstance(line, str) else json.dumps(line) for line in lines]
    path.write_text("\n".join(text) + "\n", encoding="utf-8")
    return path


def call(command: str, **options: object) -> dict[str, object]:
    return {"command": command, "options": options}


def batch(calls: Path, **options: object) -> tuple[dict, list[dict]]:
    """Run a batch; its envelope and the documents of its output lines."""
    output = calls.parent / "results.jsonl"
    envelope = TOOL.run_command(
        "commands batch",
        {"input_file": str(calls), "output": str(output), **options},
    ).to_dict()
    lines = output.read_text(encoding="utf-8").splitlines()
    return envelope, [json.loads(line) for line in lines]


class TestBatch:
    def test_a_call_that_writes_a_file_or_serves_is_refused(self, station):
        hydrograph = {"times_min": [0, 10, 20, 30], "discharge_m3_per_s": [0, 5, 2, 0]}
        path = write_calls(
            station,
            call("route lag", lag_min=10, output="routed.csv", **hydrograph),
            call("gui serve"),
            call("route lag", lag_min=10, **hydrograph),
        )
        envelope, documents = batch(path)

        assert [item["status"] for item in envelope["items"]] == [
            "failed",
            "failed",
            "ok",
        ]
        assert [d["details"]["reason"] for d in documents[:2]] == [
            "not_in_batch",
            "not_in_batch",
        ]
        assert not (station / "routed.csv").exists()
        assert documents[2]["result"]["outflow_peak_m3_per_s"] > 0


class TestHalfYearsInTheFrequencyCommands:
    def test_a_year_left_out_for_a_missing_half_is_told_with_its_low_flow(self):
        """2017 has no winter; its summer has the lowest flow of the nine years."""
        summer = [1.05, 0.71, 0.93, 0.01, 1.3, 0.82, 1.52, 1.01, 1.12]
        rows = [
            {
                "year": year,
                "period": part,
                "Q_min": 1.6 if part == "winter" else low,
                "Q_min_start": f"{year}-{month}-20",
                "Q_mean": 5.0,
                "Q_max": 20.0,
            }
            for year, low in enumerate(summer, 2014)
            for part, month in (("winter", "01"), ("summer", "08"))
        ]
        del rows[6]
        output = run("stats low-flow", half_years=rows)

        assert output.result.incomplete_years == [2017]
        assert min(output.result.annual_minima) == 0.71
        told = {item.code: item.details for item in output.notices}
        assert told["years_with_one_half_left_out"] == {
            "count": 1,
            "statistic": "min",
            "years": [2017],
        }
        assert told["extreme_left_out"] == {
            "statistic": "min",
            "years": [2017],
            "values": [0.01],
            "dates": ["2017-08-20"],
            "days_with_data": None,
        }

        rows[6]["Q_min"] = 1.5
        milder = run("stats low-flow", half_years=rows).notices
        assert "extreme_left_out" not in {item.code for item in milder}
        assert "years_with_one_half_left_out" in {item.code for item in milder}

    def test_a_missing_maximum_keeps_the_years_minima(self, station):
        path = station / HALF_YEARS_15Y
        rows = path.read_text(encoding="utf-8").splitlines()
        header = rows[0].split(",")
        column = header.index("Q_max [m3/s]")
        at = rows.index(next(row for row in rows if row.startswith("2012,summer,")))
        cells = rows[at].split(",")
        cells[column] = ""
        rows[at] = ",".join(cells)
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")

        # the minima of 2012 are both there
        low = run("stats low-flow", half_year_file=str(path)).to_dict()
        assert low["result"]["n_years"] == 15
        assert low["result"]["incomplete_years"] == []

    def test_low_flow_fits_the_smaller_half_year_minima(self, station):
        envelope = run(
            "stats low-flow",
            half_year_file=str(station / HALF_YEARS_15Y),
            return_periods_years=[2, 10],
        ).to_dict()
        result = envelope["result"]
        fitted = fit_fisher_tippett_minima(np.array(Q_MINIMA_15Y), np.array([2.0, 10]))

        assert (result["source"], result["annual_minima"]) == (
            "half_years",
            Q_MINIMA_15Y,
        )
        assert result["fisher_tippett"]["quantiles"] == pytest.approx(
            fitted.quantiles.tolist(), rel=1e-12
        )
        assert result["empirical"]["values_ascending"] == sorted(Q_MINIMA_15Y)
        assert envelope["notices"] == []

    def test_the_period_chooses_the_years_of_a_daily_series_or_the_file(self, station):
        half = run(
            "stats low-flow",
            half_year_file=str(station / HALF_YEARS_15Y),
            years="2010-2020",
        ).to_dict()["result"]
        assert half["hydrological_years"] == list(range(2010, 2021))

        # The daily series has days of 2019 to 2023 (days are missing in 2021 and
        # 2022): from 2020 on four are left.
        options = {"input_file": str(station / DAILY), "value_column": "Q"}
        daily = run(
            "stats characteristic", **options, date_column="date", years="2020-"
        ).to_dict()
        assert [row["year"] for row in daily["result"]["years"]] == [
            2020,
            2021,
            2022,
            2023,
        ]

    def test_a_period_needs_years_and_the_sources_exclude_each_other(self, station):
        with pytest.raises(InvalidParameterError) as both:
            run(
                "stats low-flow",
                half_year_file=str(station / HALF_YEARS),
                dates=["2020-01-01"],
            )
        assert both.value.details["reason"] == "conflict"
        with pytest.raises(CalculationError) as empty:
            run(
                "stats characteristic",
                half_year_file=str(station / HALF_YEARS),
                years="2030-",
            )
        assert empty.value.details["reason"] == "no_values_in_period"

    @pytest.mark.parametrize(
        ("command", "name"),
        [
            ("stats characteristic", HALF_YEARS),
            ("stats low-flow", HALF_YEARS_15Y),
        ],
    )
    def test_inline_half_years_give_the_result_of_a_json_half_year_file(
        self, station, command, name
    ):
        records = read_table(station / name).records()
        path = station / "half_years.json"
        path.write_text(json.dumps(records), encoding="utf-8")

        from_file = TOOL.run_command(command, {"half_year_file": str(path)}).to_dict()
        inline = TOOL.run_command(command, {"half_years": records}).to_dict()

        assert from_file["status"] == "ok"
        assert from_file["inputs"]["half_year_file"] == str(path)
        assert inline["inputs"]["half_years"] == records
        del from_file["inputs"], from_file["provenance"], inline["inputs"]
        assert inline == from_file

    def test_a_flaw_of_inline_half_years_is_their_validation_error(self):
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(
                "stats characteristic",
                {"half_years": [{"year": 2020, "period": "spring", "Q_min": 1}]},
            )
        assert caught.value.details == {
            "reason": "missing_column",
            "column": "Q_mean",
            "available": ["year", "period", "Q_min"],
            "option": "half_years",
        }
        assert str(caught.value) == "Option 'half_years': no column 'Q_mean'"
