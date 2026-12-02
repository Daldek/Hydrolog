"""The public names that Hydrolog 0.11.1 renamed, and their deprecated aliases.

Hydrolog 0.11.1 renamed every public name that held the Polish word ``hietogram``
(ADR-0077; Nogat's plan 2026-12-02-english-identifiers, Test 15). Through the 0.11.x
line each old name answers as its new one: the catalog with the notice ``deprecated``,
Python with a ``DeprecationWarning``; Hydrolog 0.12.0 removes them. A network
document's ``hietogram_type`` is read with a notice that names no version, since people
keep their files. The MCP tools are tested in ``tests/integration/test_mcp.py``, the
routes in ``tests/integration/server/test_server.py`` and the GUI's address in
``tests/e2e``.
"""

from __future__ import annotations

import importlib
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

import hydrolog
from hydrolog import operations, testing
from hydrolog._deprecation import REMOVED_IN, RENAMED_ATTRIBUTES, RENAMED_MODULES
from hydrolog._serialization import to_jsonable
from hydrolog.catalog import get_command, run_command
from hydrolog.cli.main import main
from hydrolog.exceptions import InvalidParameterError
from hydrolog.precipitation import BlockHyetograph
from hydrolog.reports import HydrologyReportGenerator, ReportConfig
from hydrolog.routing import DesignStorm, RoutingNetwork

ROOT = Path(__file__).resolve().parents[2]
HANDOFF = ROOT / "tests" / "fixtures" / "handoff_hydrograf.json"
"""A hand-off of Hydrograf 0.8.0: its network's rainfall names ``hietogram_type``."""

STORM: dict[str, Any] = {"total_mm": 30.0, "duration_min": 60.0, "timestep_min": 10.0}
OLD_TYPE = "'hietogram_type' is deprecated: use 'hyetograph_type'"
TYPE_COMMANDS = ("precip hyetograph", "hydrograph generate", "report generate")


def _inline_example(command: str) -> dict[str, Any]:
    """The first example of ``command`` with a shape that reads and writes no file."""
    return next(
        dict(example)
        for example in get_command(command).examples
        if "hyetograph_type" in example
        and not any(key == "output" or key.endswith("_file") for key in example)
    )


def _renamed(options: dict[str, Any]) -> dict[str, Any]:
    """``options`` with ``hyetograph_type`` given under its old name."""
    renamed = dict(options)
    renamed["hietogram_type"] = renamed.pop("hyetograph_type")
    return renamed


def _deprecated(name: str, replacement: str, removed_in: str | None) -> dict[str, Any]:
    """The notice ``deprecated`` of an envelope."""
    tail = "." if removed_in is None else f"; Hydrolog {removed_in} removes it."
    return {
        "level": "warning",
        "code": "deprecated",
        "message": f"{name!r} is deprecated: use {replacement!r}{tail}",
        "details": {"name": name, "replacement": replacement, "removed_in": removed_in},
    }


# --- the catalog: commands, options, result -------------------------------------------


def test_precip_hyetograph_carries_the_old_field_right_after_the_new_one():
    envelope = run_command(
        "precip hyetograph", {"hyetograph_type": "beta", **STORM}
    ).to_dict()

    result = envelope["result"]
    keys = list(result)
    assert result["schema"] == "hydrolog-precip-hyetograph/1"
    assert keys[keys.index("hyetograph_type") + 1] == "hietogram_type"
    assert result["hietogram_type"] == result["hyetograph_type"] == "beta"
    assert envelope["notices"] == []


@pytest.mark.parametrize(
    ("name", "replacement"),
    [
        ("precip hietogram", "precip hyetograph"),
        ("hydrolog_precip_hietogram", "hydrolog_precip_hyetograph"),
    ],
)
def test_the_old_command_answers_as_the_new_one_with_the_notice(name, replacement):
    options = {"hyetograph_type": "euler_ii", **_inline_example("precip hyetograph")}
    new = run_command("precip hyetograph", options).to_dict()

    old = run_command(name, options).to_dict()

    assert old["command"] == "precip hyetograph"
    assert old["result"] == new["result"]
    assert old["notices"] == [
        _deprecated(name, replacement, REMOVED_IN),
        *new["notices"],
    ]


@pytest.mark.parametrize("command", TYPE_COMMANDS)
def test_hietogram_type_answers_as_hyetograph_type_with_the_notice(command):
    options = _inline_example(command)
    new = run_command(command, options).to_dict()

    old = run_command(command, _renamed(options)).to_dict()

    assert old["result"] == new["result"]
    assert old["notices"] == [
        _deprecated("hietogram_type", "hyetograph_type", REMOVED_IN),
        *new["notices"],
    ]


@pytest.mark.parametrize("command", TYPE_COMMANDS)
def test_both_type_options_must_name_the_same_shape(command):
    options = _inline_example(command)
    other = "block" if options["hyetograph_type"] != "block" else "beta"

    with pytest.raises(InvalidParameterError) as caught:
        run_command(command, {**options, "hietogram_type": other})

    assert caught.value.code == "validation_error"
    assert caught.value.details == {
        "option": "hietogram_type",
        "reason": "conflict",
        "replacement": "hyetograph_type",
    }
    same = run_command(
        command, {**options, "hietogram_type": options["hyetograph_type"]}
    )
    assert same.notices[0].code == "deprecated"


def test_the_command_line_takes_the_old_names_and_lists_only_the_new(capsys):
    shape = ["--total-mm", "30", "--duration-min", "60", "--timestep-min", "10"]
    assert (
        main(["--json", "precip", "hyetograph", "--hyetograph-type", "beta", *shape])
        == 0
    )
    new = json.loads(capsys.readouterr().out)

    code = main(["--json", "precip", "hietogram", "--hietogram-type", "beta", *shape])
    captured = capsys.readouterr()

    assert (code, captured.err) == (0, "")
    old = json.loads(captured.out)
    assert old["result"] == new["result"]
    assert old["notices"] == [
        _deprecated("precip hietogram", "precip hyetograph", REMOVED_IN),
        _deprecated("hietogram_type", "hyetograph_type", REMOVED_IN),
    ]
    listed = [entry["name"] for entry in hydrolog.list_commands().data["commands"]]
    assert "precip hyetograph" in listed
    assert not [name for name in listed if "hietogram" in name]
    (schema,) = hydrolog.command_schema("precip hyetograph").data["commands"]
    assert not [option for option in schema["options"] if "hiet" in option["name"]]


# --- the network document -----------------------------------------------------------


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
    new = run_command("route network", {"network": _with_new_names(_payload())})

    old = run_command("route network", {"network": _payload()}).to_dict()

    assert old["result"] == new.to_dict()["result"]
    assert old["notices"][0] == _deprecated("hietogram_type", "hyetograph_type", None)
    assert old["notices"][1:] == new.to_dict()["notices"]


def test_a_network_that_names_two_shapes_is_refused():
    document = _payload()
    rainfall = document["nodes"][0]["rainfall"]
    rainfall["hyetograph_type"] = "block"

    with pytest.raises(InvalidParameterError) as caught:
        run_command("route network", {"network": document})

    assert caught.value.details["reason"] == "conflict"
    assert caught.value.details["field"] == "rainfall.hietogram_type"
    rainfall["hyetograph_type"] = rainfall["hietogram_type"]
    assert run_command("route network", {"network": document}).status == "ok"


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


# --- Python: modules, names, keywords and attributes --------------------------------


@pytest.mark.parametrize(
    ("module", "old", "new"),
    [
        (module, old, new)
        for module, names in RENAMED_ATTRIBUTES.items()
        for old, new in names.items()
    ],
)
def test_an_old_name_resolves_to_the_new_object_with_a_warning(module, old, new):
    imported = importlib.import_module(module)

    with pytest.warns(DeprecationWarning, match=rf"'{module}\.{old}' is deprecated"):
        found = getattr(imported, old)

    assert found is getattr(imported, new)


@pytest.mark.parametrize(("old", "new"), RENAMED_MODULES.items())
def test_an_old_module_imports_as_the_new_one_with_a_warning(old, new, monkeypatch):
    monkeypatch.delitem(sys.modules, old, raising=False)
    current = importlib.import_module(new)

    with pytest.warns(DeprecationWarning, match=rf"'{old}' is deprecated: use '{new}'"):
        module = importlib.import_module(old)

    names = [name for name in vars(current) if not name.startswith("_")]
    assert names
    assert all(getattr(module, name) is getattr(current, name) for name in names)
    with pytest.raises(AttributeError):
        module.__path__  # noqa: B018  # an old module is no package


def _report(**shape: Any) -> str:
    """The report of the hydrograph of a block storm, given ``shape`` (its keyword)."""
    run = operations.compute_hydrograph(
        area_km2=10.0, cn=75, tc_min=30.0, hyetograph_type="block", **STORM
    )
    generator = HydrologyReportGenerator(ReportConfig(include_tables=False))
    return generator.generate(run.result, area_km2=10.0, **shape)


def _plot(**shape: Any) -> list[Any]:
    """The bar heights of the rainfall-runoff figure, given ``shape`` (its keyword)."""
    pytest.importorskip("matplotlib")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle

    from hydrolog.visualization import plot_rainfall_runoff

    run = operations.compute_hydrograph(
        area_km2=10.0, cn=75, tc_min=30.0, hyetograph_type="block", **STORM
    )
    figure = plot_rainfall_runoff(hydrograph=run.result.hydrograph, **shape)
    bars = figure.axes[0].patches
    heights = [bar.get_height() for bar in bars if isinstance(bar, Rectangle)]
    assert len(heights) == len(bars)
    plt.close(figure)
    return heights


def _hyetograph() -> Any:
    return BlockHyetograph().generate(**STORM)


KEYWORDS: dict[str, tuple[Callable[..., Any], str, Callable[[], Any]]] = {
    "operations.precip_hyetograph": (
        lambda **kind: operations.precip_hyetograph(**STORM, **kind).result,
        "hyetograph_type",
        lambda: "block",
    ),
    "operations.compute_hydrograph": (
        lambda **kind: operations.compute_hydrograph(
            area_km2=10.0, cn=75, tc_min=30.0, **STORM, **kind
        ).result.hydrograph.discharge_m3s.tolist(),
        "hyetograph_type",
        lambda: "block",
    ),
    "operations.hydrograph_generate": (
        lambda **kind: (
            operations.hydrograph_generate(
                area_km2=10.0, cn=75, tc_min=30.0, **STORM, **kind
            ).result
        ),
        "hyetograph_type",
        lambda: "block",
    ),
    "operations.report_generate": (
        lambda **kind: (
            operations.report_generate(
                area_km2=10.0, cn=75, tc_min=30.0, **STORM, **kind
            ).result
        ),
        "hyetograph_type",
        lambda: "block",
    ),
    "testing.design_storm": (testing.design_storm, "hyetograph_type", lambda: "block"),
    "testing.hyetograph_envelope": (
        testing.hyetograph_envelope,
        "hyetograph_type",
        lambda: "block",
    ),
    "DesignStorm": (
        lambda **shape: DesignStorm(30.0, 60.0, **shape).to_document(),
        "hyetograph",
        BlockHyetograph,
    ),
    "HydrologyReportGenerator.generate": (_report, "hyetograph", _hyetograph),
    "plot_rainfall_runoff": (_plot, "hyetograph", _hyetograph),
    "ReportConfig": (
        lambda **kind: ReportConfig(**kind).hyetograph_type,
        "hyetograph_type",
        lambda: "block",
    ),
}


@pytest.mark.parametrize("name", KEYWORDS)
def test_an_old_keyword_gives_what_the_new_one_gives_with_a_warning(name):
    call, new, value = KEYWORDS[name]
    old = "hietogram" + new.removeprefix("hyetograph")

    with pytest.warns(DeprecationWarning, match=f"'{old}' is deprecated: use '{new}'"):
        given_old = call(**{old: value()})

    assert to_jsonable(given_old) == to_jsonable(call(**{new: value()}))


def test_an_old_keyword_beside_another_new_value_is_refused():
    with pytest.raises(InvalidParameterError) as caught:
        operations.precip_hyetograph(
            hietogram_type="block", hyetograph_type="beta", **STORM
        )

    assert caught.value.details == {
        "option": "hietogram_type",
        "reason": "conflict",
        "replacement": "hyetograph_type",
    }


def test_the_old_keyword_of_a_written_envelope_gives_the_same_file(tmp_path):
    new = testing.write_hyetograph_envelope(
        tmp_path / "new.json", hyetograph_type="block"
    )

    with pytest.warns(DeprecationWarning, match=OLD_TYPE):
        old = testing.write_hyetograph_envelope(
            tmp_path / "old.json", hietogram_type="block"
        )

    assert old.read_bytes() == new.read_bytes()


def test_an_old_attribute_reads_the_new_one_with_a_warning():
    run = operations.compute_hydrograph(
        area_km2=10.0, cn=75, tc_min=30.0, hyetograph_type="beta", **STORM
    )
    precip = operations.precip_hyetograph(hyetograph_type="beta", **STORM).result
    storm = DesignStorm(30.0, 60.0, BlockHyetograph())
    attributes = {
        ("HydrographRun", "hietogram", "hyetograph"): run,
        ("HydrographRun", "hietogram_type", "hyetograph_type"): run,
        ("HydrographGenerateResult", "hietogram_type", "hyetograph_type"): (
            operations.hydrograph_generate(
                area_km2=10.0, cn=75, tc_min=30.0, hyetograph_type="beta", **STORM
            ).result
        ),
        ("PrecipHyetographResult", "hietogram_type", "hyetograph_type"): precip,
        ("ReportConfig", "hietogram_type", "hyetograph_type"): ReportConfig(),
        ("DesignStorm", "hietogram", "shape"): storm,
    }

    for (owner, old, new), instance in attributes.items():
        with pytest.warns(DeprecationWarning, match=rf"'{owner}\.{old}' is deprecated"):
            value = getattr(instance, old)
        assert value is getattr(instance, new), (owner, old)


def test_the_new_names_import_without_a_deprecation_warning():
    code = (
        "import warnings; warnings.simplefilter('error', DeprecationWarning)\n"
        "import hydrolog.operations, hydrolog.routing, hydrolog.testing\n"
        "import hydrolog.precipitation.hyetograph, hydrolog.reports.sections\n"
        "import hydrolog.visualization, hydrolog.catalog, hydrolog.cli.main\n"
    )
    finished = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=False
    )

    assert finished.returncode == 0, finished.stderr
