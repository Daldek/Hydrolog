"""A file that contradicts the use a command makes of it (ADR-0092)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydrolog.exceptions import InputDataError, InvalidParameterError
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


@pytest.mark.parametrize(
    ("header", "rows", "timestep", "told"),
    [
        ("time_min,P [mm]", ["10,4", "20,20", "30,6"], None, 10.0),
        ("time_min,P [mm]", ["10,4", "20,20", "30,6"], 10.0, None),
        ("time_min [h],P [mm]", ["1,4", "2,20", "3,6"], 10.0, 60.0),
        (
            "time,P [mm]",
            ["2024-07-01T00:00Z,4", "2024-07-01T01:00Z,20", "2024-07-01T02:00Z,6"],
            5.0,
            60.0,
        ),
        ("date,P [mm]", ["2024-07-01,4", "2024-07-02,20"], None, 1440.0),
        ("time_min,P [mm]", ["5,4", "10,20", "15,6", "25,2"], 5.0, 5.0),
        ("station,P [mm]", ["1,4", "2,20", "3,6"], None, None),
    ],
)
def test_the_step_of_a_rain_file(tmp_path, header, rows, timestep, told):
    path = _file(tmp_path / "a.csv", header, rows)
    step = {} if timestep is None else {"timestep_min": timestep}
    found = _run("hydrograph generate", input_file=path, **STORM, **step)
    notices = [n for n in found["notices"] if n["code"] == "step_not_of_the_file"]
    if told is None:
        assert not notices
        return
    assert [n["details"]["file_step_min"] for n in notices] == [told]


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
