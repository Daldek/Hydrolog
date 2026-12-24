"""A network that names its shape ``hietogram_type`` is refused with the present name.

Hydrolog 0.11.1 renamed every public name that held the Polish word ``hietogram``
(ADR-0077) and read this field of ``hydrolog-network/1`` until the documents took the
names of Nogat's data model (ADR-0091).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from hydrolog import testing
from hydrolog.exceptions import InvalidParameterError
from hydrolog.precipitation import BlockHyetograph
from hydrolog.routing import DesignStorm
from hydrolog.tool import TOOL

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "tests" / "fixtures" / "handoff_hydrograf.json"
"""A hand-off of Hydrograf 0.8.0: its network's rainfall names ``hietogram_type``."""


def _payload() -> dict[str, Any]:
    return json.loads(HANDOFF.read_text(encoding="utf-8"))["payload"]


def test_the_refusal_names_the_present_field_and_renaming_it_is_enough():
    document = _payload()
    rainfall = document["nodes"][0]["rainfall"]

    with pytest.raises(InvalidParameterError) as caught:
        TOOL.run_command("route network", {"network": document})

    details = caught.value.details
    assert details["reason"] == "former_name"
    assert details["field"] == "rainfall.hietogram_type"
    assert details["replacement"] == "hyetograph_type"
    assert "'hyetograph_type'" in str(caught.value)

    rainfall["hyetograph_type"] = rainfall.pop("hietogram_type")
    assert TOOL.run_command("route network", {"network": document}).status == "ok"


def test_what_hydrolog_writes_names_only_hyetograph_type():
    written = {
        "a design storm": DesignStorm(30.0, 60.0, BlockHyetograph()).to_document(),
        "hydrolog.testing": testing.design_storm(),
        "an example network": testing.example_network_document(),
    }

    for what, document in written.items():
        text = json.dumps(document)
        assert '"hyetograph_type"' in text, what
        assert "hietogram" not in text, what
