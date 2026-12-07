"""The one former name that Hydrolog still reads: a network's ``hietogram_type``.

Hydrolog 0.11.1 renamed every public name that held the Polish word ``hietogram``
(ADR-0077; Nogat ECO-101) and 0.12.0 removed the old names, all but the field
``hietogram_type`` of a design rainfall in ``hydrolog-network/1``: people keep their
network documents, so it is read as ``hyetograph_type`` with the notice ``deprecated``,
which names no version that removes it, and Hydrolog writes only the new name. The
GUI's old addresses are tested in ``tests/e2e``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from hydrolog import testing
from hydrolog.exceptions import InvalidParameterError
from hydrolog.precipitation import BlockHyetograph
from hydrolog.routing import DesignStorm, RoutingNetwork
from hydrolog.tool import TOOL

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "tests" / "fixtures" / "handoff_hydrograf.json"
"""A hand-off of Hydrograf 0.8.0: its network's rainfall names ``hietogram_type``."""

OLD_TYPE = "'hietogram_type' is deprecated: use 'hyetograph_type'"
DEPRECATED = {
    "level": "warning",
    "code": "deprecated",
    "message": "'hietogram_type' is deprecated: use 'hyetograph_type'.",
    "details": {
        "name": "hietogram_type",
        "replacement": "hyetograph_type",
        "removed_in": None,
    },
}
"""The notice of a network's ``hietogram_type``: it names no version."""


def _payload() -> dict[str, Any]:
    """The network of Hydrograf 0.8.0's hand-off, its rainfall named the old way."""
    document = json.loads(HANDOFF.read_text(encoding="utf-8"))["payload"]
    assert '"hietogram_type"' in json.dumps(document)
    return document


def _with_new_names(value: Any) -> Any:
    """``value`` with every ``hietogram_type`` key named ``hyetograph_type``."""
    if isinstance(value, dict):
        return {
            ("hyetograph_type" if key == "hietogram_type" else key): _with_new_names(
                item
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_with_new_names(item) for item in value]
    return value


def test_a_network_with_the_old_field_runs_as_with_the_new_one():
    new = TOOL.run_command("route network", {"network": _with_new_names(_payload())})

    old = TOOL.run_command("route network", {"network": _payload()}).to_dict()

    assert old["result"] == new.to_dict()["result"]
    assert old["notices"][0] == DEPRECATED
    assert old["notices"][1:] == new.to_dict()["notices"]


def test_a_network_that_names_two_shapes_is_refused():
    document = _payload()
    rainfall = document["nodes"][0]["rainfall"]
    rainfall["hyetograph_type"] = "block"

    with pytest.raises(InvalidParameterError) as caught:
        TOOL.run_command("route network", {"network": document})

    assert caught.value.details["reason"] == "conflict"
    assert caught.value.details["field"] == "rainfall.hietogram_type"
    rainfall["hyetograph_type"] = rainfall["hietogram_type"]
    assert TOOL.run_command("route network", {"network": document}).status == "ok"


def test_what_hydrolog_writes_names_only_hyetograph_type():
    with pytest.warns(DeprecationWarning, match=OLD_TYPE):
        read = RoutingNetwork.from_document(_payload())
    written = {
        "a design storm": DesignStorm(30.0, 60.0, BlockHyetograph()).to_document(),
        "hydrolog.testing": testing.design_storm(),
        "an example network": testing.example_network_document(),
        "a network read with the old name": read.to_document(),
    }

    for what, document in written.items():
        text = json.dumps(document)
        assert '"hyetograph_type"' in text, what
        assert "hietogram" not in text, what
