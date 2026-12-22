"""Contract tests of the public Python API (AGI-7.1, AGI-7.3) and its kept paths.

``hydrolog.__all__`` is the public API: the error classes, the registry, the
functions of AGI-2.1 on Hydrolog's tool (:data:`hydrolog.tool.TOOL`) and the library
(tested at work in ``test_library_api.py``); importing the
package loads no numerical library and no catalog, and a consumer of the functions
type-checks under ``mypy --strict``. Hydrograf and Hydraulik import Hydrolog's modules
by their names, which Hydrolog 0.13.0 keeps: every module
they import and every name they take from it is tested below, as they import it.
"""

from __future__ import annotations

import importlib
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import Any

import pytest
import szkarpawa
import szkarpawa.nogat_formulas

import hydrolog
from hydrolog.exceptions import InvalidParameterError

CONSUMER = """
import hydrolog

result = hydrolog.run_command('cn lookup', hsg='B', land_cover='forest').to_dict()
plan = hydrolog.check_command('report generate', output='r.md').to_dict()
options = hydrolog.validate_command('cn lookup', hsg='B', land_cover='forest')
listing = hydrolog.list_commands().to_json()
schema = hydrolog.command_schema('tc kirpich').to_dict()
page = hydrolog.list_commands(limit=3).to_dict()
line = hydrolog.format_command('cn lookup', {'hsg': 'B'}, run={'json': True})
call = hydrolog.parse_command(line)
reveal_type(result)
reveal_type(options)
reveal_type(listing)
reveal_type(schema)
reveal_type(line)
reveal_type(call.options)
"""

KEPT_PATHS: dict[str, tuple[str, ...]] = {
    "hydrolog": (
        "HydrologError",
        "InvalidParameterError",
        "__version__",
        "run_command",
        "testing",
    ),
    "hydrolog.exceptions": ("HydrologError", "InvalidParameterError"),
    "hydrolog.operations": (
        "hydrograph_generate",
        "route_network",
        "route_schematic",
        "uh_nash",
    ),
    "hydrolog.nogat_formulas": ("FormulaSpec",),
    "hydrolog.catalog": ("NOTICES",),
    "hydrolog.runoff": (
        "AMC",
        "HydrographGenerator",
        "HydrologicCondition",
        "LandCover",
        "NashIUH",
        "SCSCN",
        "SCSUnitHydrograph",
        "calculate_weighted_cn",
        "cn_lookup",
        "convolution",
        "get_cn",
        "nash_iuh",
        "scs_cn",
        "snyder_uh",
        "unit_hydrograph",
    ),
    "hydrolog.runoff.cn_lookup": ("TR55_CN",),
    "hydrolog.runoff.convolution": ("CONVOLUTION",),
    "hydrolog.runoff.nash_iuh": ("LUTZ", "NASH_IUH", "URBAN"),
    "hydrolog.runoff.scs_cn": ("AMC_CONVERSION", "RETENTION", "RUNOFF"),
    "hydrolog.runoff.snyder_uh": ("SNYDER", "SNYDER_SHAPE"),
    "hydrolog.runoff.unit_hydrograph": ("SCS",),
    "hydrolog.morphometry": ("WatershedParameters", "equal_area_slope"),
    "hydrolog.morphometry.profile": ("EQUAL_AREA_SLOPE",),
    "hydrolog.precipitation": (
        "BetaHyetograph",
        "BlockHyetograph",
        "EulerIIHyetograph",
        "Hyetograph",
        "HyetographResult",
        "Station",
        "TriangularHyetograph",
        "hyetograph",
        "interpolation",
        "inverse_distance_weighting",
        "thiessen_polygons",
    ),
    "hydrolog.precipitation.hyetograph": ("BETA", "BLOCK", "EULER_II"),
    "hydrolog.precipitation.interpolation": ("IDW", "THIESSEN"),
    "hydrolog.routing.document": ("read_network",),
    "hydrolog.time": ("concentration",),
    "hydrolog.time.concentration": (
        "FAA",
        "GIANDOTTI",
        "KERBY",
        "KERBY_KIRPICH",
        "KIRPICH",
        "NRCS",
    ),
    "hydrolog.testing": (
        "build_network_fixture",
        "hyetograph_envelope",
        "network_document",
        "network_tables",
        "outlet",
        "reach",
        "subcatchment",
        "write_hyetograph_envelope",
        "write_network_tables",
    ),
}
"""The modules Hydrograf and Hydraulik import and the names they take from each
(``from <module> import <name>``; the specs of the formulas their results record)."""

FORMULA_SPECS = (
    ("hydrolog.runoff.cn_lookup", "TR55_CN"),
    ("hydrolog.runoff.convolution", "CONVOLUTION"),
    ("hydrolog.runoff.nash_iuh", "LUTZ"),
    ("hydrolog.runoff.nash_iuh", "NASH_IUH"),
    ("hydrolog.runoff.nash_iuh", "URBAN"),
    ("hydrolog.runoff.scs_cn", "AMC_CONVERSION"),
    ("hydrolog.runoff.scs_cn", "RETENTION"),
    ("hydrolog.runoff.scs_cn", "RUNOFF"),
    ("hydrolog.runoff.snyder_uh", "SNYDER"),
    ("hydrolog.runoff.snyder_uh", "SNYDER_SHAPE"),
    ("hydrolog.runoff.unit_hydrograph", "SCS"),
    ("hydrolog.morphometry.profile", "EQUAL_AREA_SLOPE"),
    ("hydrolog.precipitation.hyetograph", "BETA"),
    ("hydrolog.precipitation.hyetograph", "BLOCK"),
    ("hydrolog.precipitation.hyetograph", "EULER_II"),
    ("hydrolog.precipitation.interpolation", "IDW"),
    ("hydrolog.precipitation.interpolation", "THIESSEN"),
    ("hydrolog.time.concentration", "FAA"),
    ("hydrolog.time.concentration", "GIANDOTTI"),
    ("hydrolog.time.concentration", "KERBY"),
    ("hydrolog.time.concentration", "KERBY_KIRPICH"),
    ("hydrolog.time.concentration", "KIRPICH"),
    ("hydrolog.time.concentration", "NRCS"),
)
"""The specs whose ``name`` and ``formula_version`` Hydrograf's results record."""


def _imported(module: str, name: str) -> Any:
    """What ``from <module> import <name>`` gives: an attribute or a submodule."""
    found = importlib.import_module(module)
    try:
        return getattr(found, name)
    except AttributeError:
        return importlib.import_module(f"{module}.{name}")


class TestAll:
    """``hydrolog.__all__`` is the public API."""

    @pytest.mark.parametrize("name", hydrolog.__all__)
    def test_every_name_is_importable(self, name):
        module = importlib.import_module("hydrolog")
        assert getattr(module, name) is not None

    def test_the_five_functions_of_the_interface_are_exported(self):
        assert {
            "list_commands",
            "command_schema",
            "validate_command",
            "check_command",
            "run_command",
        } <= set(hydrolog.__all__)

    def test_the_error_classes_and_the_registry_are_exported(self):
        assert issubclass(hydrolog.InvalidParameterError, hydrolog.HydrologError)
        assert "validation_error" in hydrolog.ERROR_CODES

    def test_there_are_no_duplicates(self):
        assert len(set(hydrolog.__all__)) == len(hydrolog.__all__)


class TestKeptPaths:
    """The modules and names Hydrograf and Hydraulik import stay where they were."""

    @pytest.mark.parametrize(
        ("module", "names"),
        [
            pytest.param(module, names, id=module)
            for module, names in KEPT_PATHS.items()
        ],
    )
    def test_every_name_a_consumer_takes_is_importable(self, module, names):
        missing = []
        for name in names:
            try:
                _imported(module, name)
            except ImportError:
                missing.append(name)
        assert missing == []

    def test_the_errors_are_the_frameworks_under_hydrologs_names(self):
        assert hydrolog.HydrologError is szkarpawa.SzkarpawaError
        assert hydrolog.InvalidParameterError is szkarpawa.InvalidParameterError
        assert issubclass(hydrolog.InvalidParameterError, hydrolog.HydrologError)
        assert issubclass(hydrolog.InvalidParameterError, ValueError)

    def test_nogat_formulas_are_the_frameworks_objects(self):
        import hydrolog.nogat_formulas as own

        shared = szkarpawa.nogat_formulas.__all__
        assert "FormulaSpec" in shared
        for name in shared:
            assert getattr(own, name) is getattr(szkarpawa.nogat_formulas, name), name

    @pytest.mark.parametrize(
        ("module", "name"),
        [pytest.param(*spec, id=".".join(spec)) for spec in FORMULA_SPECS],
    )
    def test_a_recorded_spec_has_its_name_and_version(self, module, name):
        from hydrolog.nogat_formulas import FormulaSpec

        spec = _imported(module, name)
        assert isinstance(spec, FormulaSpec)
        assert isinstance(spec.name, str) and spec.name
        assert isinstance(spec.formula_version, int) and spec.formula_version >= 1

    def test_the_notices_give_the_level_of_a_code(self):
        from hydrolog.catalog import NOTICES

        assert NOTICES["outside_applicability"].level == "warning"
        assert all(NOTICES[code].level in ("info", "warning") for code in NOTICES)


class TestImport:
    """Importing the package is cheap: no numerical library, no file, no network."""

    HEAVY = ("numpy", "scipy", "rasterio", "matplotlib")

    def test_import_hydrolog_loads_no_numerical_library(self):
        code = textwrap.dedent(
            f"""
            import sys
            import hydrolog
            loaded = [m for m in {self.HEAVY!r} if m in sys.modules]
            assert not loaded, loaded
            """
        )
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr

    def test_calling_a_function_loads_the_catalog_lazily(self):
        code = textwrap.dedent(
            """
            import sys
            import hydrolog
            assert "hydrolog.catalog" not in sys.modules
            hydrolog.list_commands()
            assert "hydrolog.catalog" in sys.modules
            """
        )
        done = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False
        )
        assert done.returncode == 0, done.stderr


class TestTypes:
    """A consumer that calls the functions of the API type-checks under ``--strict``."""

    def test_consumer_snippet_passes_mypy_strict(self, tmp_path):
        from mypy import api

        snippet = tmp_path / "consumer.py"
        snippet.write_text(textwrap.dedent(CONSUMER), encoding="utf-8")
        stdout, stderr, status = api.run(
            [
                "--strict",
                "--no-incremental",
                "--cache-dir",
                str(tmp_path / "mypy-cache"),
                "--config-file",
                "",
                str(snippet),
            ]
        )
        errors = [line for line in stdout.splitlines() if ": error:" in line]
        assert errors == [], stdout + stderr
        revealed = [line for line in stdout.splitlines() if "Revealed type" in line]
        assert [line.split('"')[1] for line in revealed] == [
            "dict[str, Any]",
            "dict[str, Any]",
            "str",
            "dict[str, Any]",
            "str",
            "dict[str, Any]",
        ]
        assert status == 0

    def test_a_wrong_call_is_rejected_by_mypy(self, tmp_path):
        """The check is real: misuse of the API is a type error."""
        from mypy import api

        snippet = tmp_path / "wrong.py"
        snippet.write_text(
            "import hydrolog\n"
            "hydrolog.command_schema(3)\n"
            "hydrolog.list_commands(limit='x')\n",
            encoding="utf-8",
        )
        stdout, _, status = api.run(
            [
                "--strict",
                "--no-incremental",
                "--cache-dir",
                str(tmp_path / "mypy-cache"),
                "--config-file",
                "",
                str(snippet),
            ]
        )
        assert status == 1
        assert stdout.count("error:") == 2


class TestBehaviour:
    """The functions at work on Hydrolog's catalog."""

    def test_run_command_takes_the_options_as_keywords(self):
        document = hydrolog.run_command("cn lookup", hsg="B", land_cover="forest")
        assert document.to_dict()["result"]["cn"] == 60

    def test_validate_command_applies_the_defaults_and_does_not_run(self):
        assert hydrolog.validate_command("commands list") == {"limit": 100}

    def test_validate_command_refuses_an_unknown_option(self):
        with pytest.raises(InvalidParameterError) as caught:
            hydrolog.validate_command("cn lookup", hsg="B", nonsense=1)
        assert caught.value.details["reason"] == "unknown_option"

    def test_list_commands_and_command_schema_return_documents(self):
        listing = hydrolog.list_commands(limit=2)
        assert listing.to_dict()["page"]["total"] == len(
            hydrolog.list_commands().to_dict()["commands"]
        )
        schema = hydrolog.command_schema("tc kirpich").to_dict()
        assert schema["commands"][0]["name"] == "tc kirpich"

    def test_check_command_of_a_writing_command_returns_the_plan(self, tmp_path):
        target = tmp_path / "guide.md"
        plan = hydrolog.check_command(
            "commands guide", format="llms", output=str(target)
        ).to_dict()
        assert plan["check"] is True
        assert plan["result"]["targets"][0]["action"] == "write"
        assert not Path(target).exists()

    def test_check_command_of_a_read_only_command_is_a_validation_error(self):
        with pytest.raises(InvalidParameterError) as caught:
            hydrolog.check_command("cn lookup", hsg="B", land_cover="forest")
        assert caught.value.code == "validation_error"
        assert caught.value.details["reason"] == "no_check"

    def test_a_line_is_written_and_read_back_as_its_call(self):
        options = {"hsg": "B", "land_cover": "forest"}
        line = hydrolog.format_command("cn lookup", options, run={"json": True})
        assert line == "hydrolog cn lookup --hsg B --land-cover forest --json"
        call = hydrolog.parse_command(line)
        assert (call.command, call.options, call.run) == (
            "cn lookup",
            options,
            {"json": True},
        )
