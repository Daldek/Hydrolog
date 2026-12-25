"""Every command that reads a column with a unit heeds the unit in its header.

Each case is one file written twice, in the unit of the command and in another one named
in square brackets: the result is the same. A unit of another quantity is refused.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from hydrolog.exceptions import InvalidParameterError
from hydrolog.tool import TOOL

ROUTE = ("time_min,Q", "0,1\n60,9\n120,4\n180,1\n")
ROUTE_IN_OTHERS = ("t [h],Q [l/s]", "0,1000\n1,9000\n2,4000\n3,1000\n")
DAILY = np.arange("2019-11-01", "2021-11-01", dtype="datetime64[D]").astype(str)
CURVE = "0.25,1.2\n0.5,1.6\n1,2\n2,2.4\n"
NETWORK = {
    "schema": "hydrolog-network/1",
    "nodes": [
        {"id": "Q", "type": "subcatchment"},
        {"id": "R", "type": "reach", "from": ["Q"], "method": "lag", "lag_min": 60},
        {"id": "OUT", "type": "outlet", "from": ["R"]},
    ],
}


def daily(header: str, factor: float) -> tuple[str, str]:
    rows = [f"{date},{(5 + n % 7) * factor}" for n, date in enumerate(DAILY)]
    return header, "\n".join(rows) + "\n"


def gauged(header: str, factor: float) -> tuple[str, str]:
    rows = [f"{h},{h * h / 1000 * factor}" for h in range(40, 100, 4)]
    return header, "\n".join(rows) + "\n"


FLOWS = {"input_file": None, "value_column": "Q", "date_column": "date"}
TIMED = {"input_file": None, "value_column": "Q"}
STORM = {
    "hyetograph_type": "euler_ii",
    "duration_min": 60,
    "timestep_min": 15,
    "depth_duration_file": None,
}
UNIT_HYDROGRAPH = {"cn": 75, "area_km2": 5, "tc_min": 60}
CURVES = (
    ("duration_min,depth_mm", "15,12\n30,16\n60,20\n120,24\n"),
    ("duration_min [h],depth_mm [cm]", CURVE),
)
RAIN = (("P", "5\n20\n10\n"), ("P [cm]", "0.5\n2\n1\n"))
CASES: list[tuple[str, dict[str, Any], tuple[str, str], tuple[str, str]]] = [
    *(
        (name, {**TIMED, **options}, ROUTE, ROUTE_IN_OTHERS)
        for name, options in (
            ("route lag", {"lag_min": 60}),
            ("route muskingum", {"k_min": 60, "muskingum_x": 0.2}),
            ("route cascade", {"n": 2, "k_min": 60}),
            (
                "route muskingum-cunge",
                {
                    "length_km": 8,
                    "slope_m_per_m": 0.001,
                    "celerity_m_per_s": 1.5,
                    "top_width_m": 20,
                },
            ),
        )
    ),
    (
        "route level-pool",
        {
            "rating_file": None,
            "times_min": [0, 60, 120, 180],
            "discharge_m3_per_s": [1, 9, 4, 1],
        },
        ("storage_m3,outflow_m3s,stage_m", "0,0,0\n60000,5,2\n180000,20,4\n"),
        (
            "storage_m3,outflow_m3s [l/s],stage_m [cm]",
            "0,0,0\n60000,5000,200\n180000,20000,400\n",
        ),
    ),
    ("route network", {"inflows_file": None}, ROUTE, ROUTE_IN_OTHERS),
    *(
        (
            name,
            {**FLOWS, **options},
            daily("date,Q [m3/s]", 1),
            daily("date,Q [l/s]", 1000),
        )
        for name, options in (
            ("stats runoff-volume", {}),
            ("stats regime", {}),
            ("stats baseflow", {}),
            ("stats low-flow-sequences", {"threshold_method": "mean_annual_minimum"}),
        )
    ),
    (
        "hydrometrics rating-curve",
        {"input_file": None, "level_column": "H", "discharge_column": "Q"},
        gauged("H,Q [m3/s]", 1),
        gauged("H,Q [l/s]", 1000),
    ),
    ("precip hyetograph", STORM, *CURVES),
    ("hydrograph generate", {**UNIT_HYDROGRAPH, **STORM}, *CURVES),
    ("report generate", {**UNIT_HYDROGRAPH, **STORM}, *CURVES),
    ("scs effective", {"cn": 75, "input_file": None, "value_column": "P"}, *RAIN),
    (
        "hydrograph generate",
        {
            **UNIT_HYDROGRAPH,
            "input_file": None,
            "value_column": "P",
            "timestep_min": 15,
        },
        *RAIN,
    ),
    (
        "network stats",
        {"segments_file": None},
        ("segment_id,upstream_ids,length_km", "1,,1.5\n2,,2\n3,1;2,0.5\n"),
        ("segment_id,upstream_ids,length_km [m]", "1,,1500\n2,,2000\n3,1;2,500\n"),
    ),
]


def run(
    command: str, options: dict[str, Any], table: tuple[str, str], folder: Path
) -> dict[str, Any]:
    """Run ``command`` with ``table`` as the file of its option that is None."""
    path = folder / "table.csv"
    path.write_text("\n".join(table), encoding="utf-8")
    call = {name: str(path) if v is None else v for name, v in options.items()}
    if "inflows_file" in call:
        call["network"] = NETWORK
        if "t [h]" in table[0]:
            call["time_column"] = "t"
    elif options.get("value_column") == "Q" and "t [h]" in table[0]:
        call["time_column"] = "t"
    envelope: dict[str, Any] = TOOL.run_command(command, call).to_dict()
    return envelope["result"]


def near(found: Any, expected: Any) -> bool:
    if isinstance(expected, dict):
        return found.keys() == expected.keys() and all(
            near(found[key], expected[key]) for key in expected
        )
    if isinstance(expected, list):
        return len(found) == len(expected) and all(map(near, found, expected))
    if isinstance(expected, float):
        return bool(found == pytest.approx(expected, rel=1e-9, abs=1e-12))
    return bool(found == expected)


@pytest.mark.parametrize(
    ("command", "options", "own", "other"),
    CASES,
    ids=[f"{case[0]}-{case[3][0]}" for case in CASES],
)
def test_a_file_in_other_units_gives_the_same_result(
    command, options, own, other, tmp_path
):
    expected = run(command, options, own, tmp_path)

    found = run(command, options, other, tmp_path)

    assert near(json.loads(json.dumps(found)), json.loads(json.dumps(expected)))


@pytest.mark.parametrize(
    ("command", "options", "table", "unit"),
    [
        ("route lag", {**TIMED, "lag_min": 60}, ("time_min [mm],Q", ROUTE[1]), "mm"),
        ("precip hyetograph", STORM, ("duration_min,depth_mm [mm/h]", CURVE), "mm/h"),
        (
            "network stats",
            {"segments_file": None},
            ("segment_id,upstream_ids,length_km [h]", "1,,1.5\n"),
            "h",
        ),
    ],
)
def test_a_unit_of_another_quantity_is_refused(command, options, table, unit, tmp_path):
    with pytest.raises(InvalidParameterError) as caught:
        run(command, options, table, tmp_path)

    details = caught.value.details
    assert (details["reason"], details["unit"]) == ("unit_mismatch", unit)


def test_a_remark_beside_the_times_changes_nothing(tmp_path):
    options = {**TIMED, "lag_min": 60}

    found = run("route lag", options, ("time_min [UTC],Q", ROUTE[1]), tmp_path)

    assert found == run("route lag", options, ROUTE, tmp_path)


def test_a_station_table_with_a_unit_in_a_header_is_refused(tmp_path):
    path = tmp_path / "stations.csv"
    path.write_text("name,x,y,precipitation_mm [cm]\nA,0,0,1\n", encoding="utf-8")

    with pytest.raises(Exception) as caught:
        TOOL.run_command(
            "precip areal", {"method": "arithmetic", "stations_file": str(path)}
        )

    assert caught.value.details["reason"] == "missing_column"
