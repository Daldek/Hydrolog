"""The texts of Hydrolog's guides for AI agents (AGI section 8): :data:`GUIDE`.

Szkarpawa renders the guides of :class:`~szkarpawa.Guide` (``hydrolog commands guide``,
:func:`szkarpawa.guide.agent_guide`): ``AGENTS.md`` (``--format agents``), ``llms.txt``
(``--format llms``) and the compact block for the ``AGENTS.md`` of a consumer
repository (``--format agents-md-block``), always in English (AGI-9.2), from the
hand-written templates in ``src/hydrolog/_data/agents`` (``<format>.md``). Every marker
``<!-- hydrolog:<block> -->`` of a template is replaced by a block generated from the
command catalog, the error codes and the data of this module: the group titles, the
principles shared with the MCP server instructions, the advice for each error code, the
typical flows (catalog commands rendered as CLI lines, checked against the catalog),
the example call and the commands of the compact block.

The guides depend only on the installed packages (no dates, no version, no local
paths), so ``AGENTS.md`` and ``llms.txt`` in the repository root are derived files that
the tests compare byte for byte with the generator. Regenerate them after any change of
the catalog, the templates or this module::

    hydrolog commands guide --format agents --output AGENTS.md --force
    hydrolog commands guide --format llms --output llms.txt --force
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Final

from szkarpawa import Flow, Guide, Step

__all__ = ["GUIDE"]

# Titles of the command groups. A group of the catalog without a title here shows its
# bare name; a test requires a title for every group.
_GROUP_TITLES: Final[Mapping[str, str]] = {
    "tc": "Time of concentration",
    "cn": "Curve Number (TR-55)",
    "scs": "SCS-CN effective precipitation",
    "precip": "Hyetographs and areal precipitation",
    "uh": "Unit hydrographs",
    "hydrograph": "Runoff hydrograph",
    "route": "Flood routing",
    "morphometry": "Watershed morphometry",
    "network": "River network",
    "stats": "Flow statistics",
    "hydrometrics": "Hydrometry",
    "soil": "Texture and HSG",
    "report": "Calculation report",
    "view": "Read-only views",
    "config": "Effective settings",
    "commands": "The command catalog and this guide",
}
# Groups whose index entry is one line that names every command instead of one line per
# command (ADR-0009; `stats` since ADR-0022, `tc` since ADR-0032, and `hydrometrics`):
# group -> what its commands do, one clause.
# They are listed here only to keep AGENTS.md within its budget; ``commands list`` still
# gives each summary.
_COMPACT_GROUPS: Final[Mapping[str, str]] = {
    "tc": (
        "time of concentration or overland flow time by the FAA, Giandotti, Kerby, "
        "Kerby-Kirpich, Kirpich or NRCS lag formula, or by a chosen one from a "
        "watershed"
    ),
    "route": (
        "route a hydrograph (`time_min`, `discharge_m3_per_s`) through a reach, a "
        "reservoir or a river network, or lay a network out"
    ),
    "stats": (
        "characteristic values, runoff volumes, flow regime, baseflow, low-flow "
        "frequency and low-flow sequences of station series"
    ),
    "hydrometrics": "rating curves of stage-discharge pairs, water level zones",
}
# The rules of AGENTS.md, the block and the instructions of the MCP server.
# ``{opt:name}`` and ``{cmd:name}`` are checked against the catalog and replaced by the
# bare name.
_PRINCIPLES: Final[tuple[str, ...]] = (
    "**Discover, do not guess:** `{cmd:commands list}` lists the commands, "
    "`{cmd:commands schema}` (option `{opt:command}`) gives options, units, bounds "
    "and examples; in MCP use `tools/list`.",
    "**Files, not arrays:** give series, stations, segments and watersheds as a "
    "CSV/JSON file (`{opt:input_file}`, `{opt:watershed_file}`...), not long lists.",
    "**Units:** option descriptions give them (km, km2, m/m, mm, min, m3/s; slope in "
    "m/m, not %); do not convert silently or guess values the user did not give.",
    "**Check, then write:** a command that writes takes `{opt:output}`, `{opt:check}` "
    "and `{opt:force}`; run `check` first, an existing file is replaced only with "
    "`force`, written files are listed in `result.files`.",
    "**Errors by code:** decide by `code`, `details.option` and `details.reason` (or "
    "the exit code), fix the argument as `hint` says and call again; never present "
    "an error as a result.",
    "**Absolute paths in allowed directories:** MCP refuses (`forbidden`) files "
    "outside `--allow-dir`, and every path option without it.",
    "**Read `notices`:** non-fatal warnings (a short series, a value outside a "
    "formula's range); pass them on with the result.",
    "**Other sources:** series come from Obserwator (CSV) and Archiwista "
    "(`hydrolog-series/1`, also in a hand-off), soil rasters from Kartograf, a design "
    "rainfall's depth from the user; no command goes online.",
)
# What each code of the error registry means for an agent.
_ERROR_ADVICE: Final[Mapping[str, str]] = {
    "validation_error": "wrong or missing option, unknown command: see `hint`",
    "not_found": "a missing input file (`path_missing`)",
    "conflict": "output file exists: another `output` or `force`",
    "missing_dependency": "optional extra missing: install it (`hint`)",
    "data_error": "malformed input file: see `details.path`, `details.reason`",
    "io_error": "output cannot be written: check `details.path`",
    "forbidden": "path outside allowed directories (`details.allowed_dirs`)",
    "calculation_error": "valid input, no result: change the data",
    "cancelled": "interrupted (Ctrl+C): nothing half written; run again",
    "terminated": "ended by SIGTERM: nothing half written; run again",
    "internal_error": "bug in Hydrolog: report command, options, version",
}

_WATERSHED: Final = "/data/hydrolog/watershed.json"
_SERIES: Final = "/data/hydrolog/q_daily.csv"
_REPORT: Final = "/data/hydrolog/report.md"
_HSG: Final = "/data/hydrolog/hsg.tif"
_SOILGRIDS: Final = "/data/kartograf/soil/{}.tif"
_DESIGN_STORM: Final = {"hyetograph_type": "beta", "total_mm": 50, "duration_min": 60}
_HYDROGRAPH: Final = {
    "watershed_file": _WATERSHED,
    "tc_method": "kirpich",
    **_DESIGN_STORM,
}
_FLOWS: Final[tuple[Flow, ...]] = (
    Flow(
        "Design hydrograph of a watershed described by a JSON file",
        "The watershed file has the `WatershedParameters` format: only `area_km2` "
        "is required; the shape needs `perimeter_km`, `length_km`, Kirpich "
        "`flow_path_length_km`, `flow_path_slope_m_per_m`, the runoff `cn`. Without a "
        "file: Hydrograf's `python -m scripts.delineate_dem` writes it and the outline "
        "from a terrain raster (no server); `hydraulik model build` of the outline with "
        "`--landcover-file` and `--hsg-file` gives the CN (`--cn`).",
        (
            Step(
                "geometric, shape and relief indicators; a bad file is a "
                "`data_error` with `details.path`.",
                "morphometry watershed",
                {"watershed_file": _WATERSHED},
            ),
            Step(
                "time of concentration (`result.tc_min`); a field the method needs "
                "and the file lacks is a `validation_error`.",
                "tc watershed",
                {"watershed_file": _WATERSHED, "method": "kirpich"},
            ),
            Step(
                "direct runoff (Beta hyetograph, SCS-CN with `cn` from the file, SCS "
                "unit hydrograph): `peak_discharge_m3_per_s`, `time_to_peak_min`, "
                "`total_volume_m3`.",
                "hydrograph generate",
                _HYDROGRAPH,
            ),
            Step(
                "plan of the Markdown report (`write`, `replace` or `conflict`); run "
                "it without `check` to write it (`result.files`).",
                "report generate",
                {**_HYDROGRAPH, "output": _REPORT, "check": True},
            ),
        ),
    ),
    Flow(
        "Low-flow frequency from an Obserwator CSV export",
        "Obserwator's daily discharge CSV (`Q [m3/s]`, `date`) loads as it is; flood "
        "quantiles of the file are Statystyk's (`statystyk series frequency`).",
        (
            Step(
                "Obserwator: export one station (`CODE` from `obserwator stations "
                "find`).",
                external=(
                    "obserwator series export --dataset pl.imgw.hydro_daily "
                    f"--station CODE --variables Q --format csv --output {_SERIES}"
                ),
            ),
            Step(
                "annual minima of the hydrological years (Nov-Oct) with 300 days or "
                "more (`min_year_days`); `Q` finds "
                "the column `Q [m3/s]`; result: `fisher_tippett.quantiles` with "
                "`intervals`; years left out in `incomplete_years`.",
                "stats low-flow",
                {
                    "input_file": _SERIES,
                    "value_column": "Q",
                    "date_column": "date",
                    "return_periods_years": [10, 50, 100],
                },
            ),
        ),
    ),
    Flow(
        "Hydrologic soil groups (HSG) from SoilGrids rasters and the weighted CN",
        "Kartograf downloads clay, sand and silt (g/kg); Hydrolog computes the HSG "
        "(extra `raster`).",
        (
            Step(
                "Kartograf: repeat with `--property sand` and `silt`; its "
                "`files[].path` are the rasters of the next step.",
                external=(
                    "kartograf soil download --property clay --depth 0-5cm "
                    "--stat mean --bbox 626000,480000,628000,482000 "
                    "--crs EPSG:2180 --output-dir /data/kartograf --json"
                ),
            ),
            Step(
                "HSG raster (GeoTIFF `uint8`: 0 no data, 1-4 A-D) from three rasters "
                "of one grid (CRS, extent, size).",
                "soil hsg",
                {
                    "clay_file": _SOILGRIDS.format("clay"),
                    "sand_file": _SOILGRIDS.format("sand"),
                    "silt_file": _SOILGRIDS.format("silt"),
                    "output": _HSG,
                },
            ),
            Step(
                "area (`area_ha`) and share of each group (`groups.A` ... `groups.D`) "
                "and the `nodata` cells.",
                "soil hsg-stats",
                {"hsg_file": _HSG},
            ),
            Step(
                "area-weighted CN (`result.cn`): a part is a CN (`cn list`, `cn "
                "lookup`) and the `area_ha` of a group from `soil hsg-stats`.",
                "cn weighted",
                {
                    "parts": [
                        {"cn": 30, "area": 75.105},
                        {"cn": 58, "area": 75.105},
                        {"cn": 71, "area": 75.105},
                        {"cn": 78, "area": 68.846},
                    ]
                },
            ),
        ),
    ),
)
_EXAMPLE: Final = ("tc kirpich", {"length_km": 8.2, "slope_m_per_m": 0.023})
# Commands of the compact block: the discovery pair, then the commonest computations.
_BLOCK_COMMANDS: Final[tuple[tuple[str, Mapping[str, object]], ...]] = (
    ("commands list", {}),
    ("commands schema", {"command": "tc kirpich"}),
    _EXAMPLE,
    ("tc watershed", {"watershed_file": _WATERSHED, "method": "kirpich"}),
    ("hydrograph generate", _HYDROGRAPH),
    (
        "stats characteristic",
        {"input_file": _SERIES, "value_column": "Q", "date_column": "date"},
    ),
    ("report generate", {**_HYDROGRAPH, "output": _REPORT, "check": True}),
    ("soil hsg-stats", {"hsg_file": _HSG}),
)

GUIDE: Final = Guide(
    templates=("hydrolog", "_data", "agents"),
    group_titles=_GROUP_TITLES,
    principles=_PRINCIPLES,
    error_advice=_ERROR_ADVICE,
    example=_EXAMPLE,
    block_commands=_BLOCK_COMMANDS,
    compact_groups=_COMPACT_GROUPS,
    flows=_FLOWS,
    external_tools=("obserwator", "kartograf"),
    paths_url="https://github.com/Daldek/Hydrolog/blob/main/docs/COMPUTATION_PATHS.md",
)
"""Hydrolog's agent guides: templates, group titles, principles, flows and examples."""
