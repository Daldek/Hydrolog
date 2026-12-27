"""What Hydrolog writes has the present names of the fields (Nogat DAT-10, ADR-0091)."""

from __future__ import annotations

import json
from importlib import resources
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from szkarpawa import Deprecated

from hydrolog._field_names import REMOVED_IN, present_names
from hydrolog.exceptions import InvalidParameterError
from hydrolog.hydrometrics import fit_rating_curve
from hydrolog.morphometry import WatershedParameters
from hydrolog.routing import (
    Channel,
    Hydrograph,
    LagReach,
    LevelPoolReach,
    MuskingumCungeReach,
    RoutingNetwork,
)
from hydrolog.runoff import NashIUH, convolve_discrete
from hydrolog.runoff.clark_iuh import ClarkUHResult
from hydrolog.runoff.nash_iuh import NashUHResult
from hydrolog.runoff.snyder_uh import SnyderParameters, SnyderShape, SnyderUHResult
from hydrolog.runoff.unit_hydrograph import UnitHydrographResult
from hydrolog.tool import TOOL

OLD = frozenset(present_names())
TIMES = [0, 10, 20, 30]
FLOWS = [1, 9, 4, 1]
LEVELS = [float(h) for h in range(40, 100, 4)]


def old(**arguments: Any) -> dict[str, Any]:
    """Arguments by their old names, which no signature has."""
    return arguments


def names(document):
    """Every key of a document and of the objects inside it."""
    if isinstance(document, dict):
        yield from document
        for item in document.values():
            yield from names(item)
    elif isinstance(document, list):
        for item in document:
            yield from names(item)


@pytest.mark.parametrize(
    "command", [c for c in TOOL.commands() if c.examples], ids=lambda c: c.name
)
def test_no_result_of_an_example_has_an_old_name(command, tmp_path):
    for number, options in enumerate(command.examples):
        chosen = dict(options)
        for option in command.options:
            if option.path_role == "output" and option.name in chosen:
                chosen[option.name] = str(tmp_path / f"{number}-{option.name}")
        result = TOOL.run_command(command, chosen).to_dict()["result"]
        assert OLD.isdisjoint(names(result))


def test_no_schema_of_the_package_has_an_old_name():
    for path in (resources.files("hydrolog") / "schemas").iterdir():
        if path.name.endswith(".json"):
            assert OLD.isdisjoint(names(json.loads(path.read_text("utf-8")))), path


def test_a_table_is_a_csv_of_the_data_model_and_says_where_it_comes_from(tmp_path):
    source = tmp_path / "inflow.csv"
    source.write_text("time_min,discharge_m3s\n0,1\n10,9\n20,1\n", encoding="utf-8")
    output = tmp_path / "out" / "outflow.csv"

    envelope = TOOL.run_command(
        "route lag",
        {"lag_min": 10, "input_file": str(source), "output": str(output)},
    ).to_dict()

    lines = output.read_bytes().split(b"\r\n")
    assert lines[0] == b"time_min,discharge_m3_per_s"
    assert lines[-1] == b"" and not any(b"\n" in line for line in lines)
    (entry,) = envelope["provenance"]["inputs"]
    assert (entry["variable"], entry["unit"]) == ("discharge_m3s", "m3/s")
    beside = json.loads((output.parent / "PROVENANCE.json").read_text("utf-8"))
    assert beside["files"]["outflow.csv"]["inputs"] == [entry]
    # the table is a valid input again
    again = TOOL.run_command("route lag", {"lag_min": 10, "input_file": str(output)})
    assert again.result.inflow_peak_m3_per_s == 9.0


def test_the_origin_of_a_station_s_series_is_named(tmp_path):
    series = {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q",
        "variable": "Q",
        "unit": "m3/s",
        "step": "day",
        "dates": [f"2023-01-{day:02d}" for day in range(1, 32)],
        "values": [5.0] * 31,
        "station": "149200190",
    }
    path = tmp_path / "raba.json"
    path.write_text(
        json.dumps(
            {
                "schema": "nogat-handoff/1",
                "payload": series,
                "provenance": {"series": {"provider": "IMGW", "station": "1"}},
            }
        ),
        encoding="utf-8",
    )

    envelope = TOOL.run_command(
        "stats runoff-volume",
        {"input_file": str(path), "value_column": "Q", "date_column": "date"},
    ).to_dict()

    (entry,) = envelope["provenance"]["inputs"]
    del entry["sha256"]
    assert entry == {
        "option": "input_file",
        "provider": "IMGW",
        "station_code": "149200190",
        "variable": "Q",
        "unit": "m3/s",
    }


def test_a_network_of_the_old_names_is_written_in_the_present_ones():
    document = {
        "schema": "hydrolog-network/1",
        "nodes": [
            {
                "id": "A",
                "type": "subcatchment",
                "times_min": TIMES,
                "discharge_m3s": FLOWS,
            },
            {
                "id": "D",
                "type": "reservoir",
                "from": ["A"],
                "storage_m3": [0, 6000],
                "outflow_m3s": [0, 5],
                "initial_outflow_m3s": 1,
            },
            {"id": "OUT", "type": "outlet", "from": ["D"]},
        ],
    }

    written = RoutingNetwork.from_document(document).to_document()

    assert OLD.isdisjoint(names(written))
    assert written["nodes"][1]["initial_outflow_m3_per_s"] == 1
    text = resources.files("hydrolog") / "schemas" / "hydrolog-network-1.schema.json"
    Draft202012Validator(json.loads(text.read_text("utf-8"))).validate(written)


class TestTheOldNamesInPython:
    """An attribute and an argument work by the old name and say which one to use."""

    def test_an_attribute(self):
        hydrograph = Hydrograph(TIMES, FLOWS)

        with pytest.warns(Deprecated) as caught:
            values = hydrograph.discharge_m3s

        assert values is hydrograph.discharge_m3_per_s
        assert caught[0].message.details == {
            "name": "discharge_m3s",
            "replacement": "discharge_m3_per_s",
            "removed_in": REMOVED_IN,
        }
        assert caught[0].filename == __file__

    @pytest.mark.parametrize(
        ("kind", "former"),
        [
            (ClarkUHResult, "ordinates_m3s"),
            (NashUHResult, "ordinates_m3s"),
            (SnyderParameters, "standard_peak_discharge_m3s"),
            (SnyderShape, "ordinates_m3s"),
            (SnyderUHResult, "ordinates_m3s"),
            (UnitHydrographResult, "ordinates_m3s"),
        ],
    )
    def test_the_attributes_of_the_unit_hydrographs(self, kind, former):
        made = object.__new__(kind)
        object.__setattr__(made, former.replace("m3s", "m3_per_s"), 1.5)

        with pytest.warns(Deprecated):
            assert getattr(made, former) == 1.5

    @pytest.mark.parametrize(
        ("build", "attribute", "value"),
        [
            (
                lambda: Hydrograph(TIMES, **old(discharge_m3s=FLOWS)),
                "timestep_min",
                10.0,
            ),
            (
                lambda: WatershedParameters(area_km2=3.0, **old(forest_pct=40.0)),
                "forest_percent",
                40.0,
            ),
            (
                lambda: LevelPoolReach([0, 6000], **old(outflow_m3s=[0, 5])),
                "subreaches",
                1,
            ),
            (
                lambda: MuskingumCungeReach(
                    length_km=2,
                    slope_m_per_m=0.002,
                    celerity_m_per_s=1.5,
                    top_width_m=10,
                    **old(reference_discharge_m3s=5),
                ),
                "reference_discharge_m3_per_s",
                5.0,
            ),
            (
                lambda: Channel("R", LagReach(10), **old(initial_outflow_m3s=2)),
                "initial_outflow_m3_per_s",
                2.0,
            ),
            (
                lambda: LagReach(10).route(
                    Hydrograph(TIMES, FLOWS), **old(initial_outflow_m3s=1)
                ),
                "model",
                "lag",
            ),
            (
                lambda: Hydrograph.from_step(
                    timestep_min=10, **old(discharge_m3s=FLOWS)
                ),
                "timestep_min",
                10.0,
            ),
            (
                lambda: convolve_discrete(
                    [2.0], timestep_min=10, **old(unit_hydrograph_m3s=[0.5])
                ),
                "peak_discharge_m3_per_s",
                1.0,
            ),
            (
                lambda: fit_rating_curve(
                    LEVELS,
                    h0_initial=0.0,
                    **old(discharges_m3s=[h * h / 1000 for h in LEVELS]),
                ),
                "b",
                pytest.approx(2.0, abs=1e-6),
            ),
        ],
    )
    def test_an_argument(self, build, attribute, value):
        with pytest.warns(Deprecated) as caught:
            made = build()

        assert getattr(made, attribute) == value
        assert [item.filename for item in caught] == [__file__]

    def test_an_argument_under_both_names_has_one_value(self):
        with pytest.warns(Deprecated):
            made = WatershedParameters(
                area_km2=3.0, forest_percent=40.0, **old(forest_pct=None)
            )
        assert made.forest_percent == 40.0

        both = {"forest_percent": 40.0, "forest_pct": 4.0}
        for order in (both, dict(reversed(both.items()))):
            with (
                pytest.warns(Deprecated),
                pytest.raises(InvalidParameterError) as caught,
            ):
                WatershedParameters(area_km2=3.0, **old(**order))
            assert caught.value.details["reason"] == "names_disagree"

    def test_the_estimation_of_lutz(self):
        fields = {"L_km": 8.2, "Lc_km": 4.5, "slope": 0.023, "manning_n": 0.035}
        with pytest.warns(Deprecated):
            old = NashIUH.from_lutz(**fields, urban_pct=5.0, forest_pct=40.0)

        new = NashIUH.from_lutz(**fields, urban_percent=5.0, forest_percent=40.0)
        assert (old.n, old.k_min) == (new.n, new.k_min)
