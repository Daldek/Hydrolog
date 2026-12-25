"""Documents in the old and in the present field names are read alike (DAT-1.1).

The readers take a field by its presence, the present name where both stand, and pass
over a field they do not know (DAT-6.1). Hydrolog still writes the old names.
"""

from __future__ import annotations

import copy
import json
import warnings
from importlib import resources

import numpy as np
import pytest
from jsonschema import Draft202012Validator
from szkarpawa import UnknownField

from hydrolog._field_names import PresentName, present_names
from hydrolog.catalog.inputs import load_hydrograph, load_rating
from hydrolog.exceptions import InputDataError, InvalidParameterError
from hydrolog.morphometry import WatershedParameters
from hydrolog.routing import Hydrograph, RoutingNetwork
from hydrolog.tool import TOOL

NAMES = present_names()
WATERSHED = {
    "area_km2": 12.0,
    "cn": 75,
    "manning_n": 0.035,
    "Lc_km": 3.0,
    "flow_path_length_km": 6.5,
    "flow_path_equal_area_slope_m_per_m": 0.012,
    "urban_pct": 5.0,
    "forest_pct": 40.0,
}
NETWORK = {
    "schema": "hydrolog-network/1",
    "timestep_min": 10,
    "nodes": [
        {
            "id": "A",
            "type": "subcatchment",
            "times_min": [0, 10, 20, 30],
            "discharge_m3s": [1, 9, 4, 1],
        },
        {
            "id": "M",
            "type": "subcatchment",
            "watershed": WATERSHED,
            "runoff": {
                "model": "curve-number",
                "uh_model": "nash",
                "nash_estimation": "lutz",
            },
            "rainfall": {
                "kind": "design",
                "hyetograph_type": "block",
                "total_mm": 60,
                "duration_min": 60,
            },
        },
        {
            "id": "R",
            "type": "reach",
            "from": ["A"],
            "method": "muskingum-cunge",
            "length_km": 2,
            "slope_m_per_m": 0.002,
            "celerity_m_per_s": 1.5,
            "top_width_m": 10,
            "reference_discharge_m3s": 5,
            "initial_outflow_m3s": 1,
        },
        {
            "id": "D",
            "type": "reservoir",
            "from": ["R"],
            "storage_m3": [0, 6000, 20000],
            "outflow_m3s": [0, 5, 12],
        },
        {"id": "J", "type": "junction", "from": ["D", "M"]},
        {"id": "OUT", "type": "outlet", "from": ["J"]},
    ],
}
DAILY = {
    "schema": "hydrolog-series/1",
    "name": "Raba — Q",
    "variable": "Q",
    "unit": "m3/s",
    "step": "day",
    "dates": [f"2023-01-{day:02d}" for day in range(1, 32)],
    "values": [5.0 + day % 7 for day in range(1, 32)],
}


def renamed(document):
    """The document with every renamed field under its present name."""
    if isinstance(document, dict):
        return {NAMES.get(name, name): renamed(item) for name, item in document.items()}
    if isinstance(document, list):
        return [renamed(item) for item in document]
    return document


def route(document, tmp_path=None):
    if tmp_path is None:
        return TOOL.run_command("route network", {"network": document})
    path = tmp_path / "network.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    return TOOL.run_command("route network", {"network_file": str(path)})


def unknown(envelope):
    return [n.details["fields"] for n in envelope.notices if n.code == "unknown_field"]


def schema(name):
    text = (resources.files("hydrolog") / "schemas" / name).read_text("utf-8")
    return Draft202012Validator(json.loads(text))


class TestTheNetwork:
    def test_the_example_has_each_renamed_field_of_a_document(self):
        text = json.dumps(renamed(NETWORK))
        for field in ("initial_outflow", "outflow", "reference_discharge", "discharge"):
            assert f'"{field}_m3_per_s"' in text
        assert '"forest_percent"' in text and '"urban_percent"' in text
        assert "_m3s" not in text and "_pct" not in text

    def test_the_present_names_route_as_the_old_ones(self, tmp_path):
        old = route(NETWORK)

        for new in (route(renamed(NETWORK)), route(renamed(NETWORK), tmp_path)):
            assert new.to_dict()["result"] == old.to_dict()["result"]
            assert unknown(new) == []

    @pytest.mark.parametrize("empty", ["discharge_m3_per_s", "discharge_m3s", None])
    def test_two_names_with_one_value_or_a_null_are_one_field(self, empty):
        document = copy.deepcopy(NETWORK)
        node = document["nodes"][0]
        flows = node["discharge_m3s"]
        node["discharge_m3_per_s"] = list(flows)
        if empty is not None:
            node[empty] = None

        network = RoutingNetwork.from_document(document)

        read = network.node("A").hydrograph.discharge_m3s
        np.testing.assert_array_equal(read, np.asarray(flows, dtype=float))

    def test_two_names_with_different_values_are_refused(self, tmp_path):
        document = copy.deepcopy(NETWORK)
        document["nodes"][0]["discharge_m3_per_s"] = [2, 18, 8, 2]

        for refused in (
            lambda: RoutingNetwork.from_document(document),
            lambda: route(document, tmp_path),
        ):
            with pytest.raises((InvalidParameterError, InputDataError)) as caught:
                refused()
            details = caught.value.details
            assert details["reason"] == "names_disagree"
            assert (details["field"], details["former"]) == (
                "discharge_m3_per_s",
                "discharge_m3s",
            )

    @pytest.mark.parametrize("epoch", [2000.0, 2023, "1986-2005"])
    def test_the_epoch_of_the_heights_is_a_year_or_a_span_of_years(self, epoch):
        document = copy.deepcopy(NETWORK)
        area = next(
            node["watershed"] for node in document["nodes"] if "watershed" in node
        )
        area.update(vertical_crs="EPSG:9651", vertical_epoch=epoch)

        schema("hydrolog-network-1.schema.json").validate(
            {**document, "nodes": renamed(document["nodes"])}
        )
        written = RoutingNetwork.from_document(document).to_document()

        assert epoch in [
            node["watershed"]["vertical_epoch"]
            for node in written["nodes"]
            if "watershed" in node
        ]
        area["vertical_epoch"] = [2000]
        with pytest.raises(InvalidParameterError) as caught:
            RoutingNetwork.from_document(document)
        assert caught.value.details["reason"] == "wrong_type"

    def test_the_document_is_still_written_in_the_old_names(self):
        network = RoutingNetwork.from_document(renamed(NETWORK))

        written = network.to_document()

        assert written == RoutingNetwork.from_document(NETWORK).to_document()
        assert "discharge_m3s" in written["nodes"][0]

    @pytest.mark.parametrize("document", [NETWORK, renamed(NETWORK)])
    def test_the_schema_takes_both_forms(self, document):
        validator = schema("hydrolog-network-1.schema.json")
        validator.validate(document)

        broken = copy.deepcopy(document)
        del broken["nodes"][0]["times_min"]
        assert not validator.is_valid(broken)

    def test_the_schema_still_refuses_two_sources_of_a_subcatchment(self):
        document = copy.deepcopy(NETWORK)
        document["nodes"][1].update(times_min=[0, 10], discharge_m3_per_s=[1, 2])

        assert not schema("hydrolog-network-1.schema.json").is_valid(document)

    @pytest.mark.parametrize(
        ("node", "field", "value"),
        [
            (0, "discharge_m3_per_s", [1, -9, 4, 1]),
            (2, "initial_outflow_m3_per_s", -1),
            (2, "reference_discharge_m3_per_s", 0),
            (3, "outflow_m3_per_s", [0, 5, 4]),
        ],
    )
    def test_an_error_names_the_field_as_the_document_does(
        self, node, field, value, tmp_path
    ):
        document = renamed(NETWORK)
        document["nodes"][node][field] = value
        old = next(name for name, present in NAMES.items() if present == field)

        for refused in (
            lambda: RoutingNetwork.from_document(document),
            lambda: route(document, tmp_path),
        ):
            with pytest.raises((InvalidParameterError, InputDataError)) as caught:
                refused()
            details = caught.value.details
            assert field in (details.get("field"), details.get("option"))
            assert field in str(caught.value) and old not in str(caught.value)

    def test_unknown_fields_are_passed_over_and_named_once(self, tmp_path):
        document = copy.deepcopy(NETWORK)
        document["colour"] = "blue"
        document["nodes"][0]["lag_min"] = 5
        document["nodes"][1]["watershed"]["soil"] = "clay"
        document["nodes"][1]["rainfall"]["alpha"] = 2
        document["nodes"][1]["runoff"]["cn_table"] = "x"
        document["nodes"][5]["position"] = {"x": 1, "y": 0, "z": 3}
        fields = [
            "colour",
            "A.lag_min",
            "M.watershed.soil",
            "M.runoff.cn_table",
            "M.rainfall.alpha",
            "OUT.position.z",
        ]

        for envelope in (route(document), route(document, tmp_path)):
            assert [sorted(found) for found in unknown(envelope)] == [sorted(fields)]
            result = envelope.to_dict()["result"]
            assert result["outlet"] == "OUT"
        with pytest.warns(UnknownField) as caught:
            RoutingNetwork.from_document(document)
        assert [sorted(item.message.details["fields"]) for item in caught] == [
            sorted(fields)
        ]
        schema("hydrolog-network-1.schema.json").validate(document)


class TestTheTables:
    ROWS = "0,1\n10,9\n20,4\n30,1\n"

    @pytest.mark.parametrize("unit", ["", " [m3/s]"])
    @pytest.mark.parametrize("name", ["discharge_m3s", "discharge_m3_per_s"])
    def test_a_hydrograph_by_either_name_of_its_column(self, name, unit, tmp_path):
        path = tmp_path / "inflow.csv"
        path.write_text(f"time_min,{name}{unit}\n{self.ROWS}", encoding="utf-8")

        envelope = TOOL.run_command("route lag", {"lag_min": 10, "input_file": path})

        assert envelope.result.inflow_peak_m3s == 9.0
        assert "unit_assumed" not in [notice.code for notice in envelope.notices]

    @pytest.mark.parametrize("unit", ["", " [m3/s]"])
    @pytest.mark.parametrize("name", ["outflow_m3s", "outflow_m3_per_s"])
    def test_a_rating_file_by_either_name_of_its_column(self, name, unit, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text(f"storage_m3,{name}{unit}\n0,0\n6000,5\n20000,12\n", "utf-8")
        options = {"times_min": [0, 10, 20], "discharge_m3_per_s": [1, 9, 1]}

        envelope = TOOL.run_command(
            "route level-pool", {"rating_file": str(path), **options}
        )

        assert envelope.result.outflow_peak_m3s > 1.0

    @pytest.mark.parametrize(
        ("header", "read"),
        [
            ("storage_m3 [dam3],outflow_m3s,stage_m [cm]", (6000.0, 5.0, 2.0)),
            ("storage_m3 [hm³],outflow_m3s,stage_m", (6_000_000.0, 5.0, 200.0)),
            ("storage_m3 [m3],outflow_m3s [m3/s],stage_m [m]", (6.0, 5.0, 200.0)),
        ],
    )
    def test_the_units_of_a_rating_file_are_converted(self, header, read, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text(f"{header}\n0,0,0\n6,5,200\n", "utf-8")

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            rating = load_rating(rating_file=path)

        assert tuple(column[1] for column in rating) == read

    def test_a_text_that_is_no_unit_is_read_as_before_with_a_notice(self, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text(
            "storage_m3,outflow_m3s,stage_m [m n.p.m.]\n0,0,101\n6000,5,103\n", "utf-8"
        )
        options = {"times_min": [0, 10, 20], "discharge_m3_per_s": [1, 4, 1]}

        envelope = TOOL.run_command(
            "route level-pool", {"rating_file": str(path), **options}
        )

        (notice,) = [n for n in envelope.notices if n.code == "unit_not_read"]
        assert notice.details == {
            "path": str(path),
            "column": "stage_m [m n.p.m.]",
            "declared": "m n.p.m.",
            "unit": "m",
        }
        assert load_rating(rating_file=path)[2].tolist() == [101.0, 103.0]

    def test_a_unit_of_another_quantity_is_refused(self, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text("storage_m3 [m],outflow_m3s\n0,0\n6,5\n", "utf-8")

        with pytest.raises(InvalidParameterError) as caught:
            load_rating(rating_file=path)

        assert caught.value.details["reason"] == "unit_mismatch"

    @pytest.mark.parametrize("name", ["outflow_m3s", "outflow_m3_per_s"])
    def test_the_unit_of_the_outflow_is_heeded(self, name, tmp_path):
        path = tmp_path / "rating.csv"
        path.write_text(f"storage_m3,{name} [l/s]\n0,0\n6000,5000\n", "utf-8")

        assert load_rating(rating_file=path)[1].tolist() == [0.0, 5.0]

    def test_the_present_name_counts_where_both_stand(self, tmp_path):
        path = tmp_path / "inflow.csv"
        path.write_text(
            "time_min,discharge_m3s,discharge_m3_per_s [m3/s]\n0,1,2\n10,3,4\n", "utf-8"
        )

        assert load_hydrograph(input_file=path).discharge_m3_per_s.tolist() == [2, 4]


class TestTheWatershed:
    def test_the_shares_by_either_name(self):
        new = WatershedParameters.from_dict(renamed(WATERSHED))

        assert new == WatershedParameters.from_dict(WATERSHED)
        assert (new.forest_percent, new.urban_percent) == (40.0, 5.0)
        assert new.to_dict()["forest_pct"] == 40.0

    def test_the_system_of_the_heights_is_kept(self):
        fields = {"area_km2": 3.0, "elevation_max_m": 330.0, "elevation_min_m": 210.0}
        document = {**fields, "vertical_crs": "EPSG:9651"}

        assert WatershedParameters.from_dict(document).to_dict() == document


class TestTheSeries:
    FORMS = {
        "old": {"station": "149200190"},
        "present": {
            "provider": "IMGW",
            "station_code": "149200190",
            "dataset": "pl.imgw.hydro_daily",
            "interval": {"known": False},
        },
        "both": {"station": "149200190", "station_code": "149200190"},
    }

    @staticmethod
    def volume(tmp_path, document):
        path = tmp_path / "raba.json"
        path.write_text(json.dumps(document), encoding="utf-8")
        options = {"value_column": "Q", "date_column": "date"}
        return TOOL.run_command(
            "stats runoff-volume", {"input_file": str(path), **options}
        )

    @pytest.mark.parametrize("form", FORMS)
    def test_either_form_gives_the_same_result(self, form, tmp_path):
        document = {**DAILY, **self.FORMS[form]}

        result = self.volume(tmp_path, document)

        plain = self.volume(tmp_path, DAILY)
        assert result.to_dict()["result"] == plain.to_dict()["result"]
        assert result.notices == plain.notices
        schema("hydrolog-series-1.schema.json").validate(document)

    def test_an_unknown_field_is_named_but_in_a_hand_off(self, tmp_path):
        document = {**DAILY, "statoin": "149200190"}

        alone = self.volume(tmp_path, document)
        handed_off = self.volume(
            tmp_path, {"schema": "nogat-handoff/1", "payload": document}
        )

        assert unknown(alone) == [["statoin"]]
        # a program wrote a hand-off: its next version may add a field (DAT-6.1)
        assert unknown(handed_off) == []
        assert handed_off.to_dict()["result"] == alone.to_dict()["result"]


class TestTheResults:
    def test_the_schema_of_a_result_takes_both_forms(self):
        validator = schema("hydrolog-route-lag-1.schema.json")
        written = TOOL.run_command(
            "route lag",
            {
                "lag_min": 10,
                "times_min": [0, 10, 20],
                "discharge_m3_per_s": [1, 9, 1],
            },
        ).to_dict()["result"]

        assert "outflow_m3s" in written
        validator.validate(written)
        present = renamed(written)
        validator.validate(present)
        del present["outflow_peak_m3_per_s"]
        assert not validator.is_valid(present)

    def test_the_present_name_of_an_attribute_is_the_stored_one(self):
        hydrograph = Hydrograph([0, 10, 20], [1, 9, 1])

        with warnings.catch_warnings():
            warnings.simplefilter("error")
            assert hydrograph.discharge_m3_per_s is hydrograph.discharge_m3s
            assert hydrograph.peak_discharge_m3_per_s == 9.0
        assert isinstance(Hydrograph.discharge_m3_per_s, PresentName)
        assert "discharge_m3_per_s" not in hydrograph.to_dict()
