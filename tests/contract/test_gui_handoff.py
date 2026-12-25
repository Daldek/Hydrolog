"""The hand-off envelope ``nogat-handoff/1`` the GUI writes and reads.

``handoff-1`` is Nogat's schema, which Szkarpawa ships unchanged
(:mod:`szkarpawa.schemas`); Hydrolog never defines the envelope. Its examples
validate, and so do their payloads against ``hydrolog-network/1``, which the envelope
leaves to its owner. The first, the complete form, gives the result it
records, and its one subcatchment computes as ``hydrograph generate`` computes the
options it maps to: the equivalence by which Hydrogram zlewni writes and reads a
hand-off. The second, a network of Hydrograf with the origin of each node
(``node_provenance``), names only nodes of its
payload, and its payload lacks only the section of its reach, which Hydrograf leaves to
the person in Sieć (Manning's n and the bottom width).
"""

import json
import math
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from szkarpawa import read_field
from szkarpawa.schemas import load

from hydrolog.exceptions import InvalidParameterError
from hydrolog.tool import TOOL

ROOT = Path(__file__).resolve().parents[2]
NETWORK = ROOT / "src" / "hydrolog" / "schemas" / "hydrolog-network-1.schema.json"
SCHEMA: dict[str, Any] = load("handoff-1")
EXAMPLES: list[dict[str, Any]] = SCHEMA["examples"]
# The options of `hydrograph generate` a subcatchment's `runoff` and `rainfall` hold.
NOT_OPTIONS = {"model", "kind"}
# A network written before Hydrolog 0.11.1 names the shape `hietogram_type`, which the
# GUI reads as the option `hyetograph_type` (`web/src/handoff/mapping.js`, ADR-0077).
FORMER_OPTIONS = {"hietogram_type": "hyetograph_type"}


def _errors(schema: dict[str, Any], document: Any) -> list[str]:
    return [
        error.message for error in Draft202012Validator(schema).iter_errors(document)
    ]


def _outlet(payload: dict[str, Any]) -> dict[str, Any]:
    result = TOOL.run_command("route network", {"network": payload}).to_dict()["result"]
    found: dict[str, Any] = next(
        node for node in result["nodes"] if node["id"] == result["outlet"]
    )
    return found


@pytest.mark.parametrize("index", range(len(EXAMPLES)))
def test_the_example_and_its_payload_validate(index: int) -> None:
    example = EXAMPLES[index]
    network = json.loads(NETWORK.read_text(encoding="utf-8"))

    assert _errors(SCHEMA, example) == []
    assert example["payload"]["schema"] == "hydrolog-network/1"
    assert _errors(network, example["payload"]) == []


@pytest.mark.parametrize(
    "index", [index for index, example in enumerate(EXAMPLES) if "result" in example]
)
def test_the_payload_gives_the_recorded_result(index: int) -> None:
    example = EXAMPLES[index]
    outlet = _outlet(example["payload"])

    peak = read_field(example["result"], "peak_discharge_m3_per_s", project="Hydrolog")
    assert math.isclose(outlet["peak_m3_per_s"], peak, abs_tol=5e-5)
    assert outlet["time_to_peak_min"] == example["result"]["time_to_peak_min"]
    assert math.isclose(
        outlet["volume_m3"], example["result"]["total_volume_m3"], abs_tol=0.05
    )


def test_the_payload_without_the_flow_path_is_refused() -> None:
    payload = json.loads(json.dumps(EXAMPLES[0]["payload"]))
    node = next(node for node in payload["nodes"] if node["type"] == "subcatchment")
    del node["watershed"]["flow_path_length_km"]
    del node["watershed"]["flow_path_slope_m_per_m"]

    with pytest.raises(InvalidParameterError) as caught:
        _outlet(payload)

    assert caught.value.details["reason"] == "missing_field"
    assert caught.value.details["missing"] == [
        "flow_path_length_km",
        "flow_path_slope_m_per_m",
    ]


def test_one_subcatchment_computes_as_hydrograph_generate() -> None:
    payload = EXAMPLES[0]["payload"]
    node = next(node for node in payload["nodes"] if node["type"] == "subcatchment")
    options: dict[str, Any] = {"watershed": node["watershed"]}
    for part in (node["runoff"], node.get("rainfall", payload.get("rainfall", {}))):
        options.update(
            {
                FORMER_OPTIONS.get(key, key): value
                for key, value in part.items()
                if key not in NOT_OPTIONS
            }
        )
    if "timestep_min" in payload:
        options["timestep_min"] = payload["timestep_min"]
    generated = TOOL.run_command("hydrograph generate", options).to_dict()["result"]
    outlet = _outlet(payload)

    assert math.isclose(
        generated["peak_discharge_m3_per_s"], outlet["peak_m3_per_s"], rel_tol=1e-9
    )
    assert generated["time_to_peak_min"] == outlet["time_to_peak_min"]
    assert math.isclose(generated["total_volume_m3"], outlet["volume_m3"], rel_tol=1e-9)


def test_the_network_example_names_its_nodes_and_lacks_a_section() -> None:
    example = next(item for item in EXAMPLES if "node_provenance" in item)
    payload = json.loads(json.dumps(example["payload"]))
    ids = {node["id"] for node in payload["nodes"]}

    assert set(example["node_provenance"]) <= ids
    with pytest.raises(InvalidParameterError) as caught:
        _outlet(payload)
    assert caught.value.details["node_id"] == "R1"
    assert caught.value.details["missing"] == ["manning_n", "bottom_width_m"]
    reach = next(node for node in payload["nodes"] if node["id"] == "R1")
    reach.update(manning_n=0.035, bottom_width_m=8.0)
    assert _outlet(payload)["peak_m3_per_s"] > 0
