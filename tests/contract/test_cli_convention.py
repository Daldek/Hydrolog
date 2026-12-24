"""The command line keeps the convention of the ecosystem (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``szkarpawa.nogat_cli``, which runs the program
as a user does. ``OLD_NAMES`` has a call for every former name of the catalog; the
functions of :mod:`hydrolog.operations` take them too.
"""

import contextlib
import sys
from pathlib import Path

import pytest
from szkarpawa import Deprecated
from szkarpawa.nogat_cli import CHECKS, OldName, Program, problems

from hydrolog import operations
from hydrolog.exceptions import HydrologError, InvalidParameterError
from hydrolog.tool import TOOL

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
INFLOW = ("--input-file", str(FIXTURES / "flood_inflow.csv"))
STAGES = (
    *("--input-file", str(FIXTURES / "station_daily.csv"), "--date-column", "date"),
    *("--value-column", "Q"),
)
RASTERS = {
    name: str(FIXTURES / f"hsg_{name}.tif")
    for name in ("clay", "sand", "silt", "result")
}
LUTZ = (
    *("uh", "nash", "--area-km2", "40", "--lutz-length-km", "12"),
    *("--lutz-centroid-length-km", "6", "--lutz-slope-m-per-m", "0.01"),
    *("--lutz-manning-n", "0.035"),
)
GAUGES = (
    '[{"name": "A", "x": 0, "y": 0, "precipitation_mm": 10},'
    ' {"name": "B", "x": 9, "y": 0, "precipitation_mm": 20}]'
)
NETWORK = str(FIXTURES / "network_flood.json")
INFLOWS = str(FIXTURES / "network_inflows.csv")
TABLE = ("--times-min", "0,10,20,30")
LEVEL_POOL = ("route", "level-pool", "--storage-m3", "0,30000,90000")
AREAL = ("precip", "areal", "--method", "arithmetic")
HSG = (
    *("soil", "hsg", "--clay-file", RASTERS["clay"], "--sand-file", RASTERS["sand"]),
    *("--silt-file", RASTERS["silt"], "--output", "hsg.tif", "--check"),
)


def _without(call: tuple[str, ...], flag: str) -> tuple[str, ...]:
    """Return ``call`` without a flag and its value."""
    at = call.index(flag)
    return (*call[:at], *call[at + 2 :])


def _old(
    call: tuple[str, ...], old: str, value: str, new: str, now: str | None = None
) -> OldName:
    """Return a call by an old name, and by the new one with the value ``now``."""
    current = None if now is None else (*call, new, now)
    return OldName((*call, old, value), old, new, current)


OLD_NAMES = (
    _old(
        ("route", "lag", "--lag-min", "30", *TABLE),
        "--discharge-m3s",
        "0,10,5,0",
        "--discharge-m3-per-s",
    ),
    _old(
        ("route", "lag", "--lag-min", "30", *INFLOW),
        "--initial-outflow-m3s",
        "2",
        "--initial-outflow-m3-per-s",
    ),
    _old(
        (*LEVEL_POOL, *INFLOW),
        "--outflow-m3s",
        "0,10,60",
        "--outflow-m3-per-s",
    ),
    _old(
        (
            *("route", "muskingum-cunge", "--length-km", "8", *INFLOW),
            *("--slope-m-per-m", "0.001", "--celerity-m-per-s", "1.5"),
            *("--top-width-m", "20"),
        ),
        "--reference-discharge-m3s",
        "40",
        "--reference-discharge-m3-per-s",
    ),
    _old(
        ("route", "muskingum", "--k-min", "40", *INFLOW), "--x", "0.2", "--muskingum-x"
    ),
    _old(
        ("route", "network", "--network-file", NETWORK, "--inflows-file", INFLOWS),
        "--schematic",
        "network.svg",
        "--schematic-output",
    ),
    _old(
        ("hydrometrics", "rating-curve", "--water-levels", "62,88,115,142"),
        "--discharges",
        "1.05,3.4,6.32,10.48",
        "--discharges-m3-per-s",
    ),
    _old(LUTZ, "--lutz-forest-pct", "30", "--lutz-forest-percent"),
    _old(LUTZ, "--lutz-urban-pct", "5", "--lutz-urban-percent"),
    _old(("scs", "effective", "--cn", "72"), "--values", "5,20,10", "--depths-mm"),
    _old(
        AREAL,
        "--stations",
        GAUGES,
        "--gauges",
    ),
    _old(AREAL, "--stations-file", "gauges.csv", "--gauges-file"),
    _old(
        (
            *("soil", "hsg-stats", "--hsg-file", RASTERS["result"]),
            *("--bbox", "500250,598750,501250,600000"),
        ),
        "--bbox-crs",
        "EPSG:2180",
        "--crs",
    ),
    _old(("soil", "hsg-stats"), "--hsg-path", RASTERS["result"], "--hsg-file"),
    *(
        _old(
            _without(HSG, f"--{name}-file"),
            f"--{name}-path",
            RASTERS[name],
            f"--{name}-file",
        )
        for name in ("clay", "sand", "silt")
    ),
    _old(
        ("stats", "low-flow", "--input-file", str(FIXTURES / "daily_flows_15y.csv"))
        + ("--value-column", "Q", "--date-column", "date"),
        "--return-periods",
        "2,10",
        "--return-periods-years",
    ),
    _old(("stats", "regime", *STAGES), "--first-year", "2020", "--years", "2020-"),
    _old(("stats", "regime", *STAGES), "--last-year", "2023", "--years", "-2023"),
)

PROGRAM = Program(
    tool="hydrolog",
    argv=(sys.executable, "-m", "hydrolog.cli"),
    call=("tc", "kirpich", "--length-km", "8.2", "--slope-m-per-m", "0.02"),
    single=("--length-km", "8.2"),
    missing_file=("route", "lag", "--lag-min", "30", "--input-file", "none.csv"),
    write=("route", "lag", "--lag-min", "30", *INFLOW, "--output", "outflow.csv"),
    files={
        "gauges.csv": "name,x,y,precipitation_mm\nA,0,0,10\nB,9,0,20\n",
    },
    old_names=OLD_NAMES,
    waits={
        "box": "soil hsg-stats reads --bbox in the CRS of the raster until 0.20.0 "
        "(crs_assumed)"
    },
)


@pytest.mark.parametrize("check", CHECKS)
def test_the_program_keeps_the_convention(check):
    if check in PROGRAM.waits:
        pytest.skip(PROGRAM.waits[check])
    assert problems(PROGRAM, check) == []


def test_every_former_name_of_the_catalog_has_a_call():
    former = {
        flag
        for command in TOOL.commands()
        for option in command.options
        for flag in option.deprecated_flags
    }

    assert former == {name.old for name in OLD_NAMES}


@pytest.mark.parametrize(
    "command",
    [
        pytest.param(command, id=command.name)
        for command in TOOL.commands()
        if any(option.former for option in command.options)
    ],
)
def test_the_function_of_a_command_takes_the_former_names(command):
    """A former name warns; the call with it alone may then be refused."""
    function = getattr(operations, command.function.rsplit(".", 1)[1])

    for option in command.options:
        for old in option.former:
            value = 1991 if option.type == "years" else "a value"
            with (
                pytest.warns(Deprecated, match=f"'{old.name}'.*'{option.name}'"),
                contextlib.suppress(HydrologError, TypeError),
            ):
                function(**{old.name: value})


def test_the_years_of_a_period_are_one_range_from_two_former_names():
    series = {
        "input_file": str(FIXTURES / "station_daily.csv"),
        "value_column": "Q",
        "date_column": "date",
    }
    new = operations.stats_regime(**series, years="2020-2022")
    with pytest.warns(Deprecated):
        old = operations.stats_regime(**series, first_year=2020, last_year=2022)

    assert old.result.to_dict() == new.result.to_dict()


@pytest.mark.parametrize(
    ("call", "option"),
    [
        (
            lambda: operations.route_muskingum(
                k_min=40, muskingum_x=2, input_file="none.csv"
            ),
            "muskingum_x",
        ),
        (
            lambda: operations.route_lag(
                lag_min=30, times_min=[0, 10], discharge_m3_per_s=[1, -1]
            ),
            "discharge_m3_per_s",
        ),
        (
            lambda: operations.route_level_pool(
                storage_m3=[0, 10], outflow_m3_per_s=[1, 0], input_file="none.csv"
            ),
            "outflow_m3_per_s",
        ),
    ],
)
def test_an_error_of_the_library_names_the_option(call, option):
    """The classes of the library have other names than the options (the document's)."""
    with pytest.raises(InvalidParameterError) as caught:
        call()

    assert caught.value.details["option"] == option
    assert option in str(caught.value)


def test_a_box_without_its_crs_is_read_in_that_of_the_raster_with_a_warning():
    box = {"hsg_file": RASTERS["result"], "bbox": [500250, 598750, 501250, 600000]}
    named = TOOL.run_command("soil hsg-stats", {**box, "crs": "EPSG:2180"}).to_dict()

    bare = TOOL.run_command("soil hsg-stats", box).to_dict()

    assert bare["result"] == named["result"]
    assert named["notices"] == []
    assert [notice["code"] for notice in bare["notices"]] == ["crs_assumed"]
    assert bare["notices"][0]["details"] == {"removed_in": TOOL.removed_in}
