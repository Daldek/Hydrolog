"""The command line keeps the convention of the ecosystem (Nogat AGI §3, AGI-3.21).

The checks are Nogat's reference module, ``szkarpawa.nogat_cli``, which runs the program
as a user does.
"""

import sys
from pathlib import Path

import pytest
from szkarpawa.nogat_cli import CHECKS, Program, problems

from hydrolog import operations
from hydrolog.exceptions import InvalidParameterError
from hydrolog.tool import TOOL

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
INFLOW = ("--input-file", str(FIXTURES / "flood_inflow.csv"))
RASTER = str(FIXTURES / "hsg_result.tif")
PROGRAM = Program(
    tool="hydrolog",
    argv=(sys.executable, "-m", "hydrolog.cli"),
    call=("tc", "kirpich", "--length-km", "8.2", "--slope-m-per-m", "0.02"),
    single=("--length-km", "8.2"),
    missing_file=("route", "lag", "--lag-min", "30", "--input-file", "none.csv"),
    write=("route", "lag", "--lag-min", "30", *INFLOW, "--output", "outflow.csv"),
    box=("soil", "hsg-stats", "--hsg-file", RASTER, "--bbox", "1,2,3,4"),
)


@pytest.mark.parametrize("check", CHECKS)
def test_the_program_keeps_the_convention(check):
    assert problems(PROGRAM, check) == []


GONE = {
    "stats regime": ("first_year", "last_year"),
    "hydrometrics rating-curve": ("discharges",),
    "scs effective": ("values",),
    "stats low-flow": ("return_periods",),
    "route lag": ("discharge_m3s", "initial_outflow_m3s"),
    "route level-pool": ("outflow_m3s",),
    "route muskingum-cunge": ("reference_discharge_m3s",),
    "route muskingum": ("x",),
    "route network": ("schematic",),
    "uh nash": ("lutz_forest_pct", "lutz_urban_pct"),
    "precip areal": ("stations", "stations_file"),
    "soil hsg": ("clay_path", "sand_path", "silt_path"),
    "soil hsg-stats": ("hsg_path", "bbox_crs"),
}


@pytest.mark.parametrize("command", GONE)
def test_the_options_of_the_former_convention_are_gone(command):
    for name in GONE[command]:
        with pytest.raises(InvalidParameterError) as caught:
            TOOL.run_command(command, {name: "1"})
        assert caught.value.details["reason"] == "unknown_option", name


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


def test_a_box_needs_its_crs():
    box = {"hsg_file": RASTER, "bbox": [500250, 598750, 501250, 600000]}

    with pytest.raises(InvalidParameterError) as caught:
        TOOL.run_command("soil hsg-stats", box)

    details = caught.value.details
    assert (details["option"], details["reason"]) == ("crs", "missing_option")
