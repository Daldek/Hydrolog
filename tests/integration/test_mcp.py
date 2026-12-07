"""Hydrolog's MCP server (AGI section 5): its tools, texts and routing commands.

The SDK client talks to Hydrolog's server in memory
(``Client(create_server(TOOL, ...))``); the classes at the end start it as a real
process on stdio through both console scripts, ``hydrolog-mcp`` and ``hydrolog mcp``.
Everything runs Hydrolog's real catalog and operations: ``gui serve`` is no tool, the
confidence levels take one level or distinct ones, the instructions say where the
inputs come from, the discovery tools of the whole catalog fit their budgets, the
routing tools compute, plan and write, and the server starts and lists its tools
without a numerical library. The server itself (names, annotations, schemas, modes,
errors, paths, writes, families, stdio) is Szkarpawa's and tested there
(``tests/integration/test_mcp.py``).
"""

import contextlib
import functools
import json
import os
import re
import sys
import time
import tomllib
from pathlib import Path

import pytest

pytest.importorskip("mcp")

import anyio
from jsonschema import Draft202012Validator
from mcp import Client
from mcp.client.stdio import StdioServerParameters, stdio_client
from szkarpawa.mcp import create_server
from szkarpawa.schemas import validator

from hydrolog.tool import TOOL

ROOT = Path(__file__).resolve().parents[2]
COMMANDS = TOOL.commands()
TOOLS = [c for c in COMMANDS if c.agent_tool]
ALWAYS_LOAD = ["hydrolog_commands_list", "hydrolog_commands_schema"]
HEAVY_MODULES = ("numpy", "scipy", "rasterio", "matplotlib", "pandas", "pyproj")


# --- helpers --------------------------------------------------------------------------


@contextlib.asynccontextmanager
async def connected(**server_kwargs):
    """An initialized SDK client of an in-memory server of Hydrolog."""
    async with Client(create_server(TOOL, **server_kwargs)) as client:
        yield client


def listing(**server_kwargs):
    """``(tools, instructions)`` a client sees after connecting."""

    async def scenario():
        async with connected(**server_kwargs) as client:
            return (await client.list_tools()).tools, client.instructions

    return anyio.run(scenario)


def call(tool, arguments=None, **server_kwargs):
    """Result of one tool call on a fresh in-memory server."""

    async def scenario():
        async with connected(**server_kwargs) as client:
            return await client.call_tool(tool, arguments)

    return anyio.run(scenario)


@functools.cache
def default_listing():
    return listing()


def tools_by_name(**server_kwargs):
    tools, _ = listing(**server_kwargs)
    return {tool.name: tool for tool in tools}


def envelope_of(result):
    """The structured content of a call, after checking the text block repeats it."""
    assert result.structured_content is not None
    assert len(result.content) == 1
    assert json.loads(result.content[0].text) == result.structured_content
    return result.structured_content


def assert_valid_envelope(result):
    document = envelope_of(result)
    schema = default_listing()[0][0].output_schema
    Draft202012Validator(schema).validate(document)
    return document


def error_of(result):
    assert result.is_error is True
    document = envelope_of(result)
    assert document["schema"] == "hydrolog-error/1"
    validator("error-1").validate(document)
    return document


# --- tools, schemas, instructions -----------------------------------------------------


class TestTools:
    """Hydrolog's catalog as MCP tools (AGI-5.2 to AGI-5.5)."""

    def test_a_command_that_a_person_starts_is_no_tool(self, tmp_path):
        """``gui serve`` serves until it is stopped: not for an agent (ADR-0015)."""
        tools = tools_by_name(allowed_dirs=[tmp_path], allow_writes=True)

        assert "hydrolog_gui_serve" not in tools
        assert TOOL.get_command("gui serve").agent_tool is False

    @pytest.mark.parametrize(
        "name",
        [
            "hydrolog_stats_flood_frequency",
            "hydrolog_stats_low_flow",
            "hydrolog_stats_duration_curve",
        ],
    )
    def test_a_confidence_level_is_one_level_or_distinct_levels(self, name):
        schema = tools_by_name()[name].input_schema
        check = Draft202012Validator(schema)
        level = schema["properties"]["confidence_level"]

        assert level["default"] == 0.95
        for good in (0.95, [0.95, 0.68]):
            assert check.is_valid({"confidence_level": good}), good
        for bad in (1, [], [0.95, 0.95], [0.95, 1.2], "0.95"):
            assert not check.is_valid({"confidence_level": bad}), bad

    def test_the_default_pages_of_the_discovery_tools_fit_the_result_budget(self):
        """DOC-1.7: a default page is at most 20,000 characters, a whole response at
        most 50,000. The pages carry no ``typical_ranges``; the document of one
        command, which does, is one whole response (ADR-0017)."""
        for tool in ALWAYS_LOAD:
            result = call(tool, {})

            assert result.is_error is False
            assert len(result.content[0].text) <= 20_000, tool
        page = envelope_of(call("hydrolog_commands_schema", {}))["result"]
        assert [c["name"] for c in page["commands"] if "typical_ranges" in c] == []

        async def documents():
            async with connected() as client:
                return {
                    command.name: await client.call_tool(
                        "hydrolog_commands_schema", {"command": command.name}
                    )
                    for command in TOOLS
                }

        for name, result in anyio.run(documents).items():
            assert result.is_error is False, name
            assert len(result.content[0].text) <= 50_000, name


class TestInstructions:
    """The server ``instructions`` (AGI-5.10, DOC-1.7) with Hydrolog's texts."""

    def test_they_fit_the_budget_and_are_english(self, tmp_path):
        for kwargs in (
            {},
            {"allowed_dirs": [tmp_path], "allow_writes": True, "families": ["core"]},
        ):
            _, instructions = listing(**kwargs)

            assert instructions
            assert len(instructions) <= 4096
            assert not re.search("[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]", instructions)

    def test_they_state_the_workflow_the_limits_and_the_provenance_of_data(self):
        _, instructions = default_listing()

        assert "discover" in instructions
        assert "hydrolog_commands_list" in instructions
        assert "hydrolog_commands_schema" in instructions
        assert "check" in instructions
        assert "Kartograf" in instructions
        assert "Obserwator" in instructions
        assert "No allowed directory" in instructions
        assert "Read-only" in instructions


# --- the routing tools ----------------------------------------------------------------


class TestRouteWithoutAnOutput:
    """A routing tool computes on a read-only server unless it has a file to plan."""

    inflow = {"times_min": [0, 10, 20, 30, 40], "discharge_m3s": [0, 10, 40, 20, 0]}

    def test_a_read_only_server_returns_the_routed_hydrograph(self):
        result = call("hydrolog_route_lag", {"lag_min": 20, **self.inflow})

        document = assert_valid_envelope(result)
        assert result.is_error is False
        assert document["check"] is False
        assert document["result"]["schema"] == "hydrolog-route-lag/1"
        assert document["result"]["outflow_m3s"][:6] == [0, 0, 0, 10, 40, 20]
        assert "files" not in document["result"]

    def test_a_read_only_server_plans_the_output_file(self, tmp_path):
        target = tmp_path / "outflow.csv"

        result = call(
            "hydrolog_route_lag",
            {"lag_min": 20, "output": str(target), **self.inflow},
            allowed_dirs=[tmp_path],
        )

        document = envelope_of(result)
        assert document["check"] is True
        assert document["result"]["schema"] == "hydrolog-plan/1"
        assert not target.exists()

    def test_a_server_with_writes_writes_the_output_file(self, tmp_path):
        target = tmp_path / "outflow.csv"

        result = call(
            "hydrolog_route_lag",
            {"lag_min": 20, "output": str(target), **self.inflow},
            allowed_dirs=[tmp_path],
            allow_writes=True,
        )

        document = assert_valid_envelope(result)
        assert document["check"] is False
        assert document["result"]["outflow_m3s"] is None
        assert document["result"]["files"][0]["status"] == "written"
        assert target.read_text(encoding="utf-8").startswith("time_min,discharge_m3s")


class TestRouteNetwork:
    """``hydrolog_route_network``: computes, plans a directory, writes a table each."""

    network = {
        "schema": "hydrolog-network/1",
        "nodes": [
            {
                "id": "A",
                "type": "subcatchment",
                "times_min": [0, 10, 20, 30, 40],
                "discharge_m3s": [0, 10, 40, 20, 0],
            },
            {"id": "R", "type": "reach", "from": ["A"], "method": "lag", "lag_min": 20},
            {"id": "OUT", "type": "outlet", "from": ["R"]},
        ],
    }

    def test_a_read_only_server_returns_the_routed_network(self):
        result = call(
            "hydrolog_route_network", {"network": self.network, "nodes": ["OUT"]}
        )

        document = assert_valid_envelope(result)
        assert document["check"] is False
        assert document["result"]["schema"] == "hydrolog-route-network/1"
        assert document["result"]["outlet"] == "OUT"
        outlet = document["result"]["nodes"][-1]
        assert outlet["id"] == "OUT"
        assert outlet["discharge_m3s"][:6] == [0, 0, 0, 10, 40, 20]
        assert "files" not in document["result"]

    def test_a_read_only_server_plans_the_directory(self, tmp_path):
        out = tmp_path / "tables"

        result = call(
            "hydrolog_route_network",
            {"network": self.network, "output_dir": str(out)},
            allowed_dirs=[tmp_path],
        )

        document = envelope_of(result)
        assert document["check"] is True
        assert document["result"]["schema"] == "hydrolog-plan/1"
        assert [t["action"] for t in document["result"]["targets"]] == ["write"] * 3
        assert not out.exists()

    def test_a_server_with_writes_writes_a_table_per_node(self, tmp_path):
        out = tmp_path / "tables"

        result = call(
            "hydrolog_route_network",
            {"network": self.network, "output_dir": str(out)},
            allowed_dirs=[tmp_path],
            allow_writes=True,
        )

        document = assert_valid_envelope(result)
        assert document["check"] is False
        files = document["result"]["files"]
        assert {Path(f["path"]).name: f["status"] for f in files} == {
            "hydrolog_node-hydrograph_A.csv": "written",
            "hydrolog_node-hydrograph_R.csv": "written",
            "hydrolog_node-hydrograph_OUT.csv": "written",
        }
        assert sorted(path.name for path in out.iterdir()) == [
            "hydrolog_node-hydrograph_A.csv",
            "hydrolog_node-hydrograph_OUT.csv",
            "hydrolog_node-hydrograph_R.csv",
        ]

    def test_the_directory_must_lie_in_an_allowed_directory(self, tmp_path):
        allowed = tmp_path / "allowed"
        allowed.mkdir()

        result = call(
            "hydrolog_route_network",
            {"network": self.network, "output_dir": str(tmp_path / "elsewhere")},
            allowed_dirs=[allowed],
            allow_writes=True,
        )

        assert error_of(result)["code"] == "forbidden"
        assert not (tmp_path / "elsewhere").exists()

    def test_a_rating_file_cannot_lead_out_of_the_directory_of_the_network_file(
        self, tmp_path
    ):
        allowed = tmp_path / "allowed"
        allowed.mkdir()
        (tmp_path / "secret.csv").write_text(
            "storage_m3,outflow_m3s\n0,0\n100,1\n", encoding="utf-8"
        )
        network = json.loads(json.dumps(self.network))
        network["nodes"][1] = {
            "id": "R",
            "type": "reservoir",
            "from": ["A"],
            "rating_file": "../secret.csv",
        }
        path = allowed / "network.json"
        path.write_text(json.dumps(network), encoding="utf-8")

        result = call(
            "hydrolog_route_network",
            {"network_file": str(path)},
            allowed_dirs=[allowed],
        )

        error = error_of(result)
        assert error["code"] == "data_error"
        assert error["details"]["reason"] == "path_outside"
        assert error["details"]["node_id"] == "R"

    def test_an_inline_network_cannot_name_a_file(self, tmp_path):
        network = json.loads(json.dumps(self.network))
        network["nodes"][1] = {
            "id": "R",
            "type": "reservoir",
            "from": ["A"],
            "rating_file": str(tmp_path / "pond.csv"),
        }

        error = error_of(call("hydrolog_route_network", {"network": network}))

        assert error["code"] == "validation_error"
        assert error["details"]["reason"] == "inline_file"

    def test_a_network_without_its_schema_is_refused(self):
        network = {key: value for key, value in self.network.items() if key != "schema"}

        error = error_of(call("hydrolog_route_network", {"network": network}))

        assert error["code"] == "validation_error"
        assert error["details"]["reason"] == "missing_field"
        assert error["details"]["field"] == "schema"


# --- the console scripts --------------------------------------------------------------


def script_entry(name):
    """``module:function`` of a console script declared in pyproject."""
    with (ROOT / "pyproject.toml").open("rb") as handle:
        return tomllib.load(handle)["project"]["scripts"][name]


def launcher_arguments(launcher, *server_arguments):
    """Arguments of ``sys.executable`` that start a server through a console script:
    ``hydrolog-mcp`` or ``hydrolog mcp``."""
    name, words = (
        ("hydrolog-mcp", []) if launcher == "console" else ("hydrolog", ["mcp"])
    )
    module, _, function = script_entry(name).partition(":")
    code = (
        f"import sys; from {module} import {function}; "
        f"sys.exit({function}({words!r} + sys.argv[1:]))"
    )
    return ["-c", code, *server_arguments]


class TestCommandLine:
    """``hydrolog-mcp`` and ``hydrolog mcp`` serve Hydrolog over stdio."""

    def test_the_console_script_points_at_the_server_module(self):
        assert script_entry("hydrolog-mcp") == "hydrolog.mcp:main"
        assert script_entry("hydrolog") == "hydrolog.cli:main"

    @pytest.mark.parametrize("launcher", ["console", "cli"])
    def test_a_process_serves_the_selected_tools_over_a_pipe(self, launcher, tmp_path):
        server = StdioServerParameters(
            command=sys.executable,
            args=launcher_arguments(
                launcher, "--allow-dir", str(tmp_path), "--tools", "core"
            ),
            env=dict(os.environ),
            cwd=ROOT,
        )

        async def scenario(log):
            async with Client(stdio_client(server, errlog=log)) as client:
                tools = (await client.list_tools()).tools
                answer = await client.call_tool(
                    "hydrolog_cn_lookup", {"hsg": "B", "land_cover": "forest"}
                )
                return tools, client.instructions, answer

        with (tmp_path / "stderr.log").open("w+", encoding="utf-8") as log:
            tools, instructions, answer = anyio.run(scenario, log)

        assert [t.name for t in tools] == [c.operation_id for c in COMMANDS if c.core]
        assert str(tmp_path.resolve()) in instructions
        assert answer.is_error is False
        assert assert_valid_envelope(answer)["result"]["cn"] == 60


COLD_START_SERVER = """\
import atexit, json, sys
from hydrolog.mcp import main

HEAVY = {heavy!r}
atexit.register(
    lambda: print(
        "LOADED " + json.dumps([m for m in HEAVY if m in sys.modules]), file=sys.stderr
    )
)
sys.exit(main(sys.argv[1:]))
"""


class TestColdStart:
    """Cold start and ``tools/list`` take under 5 seconds (AGI-5.11)."""

    def test_the_start_and_the_tool_list_are_fast_and_import_no_numerical_library(
        self, tmp_path
    ):
        """Hydrolog's catalog loads without NumPy: the operations come with a call."""
        script = tmp_path / "server.py"
        script.write_text(
            COLD_START_SERVER.format(heavy=HEAVY_MODULES), encoding="utf-8"
        )
        server = StdioServerParameters(
            command=sys.executable, args=[str(script)], env=dict(os.environ), cwd=ROOT
        )

        async def scenario(log):
            started = time.perf_counter()
            async with Client(stdio_client(server, errlog=log)) as client:
                tools = (await client.list_tools()).tools
                elapsed = time.perf_counter() - started
            return tools, elapsed

        with (tmp_path / "stderr.log").open("w+", encoding="utf-8") as log:
            tools, elapsed = anyio.run(scenario, log)
            log.seek(0)
            report = [ln for ln in log.read().splitlines() if ln.startswith("LOADED ")]

        assert len(tools) == len(TOOLS)
        assert elapsed < 5, f"start + tools/list took {elapsed:.1f} s"
        assert report, "the server did not report its modules at exit"
        assert json.loads(report[-1].removeprefix("LOADED ")) == []
