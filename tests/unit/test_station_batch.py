"""The batch and IMGW-PIB's half-years in frequency commands (plan 2026-11-13, S2)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from hydrolog import run_command as run
from hydrolog._progress import reporting
from hydrolog.catalog import get_command, run_command
from hydrolog.catalog.inputs import read_table
from hydrolog.catalog.lines import option_arguments
from hydrolog.cli.main import main
from hydrolog.exceptions import (
    CalculationError,
    ConflictError,
    InputDataError,
    InvalidParameterError,
)
from hydrolog.statistics import fit_fisher_tippett_minima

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
    envelope = run_command(
        "commands batch",
        {"input_file": str(calls), "output": str(output), **options},
    ).to_dict()
    lines = output.read_text(encoding="utf-8").splitlines()
    return envelope, [json.loads(line) for line in lines]


class TestBatch:
    def test_each_line_is_what_the_command_line_prints_for_the_call_alone(
        self, station, monkeypatch, capsys
    ):
        calls = [
            call(
                "stats characteristic",
                input_file=DAILY,
                value_column="H",
                date_column="date",
                parameter="H",
            ),
            call("hydrolog_stats_low_flow", half_year_file=HALF_YEARS_15Y),
            call("stats flood-frequency", values=[1.0, 2.0]),  # calculation_error
            call(
                "stats threshold-events",
                input_file="missing.csv",
                value_column="Q",
                date_column="date",
                threshold=1,
            ),
        ]
        path = write_calls(station, *calls)
        monkeypatch.chdir(station)
        _, documents = batch(path)
        output = (station / "results.jsonl").read_text(encoding="utf-8").splitlines()

        for line, (text, item) in enumerate(zip(output, calls, strict=True), start=1):
            command = get_command(str(item["command"]))
            argv = [
                *command.name.split(),
                *option_arguments(command, item["options"]),
                "--json",
            ]
            code = main(argv)
            out, err = capsys.readouterr()
            alone = out if code == 0 else err.splitlines()[-1] + "\n"
            assert text + "\n" == alone, f"line {line}"
        assert [d["schema"] for d in documents] == [
            "hydrolog-result/1",
            "hydrolog-result/1",
            "hydrolog-error/1",
            "hydrolog-error/1",
        ]
        assert [d["code"] for d in documents[2:]] == ["calculation_error", "not_found"]

    def test_a_failed_call_does_not_stop_the_batch_and_makes_it_partial(self, station):
        path = write_calls(
            station,
            call("tc kirpich", length_km=8.2, slope_m_per_m=0.023),
            "not json",
            ["a", "list"],
            {"command": "tc kirpich"},
            call("tc nothing"),
            call("gui serve"),
            call("commands batch", input_file="calls.jsonl", output="x.jsonl"),
            call("tc kirpich", length_km=-1, slope_m_per_m=0.023),
            call("hydrolog_tc_kirpich", length_km=1.5, slope_m_per_m=0.01),
        )
        envelope, documents = batch(path)

        assert envelope["status"] == "partial"
        result = envelope["result"]
        assert (result["n_calls"], result["n_ok"], result["n_failed"]) == (9, 2, 7)
        assert result["failed"] == [
            {"line": 2, "command": None, "code": "validation_error"},
            {"line": 3, "command": None, "code": "validation_error"},
            {"line": 4, "command": "tc kirpich", "code": "validation_error"},
            {"line": 5, "command": "tc nothing", "code": "not_found"},
            {"line": 6, "command": "gui serve", "code": "validation_error"},
            {"line": 7, "command": "commands batch", "code": "validation_error"},
            {"line": 8, "command": "tc kirpich", "code": "validation_error"},
        ]
        reasons = [d["details"].get("reason") for d in documents[1:7]]
        assert reasons == [
            "invalid_call",
            "invalid_call",
            "invalid_call",
            None,
            "not_in_batch",
            "not_in_batch",
        ]
        assert documents[7]["details"]["option"] == "length_km"
        assert documents[8]["result"]["tc_min"] > 0
        assert [item["status"] for item in envelope["items"]] == [
            "ok",
            *["failed"] * 7,
            "ok",
        ]
        assert envelope["items"][4] == {
            "id": 5,
            "status": "failed",
            "code": "not_found",
            "message": documents[4]["message"],
        }

    def test_a_call_that_goes_online_or_writes_a_file_is_refused(self, station):
        hydrograph = {"times_min": [0, 10, 20, 30], "discharge_m3s": [0, 5, 2, 0]}
        path = write_calls(
            station,
            call(
                "precip pmaxtp",
                latitude=51.0,
                longitude=16.0,
                duration_min=60,
                probability_percent=1,
            ),
            call("route lag", lag_min=10, output="routed.csv", **hydrograph),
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
        assert documents[2]["result"]["outflow_peak_m3s"] > 0

    def test_the_command_line_prints_the_envelope_and_exits_with_the_outcome(
        self, station, capsys
    ):
        partial = write_calls(
            station, call("tc kirpich", length_km=8.2, slope_m_per_m=0.023), "{}"
        )
        output = station / "results.jsonl"
        argv = ["commands", "batch", "--input-file", str(partial), "--json"]

        assert main([*argv, "--output", str(output)]) == 10
        out, err = capsys.readouterr()
        assert (json.loads(out)["status"], err) == ("partial", "")

        write_calls(station, "{}", "[]")  # the same file, now without a good call
        assert main([*argv, "--output", str(output), "--force"]) == 11
        out, err = capsys.readouterr()
        assert (json.loads(out)["status"], err) == ("failed", "")

    def test_relative_paths_are_taken_from_the_directory_of_the_calls(
        self, station, tmp_path_factory, monkeypatch
    ):
        path = write_calls(
            station, call("stats low-flow", half_year_file=HALF_YEARS_15Y)
        )
        monkeypatch.chdir(tmp_path_factory.mktemp("elsewhere"))
        envelope, documents = batch(path)

        assert envelope["status"] == "ok"
        assert documents[0]["inputs"]["half_year_file"] == str(station / HALF_YEARS_15Y)

    def test_the_path_policy_of_the_batch_covers_every_call(
        self, station, tmp_path_factory
    ):
        outside = tmp_path_factory.mktemp("outside") / HALF_YEARS_15Y
        shutil.copy(station / HALF_YEARS_15Y, outside)
        path = write_calls(
            station,
            call("stats low-flow", half_year_file=HALF_YEARS_15Y),
            call("stats low-flow", half_year_file=str(outside)),
        )
        envelope = run_command(
            "commands batch",
            {"input_file": str(path), "output": str(station / "results.jsonl")},
            allowed_dirs=[station],
        ).to_dict()
        assert envelope["result"]["failed"] == [
            {"line": 2, "command": "stats low-flow", "code": "forbidden"}
        ]

    def test_check_plans_the_output_and_runs_nothing(self, station):
        path = write_calls(station, call("tc kirpich", length_km=1, slope_m_per_m=0.01))
        envelope = run_command(
            "commands batch",
            {
                "input_file": str(path),
                "output": str(station / "r.jsonl"),
                "check": True,
            },
        ).to_dict()
        assert envelope["result"]["targets"][0]["action"] == "write"
        assert "items" not in envelope
        assert not (station / "r.jsonl").exists()

    def test_the_file_errors_of_the_batch_itself(self, station):
        empty = station / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        with pytest.raises(InputDataError) as caught:
            batch(empty)
        assert caught.value.details["reason"] == "empty"

        path = write_calls(station, call("tc kirpich", length_km=1, slope_m_per_m=0.01))
        with pytest.raises(InvalidParameterError) as same:
            run_command(
                "commands batch", {"input_file": str(path), "output": str(path)}
            )
        assert same.value.details["reason"] == "conflict"

        batch(path)
        with pytest.raises(ConflictError):
            batch(path)
        assert batch(path, force=True)[0]["result"]["files"][0]["status"] == "replaced"

    def test_inline_calls_return_the_lines_that_a_file_run_writes(self, station):
        calls = [
            call("tc kirpich", length_km=1.0, slope_m_per_m=0.05),
            call("stats low-flow", half_year_file=str(station / HALF_YEARS_15Y)),
            call("tc nothing"),
            call("tc kirpich", length_km=-1, slope_m_per_m=0.05),
        ]
        written, lines = batch(write_calls(station, *calls))
        progress: list[tuple[int, int | None]] = []
        with reporting(lambda done, total: progress.append((done, total))):
            inline = run_command("commands batch", {"calls": calls}).to_dict()

        assert inline["result"]["results"] == lines
        assert written["result"]["results"] is None
        assert inline["result"].get("files", []) == []
        assert sorted(path.name for path in station.iterdir()) == sorted(
            [DAILY, HALF_YEARS, HALF_YEARS_15Y, "calls.jsonl", "results.jsonl"]
        )
        for key in ("n_calls", "n_ok", "n_failed", "failed"):
            assert inline["result"][key] == written["result"][key]
        assert inline["status"] == "partial" and inline["items"] == written["items"]
        assert progress == [(0, 4), (1, 4), (2, 4), (3, 4), (4, 4)]

    def test_an_inline_call_is_refused_as_a_line_and_names_calls(self):
        envelope = run_command(
            "commands batch",
            {
                "calls": [
                    call("route lag", lag_min=10, output="routed.csv"),
                    {"command": "tc kirpich"},
                ]
            },
        ).to_dict()

        assert envelope["status"] == "failed"
        assert [d["details"] for d in envelope["result"]["results"]] == [
            {"option": "calls", "reason": "not_in_batch", "line": 1},
            {"option": "calls", "reason": "invalid_call", "line": 2},
        ]

    def test_inline_relative_paths_are_taken_from_the_working_directory(
        self, station, monkeypatch
    ):
        monkeypatch.chdir(station)
        envelope = run_command(
            "commands batch",
            {"calls": [call("stats low-flow", half_year_file=HALF_YEARS_15Y)]},
        ).to_dict()

        assert envelope["status"] == "ok"
        assert envelope["result"]["results"][0]["result"]["source"] == "half_years"

    def test_check_without_output_plans_nothing_and_runs_nothing(self):
        progress: list[tuple[int, int | None]] = []
        with reporting(lambda done, total: progress.append((done, total))):
            envelope = run_command(
                "commands batch",
                {
                    "calls": [call("tc kirpich", length_km=1, slope_m_per_m=0.05)],
                    "check": True,
                },
            ).to_dict()

        assert envelope["result"] == {"schema": "hydrolog-plan/1", "targets": []}
        assert progress == []

    def test_inline_calls_and_a_file_exclude_each_other(self, station):
        path = write_calls(station, call("tc kirpich", length_km=1, slope_m_per_m=0.05))
        with pytest.raises(InvalidParameterError) as both:
            run_command(
                "commands batch",
                {"input_file": str(path), "calls": [call("tc kirpich")]},
            )
        assert both.value.details["reason"] == "one_of"
        with pytest.raises(InvalidParameterError) as neither:
            run_command("commands batch", {"output": str(station / "r.jsonl")})
        assert neither.value.details["reason"] == "one_of"


class TestHalfYearsInTheFrequencyCommands:
    def test_flood_frequency_fits_the_larger_half_year_maxima(self, station):
        half = run(
            "stats flood-frequency", half_year_file=str(station / HALF_YEARS)
        ).to_dict()["result"]
        given = run("stats flood-frequency", values=Q_MAXIMA).to_dict()["result"]

        assert half["source"] == "half_years" and given["source"] == "values"
        assert half["annual_maxima"] == Q_MAXIMA
        assert half["hydrological_years"] == [2019, 2020, 2021, 2022, 2023]
        assert half["incomplete_years"] == []
        assert half["distributions"] == given["distributions"]

    def test_a_year_with_one_half_year_is_left_out_and_named(self, station):
        path = station / HALF_YEARS_15Y
        rows = path.read_text(encoding="utf-8").splitlines()
        header = rows[0].split(",")
        column = header.index("Q_max [m3/s]")
        at = rows.index(next(row for row in rows if row.startswith("2012,summer,")))
        cells = rows[at].split(",")
        cells[column] = ""
        rows[at] = ",".join(cells)
        path.write_text("\n".join(rows) + "\n", encoding="utf-8")

        result = run("stats flood-frequency", half_year_file=str(path)).to_dict()
        assert result["result"]["hydrological_years"] == [
            year for year in range(2009, 2024) if year != 2012
        ]
        assert result["result"]["incomplete_years"] == [2012]
        # the minima of 2012 are both there
        low = run("stats low-flow", half_year_file=str(path)).to_dict()
        assert low["result"]["n_years"] == 15

    def test_low_flow_fits_the_smaller_half_year_minima(self, station):
        envelope = run(
            "stats low-flow",
            half_year_file=str(station / HALF_YEARS_15Y),
            return_periods=[2, 10],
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

    def test_homogeneity_takes_the_years_of_the_file(self, station):
        result = run(
            "stats homogeneity",
            half_year_file=str(station / HALF_YEARS),
            split_year=2021,
        ).to_dict()["result"]
        given = run(
            "stats homogeneity",
            values=Q_MAXIMA,
            years=[2019, 2020, 2021, 2022, 2023],
            split_year=2021,
        ).to_dict()["result"]

        assert (result["source"], result["hydrological_years"]) == (
            "half_years",
            [2019, 2020, 2021, 2022, 2023],
        )
        assert (given["source"], given["hydrological_years"]) == ("values", None)
        for test in ("mann_whitney", "kolmogorov_smirnov", "pettitt"):
            assert result[test] == given[test]

    def test_the_period_chooses_the_years_of_a_daily_series_or_the_file(self, station):
        half = run(
            "stats flood-frequency",
            half_year_file=str(station / HALF_YEARS),
            first_year=2020,
            last_year=2022,
        ).to_dict()["result"]
        assert half["hydrological_years"] == [2020, 2021, 2022]

        # The daily series' complete years are 2019, 2020 and 2023 (days are missing in
        # 2021 and 2022): from 2020 on two are left.
        options = {"input_file": str(station / DAILY), "value_column": "Q"}
        daily = run("stats homogeneity", **options, date_column="date").to_dict()
        assert daily["result"]["hydrological_years"] == [2019, 2020, 2023]
        with pytest.raises(CalculationError) as short:
            run("stats homogeneity", **options, date_column="date", first_year=2020)
        assert short.value.details["count"] == 2

    def test_a_period_needs_years_and_the_sources_exclude_each_other(self, station):
        with pytest.raises(InvalidParameterError) as caught:
            run("stats flood-frequency", values=Q_MAXIMA, first_year=2020)
        assert caught.value.details == {
            "option": "first_year",
            "reason": "not_applicable",
        }
        with pytest.raises(InvalidParameterError) as both:
            run(
                "stats low-flow",
                half_year_file=str(station / HALF_YEARS),
                dates=["2020-01-01"],
            )
        assert both.value.details["reason"] == "conflict"
        with pytest.raises(CalculationError) as empty:
            run(
                "stats flood-frequency",
                half_year_file=str(station / HALF_YEARS),
                first_year=2030,
            )
        assert empty.value.details["reason"] == "no_values_in_period"

    @pytest.mark.parametrize(
        ("command", "name"),
        [
            ("stats characteristic", HALF_YEARS),
            ("stats seasonality", HALF_YEARS),
            ("stats flood-frequency", HALF_YEARS),
            ("stats homogeneity", HALF_YEARS),
            ("stats low-flow", HALF_YEARS_15Y),
        ],
    )
    def test_inline_half_years_give_the_result_of_a_json_half_year_file(
        self, station, command, name
    ):
        records = read_table(station / name).records()
        path = station / "half_years.json"
        path.write_text(json.dumps(records), encoding="utf-8")

        from_file = run_command(command, {"half_year_file": str(path)}).to_dict()
        inline = run_command(command, {"half_years": records}).to_dict()

        assert from_file["status"] == "ok"
        assert from_file["inputs"]["half_year_file"] == str(path)
        assert inline["inputs"]["half_years"] == records
        del from_file["inputs"], inline["inputs"]
        assert inline == from_file

    def test_a_flaw_of_inline_half_years_is_their_validation_error(self):
        with pytest.raises(InvalidParameterError) as caught:
            run_command(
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
