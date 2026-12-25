"""A file that contradicts the use a command makes of it (ADR-0092)."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydrolog.catalog.inputs import read_table
from hydrolog.exceptions import InputDataError, InvalidParameterError
from hydrolog.testing import file_forms
from hydrolog.tool import TOOL

DAYS = np.arange("2010-11-01", "2016-11-01", dtype="datetime64[D]").astype(str)
DAILY = [f"{day},{20 + n * 7 % 31}" for n, day in enumerate(DAYS)]
STORM: dict[str, Any] = {"cn": 75, "area_km2": 5, "tc_min": 60, "value_column": "P"}


def _file(path: Path, header: str, rows: list[str]) -> str:
    path.write_text("\n".join([header, *rows]) + "\n", encoding="utf-8")
    return str(path)


def _run(command: str, **options: object) -> dict[str, Any]:
    return TOOL.run_command(command, options).to_dict()


def _codes(document: dict[str, Any]) -> list[str]:
    return [item["code"] for item in document["notices"]]


@pytest.mark.parametrize(
    ("command", "options", "header"),
    [
        ("stats low-flow", {}, "H [cm]"),
        ("stats characteristic", {}, "H [cm]"),
        ("stats characteristic", {"parameter": "H"}, "Q [m3/s]"),
        ("stats characteristic", {"parameter": "T"}, "Q [l/s]"),
        ("stats low-flow-sequences", {"parameter": "H"}, "Q [m3/s]"),
    ],
)
def test_a_unit_of_another_quantity_is_refused(tmp_path, command, options, header):
    path = _file(tmp_path / "a.csv", f"date,{header}", DAILY)
    series = {"input_file": path, "value_column": header, "date_column": "date"}
    with pytest.raises(InvalidParameterError) as caught:
        _run(command, **series, **options)
    assert caught.value.details["reason"] == "unit_mismatch"
    assert caught.value.details["column"] == header


@pytest.mark.parametrize("unit", ["cm", "m", "m a.s.l."])
def test_a_stage_keeps_its_unit(tmp_path, unit):
    path = _file(tmp_path / "a.csv", f"date,H [{unit}]", DAILY)
    found = _run(
        "stats characteristic",
        input_file=path,
        value_column="H",
        date_column="date",
        parameter="H",
    )
    assert found["result"]["unit"] == unit


def test_discharges_are_no_levels(tmp_path):
    path = _file(tmp_path / "a.csv", "Q [m3/s]", ["1", "2", "3", "5"])
    with pytest.raises(InvalidParameterError) as caught:
        _run("hydrometrics water-level-zones", input_file=path, value_column="Q")
    assert caught.value.details["reason"] == "unit_mismatch"


def _columns(path: Path, columns: dict[str, list[object]]) -> str:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(columns)
        writer.writerows(zip(*columns.values(), strict=True))
    return str(path)


@pytest.mark.parametrize("form", file_forms()["rain_times"], ids=lambda f: str(f))
def test_every_form_of_a_time(tmp_path, form):
    depths = {"P [mm]": [1, 20, 6, 2]}
    options = {**STORM, "value_column": "P [mm]"}
    for columns in ({**form["columns"], **depths}, {**depths, **form["columns"]}):
        path = _columns(tmp_path / "a.csv", columns)
        if "refused" in form:
            with pytest.raises(InputDataError) as caught:
                _run("hydrograph generate", input_file=path, **options)
            assert caught.value.details["reason"] == form["refused"]
            continue
        found = _run("hydrograph generate", input_file=path, **options)
        assert found["result"]["timestep_min"] == (form["step_min"] or 5.0)
        assumed = "timestep_assumed" in _codes(found)
        assert assumed == (form["step_min"] is None)


@pytest.mark.parametrize("form", file_forms()["units"], ids=lambda f: str(f))
def test_every_form_of_a_unit(tmp_path, form):
    columns = {
        form["column"]: ["3"],
        **{k: [v] for k, v in form.get("beside", {}).items()},
    }
    table = read_table(_columns(tmp_path / "a.csv", columns))
    remarks = form["needed"] in ("min", "m")

    def read() -> Any:
        if remarks:
            name = form["column"]
            return table.numbers_or_as_read(name, form["needed"], option="x")[0]
        values, stated = table.numbers_in(form["column"], form["needed"], option="x")
        assert (stated is not None) == form["stated"]
        return values[0]

    if "refused" in form:
        with pytest.raises(InvalidParameterError) as caught:
            read()
        assert caught.value.details["reason"] == form["refused"]
    else:
        assert read() == pytest.approx(3 * form["factor"])


HOURS = ["2024-07-01T00:00Z", "2024-07-01T01:00Z", "2024-07-01T02:00Z"]


@pytest.mark.parametrize(
    ("header", "rows", "given", "used", "told"),
    [
        ("time_min,P", ["5,4", "10,20", "15,6"], None, 5.0, []),
        ("time_min,P", ["10,4", "20,20", "30,6"], None, 10.0, ["step_of_the_file"]),
        ("time_min,P", ["10,4", "20,20", "30,6"], 10.0, 10.0, []),
        (
            "time_min [h],P",
            ["1,4", "2,20", "3,6"],
            10.0,
            10.0,
            ["step_not_of_the_file"],
        ),
        (
            "time_min [h],P",
            ["0,4", "0.333333,20", "0.666667,6", "1,2"],
            None,
            20.0,
            ["step_of_the_file"],
        ),
        (
            "time,P",
            [f"{at},{depth}" for at, depth in zip(HOURS, (4, 20, 6), strict=True)],
            None,
            60.0,
            ["step_of_the_file"],
        ),
        (
            "date,P",
            ["2024-07-01,4", "2024-07-02,20"],
            None,
            1440.0,
            ["step_of_the_file"],
        ),
        # a gap: the step of the other rows, and the notice
        (
            "time_min,P",
            ["10,4", "20,20", "30,6", "60,2"],
            None,
            10.0,
            ["step_not_of_the_file"],
        ),
        # a date without its hour has no step
        (
            "date,P",
            ["2024-07-01,4", "2024-07-01,20", "2024-07-01,6"],
            None,
            5.0,
            [],
        ),
        ("station,P", ["1,4", "2,20", "3,6"], None, 5.0, []),
    ],
)
def test_the_step_of_a_rain_file(tmp_path, header, rows, given, used, told):
    path = _file(tmp_path / "a.csv", f"{header} [mm]", rows)
    step = {} if given is None else {"timestep_min": given}
    found = _run("hydrograph generate", input_file=path, **STORM, **step)
    assert [code for code in _codes(found) if code.startswith("step_")] == told
    storm = {name: value for name, value in STORM.items() if name != "value_column"}
    depths = [float(row.split(",")[1]) for row in rows]
    inline = _run("hydrograph generate", depths_mm=depths, timestep_min=used, **storm)
    assert found["result"] == inline["result"]


@pytest.mark.parametrize("command", ["hydrograph generate", "scs effective"])
def test_rain_with_the_newest_row_first_is_refused(tmp_path, command):
    path = _file(tmp_path / "a.csv", "time_min,P [mm]", ["30,6", "20,20", "10,4"])
    options = STORM if command == "hydrograph generate" else {"cn": 75}
    with pytest.raises(InputDataError) as caught:
        _run(command, input_file=path, **{"value_column": "P", **options})
    assert caught.value.details["reason"] == "times_not_increasing"


def test_a_unit_in_parentheses(tmp_path):
    rows = ["0,1000", "1,9000", "2,4000", "3,1000"]
    header = "t (h),Q (l/s)"
    path = _file(tmp_path / "a.csv", header, rows)
    columns = {"time_column": "t (h)", "value_column": "Q (l/s)"}
    found = _run("route lag", input_file=path, lag_min=60, **columns)["result"]
    minutes = ["0,1", "60,9", "120,4", "180,1"]
    path = _file(tmp_path / "b.csv", "time_min,discharge_m3s", minutes)
    assert found == _run("route lag", input_file=path, lag_min=60)["result"]


@pytest.mark.parametrize(
    ("command", "option", "header", "rows"),
    [
        (
            "route lag",
            "input_file",
            "time_min,discharge_m3s",
            ["0,987.5", '60,"1,234"', "120,990.1"],
        ),
        (
            "precip areal",
            "gauges_file",
            "name,x,y,precipitation_mm",
            ["A,0.5,0.5,20.5", 'B,"1,500",0.5,30.1'],
        ),
        (
            "network stats",
            "segments_file",
            "segment_id,upstream_ids,length_km",
            ["1,,2.5", '2,1,"1,234"'],
        ),
    ],
)
def test_a_separator_of_thousands_is_refused(tmp_path, command, option, header, rows):
    options: dict[str, object] = {option: _file(tmp_path / "a.csv", header, rows)}
    if command == "route lag":
        options["lag_min"] = 60
    if command == "precip areal":
        options["method"] = "arithmetic"
        rows[1] = 'B,1.5,0.5,"1,234"'
        options[option] = _file(tmp_path / "b.csv", header, rows)
    with pytest.raises(InputDataError) as caught:
        _run(command, **options)
    assert caught.value.details["reason"] == "thousands_separator"
    assert caught.value.details["value"] == "1,234"
