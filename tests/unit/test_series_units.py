"""The unit a series declares, read by the commands that compute in a unit of their own.

Ten days of a constant daily value from 1 November 2020 (hydrological year 2021): as
discharge in m³/s, ``stats runoff-volume`` sums them to 10 × 86,400 s × Q.
"""

from __future__ import annotations

import datetime as dt
from pathlib import Path
from typing import Any

import pytest

from hydrolog.exceptions import InvalidParameterError
from hydrolog.tool import TOOL


def _series(tmp_path: Path, header: str, value: float = 1.0) -> Path:
    """Write ``date,<header>`` with ten days of ``value`` and return the file."""
    first = dt.date(2020, 11, 1)
    rows = [f"{first + dt.timedelta(days=day)},{value}" for day in range(10)]
    path = tmp_path / "series.csv"
    path.write_text("\n".join([f"date,{header}", *rows]) + "\n", encoding="utf-8")
    return path


def _runoff_volume(path: Path, column: str) -> dict[str, Any]:
    return TOOL.run_command(
        "stats runoff-volume",
        {"input_file": str(path), "value_column": column, "date_column": "date"},
    ).to_dict()


def _codes(envelope: dict[str, Any]) -> list[str]:
    return [item["code"] for item in envelope["notices"]]


def test_a_column_in_litres_per_second_is_converted_to_cubic_metres(tmp_path):
    envelope = _runoff_volume(_series(tmp_path, "spring_yield [l/s]"), "spring_yield")
    # 1 l/s = 0.001 m³/s over 10 days of 86,400 s
    assert envelope["result"]["years"][0]["volume_m3"] == pytest.approx(864.0)
    assert "unit_assumed" not in _codes(envelope)


def test_a_column_in_cubic_metres_per_second_is_read_as_it_is(tmp_path):
    envelope = _runoff_volume(_series(tmp_path, "Q [m3/s]"), "Q")
    assert envelope["result"]["years"][0]["volume_m3"] == 864000.0
    assert "unit_assumed" not in _codes(envelope)


def test_a_unit_that_does_not_convert_to_the_commands_is_refused(tmp_path):
    with pytest.raises(InvalidParameterError) as caught:
        _runoff_volume(_series(tmp_path, "H [cm]"), "H")
    assert caught.value.code == "validation_error"
    details = caught.value.details
    assert (details["reason"], details["unit"], details["expected"]) == (
        "unit_mismatch",
        "cm",
        "m3/s",
    )
    assert details["column"] == "H [cm]"
    assert caught.value.hint is not None
    assert "cm" in caught.value.hint and "m3/s" in caught.value.hint


def test_a_column_without_a_unit_is_taken_in_the_commands_with_a_warning(tmp_path):
    envelope = _runoff_volume(_series(tmp_path, "Q"), "Q")
    assert envelope["result"]["years"][0]["volume_m3"] == 864000.0
    (assumed,) = [
        item for item in envelope["notices"] if item["code"] == "unit_assumed"
    ]
    assert assumed["level"] == "warning"
    assert assumed["details"] == {"unit": "m3/s", "column": "Q"}


def test_a_threshold_is_in_the_unit_the_series_declares(tmp_path):
    # 0.5 l/s every day, below a threshold of 1 l/s: one sequence of all ten days,
    # its threshold and deficit stated in m³/s, the result's unit
    path = _series(tmp_path, "spring_yield [l/s]", value=0.5)
    result = TOOL.run_command(
        "stats low-flow-sequences",
        {
            "input_file": str(path),
            "value_column": "spring_yield",
            "date_column": "date",
            "threshold": 1.0,
        },
    ).to_dict()["result"]
    assert result["unit"] == "m3/s"
    assert result["threshold"] == pytest.approx(0.001)
    assert result["n_events"] == 1
    assert result["total_deficit_volume_m3"] == pytest.approx(10 * 0.0005 * 86400)
