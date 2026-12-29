"""A few values of a call must not keep a server busy for hours or fill its memory.

Each limit is at least five times the largest use known. The tests pin both sides, what
a client of the server is refused and what still runs, and that the command line and
Python have no such limit: there the computer is the caller's own.
"""

import datetime as dt
import math

import pytest

pytest.importorskip("starlette")

from szkarpawa.server import create_app  # noqa: E402

from hydrolog.tool import TOOL  # noqa: E402
from tests.integration._client import local_client  # noqa: E402

TABLE = {
    "storage_m3": [0.0, 1.0e4, 3.0e4, 9.0e4, 2.0e5],
    "outflow_m3_per_s": [0.0, 10.0, 40.0, 120.0, 300.0],
}
CHANNEL = {
    "slope_m_per_m": 0.001,
    "manning_n": 0.035,
    "bottom_width_m": 20.0,
    "side_slope_m_per_m": 2.0,
}
STORM = {"area_km2": 10.0, "cn": 75.0, "tc_min": 30.0, "hyetograph_type": "block"}


def flood(count, step_min):
    """Return a flood of ``count`` ordinates, 5 to 50 m3/s."""
    peak, width = count / 4, count / 20 + 1
    return {
        "times_min": [step_min * i for i in range(count)],
        "discharge_m3_per_s": [
            5 + 45 * math.exp(-(((i - peak) / width) ** 2)) for i in range(count)
        ],
    }


def pool(scale, subreaches):
    """Return a storage-outflow table ``scale`` times the pond's."""
    storage = [value * scale for value in TABLE["storage_m3"]]
    return {**TABLE, "storage_m3": storage, "subreaches": subreaches}


def network(count):
    """Return a network of ``count`` subcatchments that meet at one junction."""
    hydrograph = {"times_min": [0, 10, 20], "discharge_m3_per_s": [0, 9, 0]}
    heads = [
        {"id": f"S{i}", "type": "subcatchment", **hydrograph} for i in range(count)
    ]
    return {
        "schema": "hydrolog-network/1",
        "nodes": [
            *heads,
            {"id": "J", "type": "junction", "from": [head["id"] for head in heads]},
            {"id": "OUT", "type": "outlet", "from": ["J"]},
        ],
    }


GRID = [10.0 * i for i in range(100_001)]
GAUGES = [
    {"name": f"g{i}", "x": 100.0 * i, "y": 0.0, "precipitation_mm": 10.0}
    for i in range(20)
]


UNLIMITED = (
    "stats baseflow",
    {
        "values": [5.0 + i % 7 for i in range(400)],
        "dates": [str(dt.date(2020, 1, 1) + dt.timedelta(i)) for i in range(400)],
        "passes": 101,
    },
    "passes",
)
REFUSED = [
    ("route level-pool", {**pool(1e12, 10**9), **flood(289, 5.0)}, "subreaches"),
    ("route level-pool", {**pool(1e6, 10_000), **flood(289, 5.0)}, "subreaches"),
    (
        "route muskingum",
        {"k_min": 5e6, "muskingum_x": 0.2, **flood(289, 5.0)},
        "k_min",
    ),
    (
        "route muskingum-cunge",
        {"length_km": 1e6, **CHANNEL, **flood(289, 5.0)},
        "length_km",
    ),
    (
        "hydrograph generate",
        {**STORM, "total_mm": 50.0, "duration_min": 60.0, "timestep_min": 0.001},
        "timestep_min",
    ),
    UNLIMITED,
    (
        "hydrometrics rating-curve",
        {
            "water_levels": [100.0 + i % 300 for i in range(300_001)],
            "discharges_m3_per_s": [1.0 + i % 300 for i in range(300_001)],
        },
        "water_levels",
    ),
    ("route network", {"network": network(1000)}, "network"),
    ("route schematic", {"network": network(1000)}, "network"),
    (
        "precip areal",
        {"method": "idw", "gauges": GAUGES, "grid_x": GRID, "grid_y": GRID},
        "grid_x",
    ),
]
LARGE = [
    # a year of hours through a hundred sub-reaches; a pond at 5 min for a day
    ("route level-pool", {**pool(1e4, 100), **flood(8760, 60.0)}),
    ("route level-pool", {**pool(1.0, 1), **flood(289, 5.0)}),
    # a reach of a day's travel for ten days, both in steps of a minute
    (
        "route muskingum",
        {"k_min": 1440.0, "muskingum_x": 0.2, **flood(14_400, 1.0)},
    ),
    # the Vistula, 1,000 km, for a month of hours
    ("route muskingum-cunge", {"length_km": 1000.0, **CHANNEL, **flood(720, 60.0)}),
    # three days of rain in steps of a minute
    (
        "hydrograph generate",
        {**STORM, "total_mm": 200.0, "duration_min": 4320.0, "timestep_min": 1.0},
    ),
    ("route network", {"network": network(300)}),
]


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    """A client of the tool's server, whose runs its worker process computes."""
    app = create_app(TOOL, workers=1, request_limit=10_000)
    with local_client(app) as made:
        yield made


def post(client, command, options):
    """Return the answer of the server to a call."""
    return client.post(f"/api/v1/{command.replace(' ', '/')}", json=options)


@pytest.mark.parametrize(("command", "options", "option"), REFUSED)
def test_a_client_that_asks_for_too_much_work_is_refused(
    client, command, options, option
):
    answer = post(client, command, options)

    details = answer.json()["details"]
    assert answer.status_code == 400
    assert (details["option"], details["reason"]) == (option, "too_much_work")
    assert details["count"] > details["maximum"]


@pytest.mark.parametrize(("command", "options"), LARGE)
def test_the_largest_realistic_call_still_runs(client, command, options):
    answer = post(client, command, options)

    assert (answer.status_code, answer.json()["status"]) == (200, "ok")


def test_an_outflow_that_settles_late_is_refused_where_its_work_ends(client):
    options = {**pool(1e5, 1000), **flood(289, 5.0)}

    details = post(client, "route level-pool", options).json()["details"]

    assert (details["option"], details["reason"]) == ("subreaches", "too_much_work")


def test_on_the_own_computer_there_is_no_limit():
    command, options, _ = UNLIMITED

    assert TOOL.run_command(command, options).to_dict()["status"] == "ok"
