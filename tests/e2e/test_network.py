"""„Sieć i trasowanie” in Chromium.

A first visit has no network and sends nothing: step 1 says what to load and links the
guide's worked example; „Wyczyść” returns there. The guide's network (loaded with „Plik
sieci…”) opens on the canvas at the cells of Hydrolog's layout from its first picture
on, never in provisional rows first, drawn vertically: the sources at the top, the
outlet at the bottom, every edge by rule D as the library draws it, each label on the
side of its node without a tributary. A node moves by a drag, by Shift with an arrow key
and by „Przesuń” and a click; the move survives a reload and a saved and reopened file,
never marks the result stale, and „Uporządkuj” brings Hydrolog's layout back. The arrow
keys go between nodes and the zoom follows „+” and „−”, all without a mouse. A network
whose
nodes miss values opens at the layout of its structure (``route schematic
--structure-only``, ADR-0025), also from its first picture on; a structural problem
stands in provisional rows until it is mended, and inputs stored before the canvas are
laid out like a file without positions. The PNG leaves out the marks of editing. „Oblicz
sieć” sends the document inline, positions included, to ``route network`` (with
``include_schematic``) and nothing to the old private API (``api/files``, ``api/run``,
``api/session``); the outlet's and every node's values are those of the library. A
network loaded from a file with its referenced files (an inflows file and a rating
table) reads them in the browser, sends their tables in its nodes, and computes as the
library computes the files; every node type opens its form. A node is chosen by a click,
Enter or Space on the canvas and in the node table; a changed reach method shows its
fields and marks the result stale. The SVG export is the run's ``schematic_svg``, a
node's CSV is the table ``route network --output-dir`` writes for the network sent, and
the network's document exports with the positions shown.
A phone in the dark theme shows the canvas without scrolling sideways. A reach refused
at the network's step says where the step is set and changes in one click to a typed
lag, which computes, or to a level-pool storage, which waits for its table; the lag
computes the fixed network also when the section rendered just before the click.
"""

import json
import re
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from playwright.sync_api import Page, Response, expect

from hydrolog._attribution import provider_lines
from hydrolog.catalog.inputs import load_rating, read_table, table_hydrograph
from hydrolog.routing import RoutingNetwork
from hydrolog.testing import example_network_document, placed
from hydrolog.tool import TOOL
from tests.e2e.conftest import Tab, load_network, open_part

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
BADGE = ".topbar .badge.status"
NODE = 'svg.schem g.node[data-node="{}"]'
SAID = '[data-canvas="said"]'
ROUTE = "/api/v1/route/network"
"""The page's runs of ``route network``."""
PRIVATE = ("/api/files", "/api/run/", "/api/session")
"""The routes of the GUI's former private API, which the page no longer calls."""
COLUMN = 110
"""Pixels across the canvas per grid unit at a zoom of 1 (``editor/geometry.js``)."""
ROW = 74
"""Pixels along the flow per grid unit at a zoom of 1."""
SIDEWAYS = """() => [document.documentElement,
  ...document.querySelectorAll('.view-panel.open .view-panel-body')]
  .filter((element) => element.scrollWidth > element.clientWidth)
  .map((element) => element.className || element.tagName)"""
CELLS = """() => Object.fromEntries(
  [...document.querySelectorAll('svg.schem g.node')].map((node) =>
    [node.dataset.node, [Number(node.dataset.x), Number(node.dataset.y)]]))"""
KEPT = """(cells) => {
  const kept = JSON.parse(localStorage.getItem('hydrolog-gui/network/1')).skeleton;
  const at = Object.fromEntries(kept.map((node) => [node.id, node.position]));
  return Object.entries(cells).every(([node, [x, y]]) =>
    at[node] && at[node].x === x && at[node].y === y);
}"""
"""Whether the section's state kept in the browser has each node in its given cell."""
ROUTES = """() => Object.fromEntries(
  [...document.querySelectorAll('svg.schem polyline.ln')].map((line) =>
    [line.dataset.edge, line.getAttribute('points').split(' ')
      .map((point) => point.split(',').map(Number))]))"""
DRAWN = """(() => {
  window.hydrologDrawn = [];
  const record = () => {
    const nodes = [...document.querySelectorAll('svg.schem g.node')];
    if (!nodes.length) return;
    const cells = JSON.stringify(Object.fromEntries(nodes.map((node) =>
      [node.dataset.node, [Number(node.dataset.x), Number(node.dataset.y)]])));
    if (window.hydrologDrawn.at(-1) !== cells) window.hydrologDrawn.push(cells);
  };
  new MutationObserver(record).observe(document, {
    subtree: true, childList: true, attributes: true,
    attributeFilter: ['data-x', 'data-y'],
  });
})();"""
"""Record every picture of the canvas in the page: the cells of its nodes each time they
change. A MutationObserver runs before the browser paints, so no picture escapes it, not
even one that a later render replaces before the next frame."""
TYPE_THEN_CLICK = """async ([field, button]) => {
  field.value = field.value + "x";
  field.dispatchEvent(new Event("input", { bubbles: true }));
  for (let i = 0; i < 5; i += 1) await Promise.resolve();
  button.click();
}"""
"""Type one letter into ``field`` and click ``button`` in the same task: the section
renders for the letter, and the click comes before that render's effects have run."""

Cell = tuple[int, int]


def polish(value: float, digits: int) -> str:
    """Return ``value`` as the GUI writes it: a decimal comma, U+2212 for minus."""
    text = f"{value:,.{digits}f}".replace(",", " ").replace(".", ",")
    if len(text.split(",")[0].replace("-", "")) < 6:
        text = text.replace(" ", "")
    return text.replace(" ", "\u00a0").replace("-", "\u2212")


def hmm(minutes: float) -> str:
    """Return minutes as h:mm."""
    whole = round(minutes)
    return f"{whole // 60}:{whole % 60:02d}"


def routed(options: dict[str, Any], allowed: list[str] | None = None) -> dict[str, Any]:
    """Return the nodes of ``route network`` by id."""
    envelope = TOOL.run_command(
        "route network", options, allowed_dirs=allowed
    ).to_dict()
    return {node["id"]: node for node in envelope["result"]["nodes"]}


def library(document: dict[str, Any]) -> tuple[dict[str, Cell], dict[str, list[Cell]]]:
    """Return the cells and the edges of Hydrolog's schematic of ``document``."""
    drawn = RoutingNetwork.from_document(document).schematic()
    cells = {node["id"]: (node["x"], node["y"]) for node in drawn["nodes"]}
    routes = {
        f"{edge['from']}>{edge['to']}": [(x, y) for x, y in edge["points"]]
        for edge in drawn["edges"]
    }
    return cells, routes


def with_cells(document: dict[str, Any], cells: dict[str, Cell]) -> dict[str, Any]:
    """Return ``document`` with the cells as the positions of its nodes."""
    nodes = [placed(node, position=cells[node["id"]]) for node in document["nodes"]]
    return {**document, "nodes": nodes}


def as_written(
    document: dict[str, Any],
    unshown: frozenset[str] = frozenset({"channel_slope_m_per_m"}),
) -> dict[str, Any]:
    """Return ``document`` as Sieć writes it once it has read it.

    A subcatchment made from rainfall goes through Hydrogram's inputs, which write out
    the choices a runoff leaves to the
    library's defaults: the model (SCS), AMC II and, for SCS and Clark without a given
    tc, the method of tc (Kirpich); its watershed leaves out ``unshown``, the fields no
    step shows for its choice (the channel's slope, which no step shows). A design
    rainfall's ``hietogram_type`` (a document before Hydrolog 0.11.1) is written as
    ``hyetograph_type`` (ADR-0077).
    """
    nodes = []
    for node in document["nodes"]:
        if node["type"] == "subcatchment" and "runoff" in node:
            runoff = {**node["runoff"]}
            runoff.setdefault("uh_model", "scs")
            runoff.setdefault("amc", "II")
            if runoff["uh_model"] in {"scs", "clark"} and "tc_min" not in runoff:
                runoff.setdefault("tc_method", "kirpich")
            node = {**node, "runoff": runoff}
            if "watershed" in node:
                node["watershed"] = {
                    name: value
                    for name, value in node["watershed"].items()
                    if name not in unshown
                }
        rainfall = node.get("rainfall")
        if isinstance(rainfall, dict) and "hietogram_type" in rainfall:
            renamed = {k: v for k, v in rainfall.items() if k != "hietogram_type"}
            renamed.setdefault("hyetograph_type", rainfall["hietogram_type"])
            node = {**node, "rainfall": renamed}
        nodes.append(node)
    return {**document, "nodes": nodes}


def canvas_cells(page: Page) -> dict[str, Cell]:
    """Return the cell of every node of the canvas."""
    return {node: (x, y) for node, (x, y) in page.evaluate(CELLS).items()}


def canvas_routes(page: Page) -> dict[str, list[Cell]]:
    """Return the corners of every edge of the canvas in grid units."""
    found: dict[str, list[Cell]] = {}
    for edge, points in page.evaluate(ROUTES).items():
        assert all(px % COLUMN == 0 and py % ROW == 0 for px, py in points), points
        found[edge] = [(py // ROW, px // COLUMN) for px, py in points]
    return found


def watch_drawn(page: Page) -> None:
    """Record every picture the canvas of this document draws from now on (DRAWN)."""
    page.evaluate(f"() => {{ {DRAWN} }}")


def first_drawn(page: Page) -> dict[str, Cell]:
    """Return the cells of the first picture the canvas drew since it was watched."""
    drawn = page.evaluate("() => window.hydrologDrawn")
    assert drawn, "the canvas drew nothing while it was watched"
    return {node: (x, y) for node, (x, y) in json.loads(drawn[0]).items()}


def open_section(tab: Tab) -> Page:
    """Open Sieć, load the guide's network and wait for its watched canvas (DRAWN)."""
    tab.open("#network")
    watch_drawn(tab.page)
    load_network(tab.page)
    expect(tab.page.locator("svg.schem g.node")).to_have_count(8)
    return tab.page


def compute(page: Page) -> Response:
    """Press „Oblicz sieć”, wait for the current result and return Hydrolog's answer
    (its request holds the options sent)."""
    with page.expect_response(lambda answer: ROUTE in answer.url) as answered:
        page.get_by_role("button", name="Oblicz sieć").click()
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    return answered.value


def watch_requests(page: Page) -> list[str]:
    """Return the list the URLs of the page's requests are appended to from now on."""
    urls: list[str] = []
    page.on("request", lambda request: urls.append(request.url))
    return urls


def private_calls(urls: list[str]) -> list[str]:
    """Return the requests to the former private API (PRIVATE) among ``urls``."""
    return [url for url in urls if any(route in url for route in PRIVATE)]


def centre(page: Page, node: str) -> float:
    """Return the vertical position of a node of the canvas."""
    return float(
        page.locator(NODE.format(node) + " circle.halo").get_attribute("cy") or 0
    )


def screen_point(page: Page, node: str, steps: Cell = (0, 0)) -> tuple[float, float]:
    """Return where on the screen the cell ``steps`` away from ``node``'s is.

    ``steps`` are cells along the flow (down) and sideways (to the right).
    """
    halo = page.locator(NODE.format(node) + " circle.halo").bounding_box()
    assert halo is not None
    scale = halo["width"] / 40
    return (
        halo["x"] + halo["width"] / 2 + steps[1] * COLUMN * scale,
        halo["y"] + halo["height"] / 2 + steps[0] * ROW * scale,
    )


def drag(page: Page, node: str, steps: Cell) -> None:
    """Drag ``node`` with the mouse ``steps`` cells away (down, right)."""
    page.mouse.move(*screen_point(page, node))
    page.mouse.down()
    page.mouse.move(*screen_point(page, node, steps), steps=8)
    page.mouse.up()


def test_a_first_visit_is_empty_and_clearing_returns_there(tab: Tab) -> None:
    sent = watch_requests(tab.page)
    tab.open("#network")
    page = tab.page
    section = page.locator('section[data-section="network"]')
    hint = section.locator('[data-empty="network"]')
    expect(hint).to_contain_text("Plik sieci…")
    expect(hint.get_by_role("link")).to_have_attribute("href", "guide/#example-network")
    expect(section.locator('[data-schematic="empty"]')).to_be_visible()
    expect(section.locator("[data-network-file]")).to_have_count(0)
    expect(page.get_by_role("button", name="Oblicz sieć")).to_be_disabled()

    load_network(page)
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    page.reload()  # the network is kept
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    section.get_by_role("button", name="Wyczyść").click()
    expect(hint).to_be_visible()
    expect(page.locator("svg.schem")).to_have_count(0)
    page.reload()
    expect(hint).to_be_visible()
    assert not any(ROUTE in url for url in sent)
    assert private_calls(sent) == []


def test_the_example_is_drawn_first_and_computes_the_librarys_values(tab: Tab) -> None:
    runs = watch_requests(tab.page)
    page = open_section(tab)

    # At the cells of Hydrolog's layout from the first picture on, never in provisional
    # rows first; every edge by rule D as the library draws it; turned: the sources on
    # top, the outlet at the bottom
    assert any("/api/v1/route/schematic" in url for url in runs)
    assert not any(ROUTE in url for url in runs)
    hydrolog_cells, hydrolog_routes = library(example_network_document())
    assert first_drawn(page) == hydrolog_cells
    assert canvas_cells(page) == hydrolog_cells
    assert canvas_routes(page) == hydrolog_routes
    heights = {
        node: centre(page, node) for node in ["A", "R_A", "J1", "R_J1", "J2", "OUT"]
    }
    assert list(heights.values()) == sorted(heights.values())
    assert centre(page, "OUT") == max(centre(page, n) for n in ["A", "B", "C", "OUT"])
    places = {
        node: page.locator(NODE.format(node)).get_attribute("data-place")
        for node in ["A", "B", "C", "J1", "R_J1", "J2"]
    }
    assert places == {
        "A": "right",
        "B": "left",
        "C": "right",
        "J1": "right",
        "R_J1": "left",
        "J2": "left",
    }
    expect(page.locator(BADGE)).to_be_hidden()

    compute(page)
    expected = routed({"network": example_network_document()})
    outlet = expected["OUT"]
    tiles = page.locator('[data-tiles="network"]')
    expect(tiles.locator('[data-tile="peak"] .v')).to_have_text(
        f"{polish(outlet['peak_m3s'], 1)} m³/s"
    )
    expect(tiles.locator('[data-tile="time"] .v')).to_have_text(
        f"{hmm(outlet['time_to_peak_min'])} h"
    )
    expect(tiles.locator('[data-tile="volume"] .v')).to_have_text(
        f"{polish(outlet['volume_m3'] / 1000, 1)} tys. m³"
    )
    expect(page.locator(NODE.format("OUT") + " .lbl-v")).to_have_text(
        f"{polish(outlet['peak_m3s'], 1)} · {hmm(outlet['time_to_peak_min'])}"
    )

    # The node table: every node's kind, description, the node below, peak, time and
    # volume, rows in the order computed
    page.get_by_role("radio", name="Tabela węzłów").click()
    rows = page.locator(".node-table tbody tr")
    expect(rows).to_have_count(8)
    below = {"A": "R_A", "B": "J1", "C": "J2", "R_A": "J1", "J1": "R_J1"}
    below |= {"R_J1": "J2", "J2": "OUT", "OUT": "–"}
    for node, value in expected.items():
        cells = page.locator(f'.node-table tr[data-node-row="{node}"] td')
        expect(cells.nth(1)).to_have_text("–")
        expect(cells.nth(2)).to_have_text(below[node])
        expect(cells.nth(3)).to_have_text(polish(value["peak_m3s"], 2))
        expect(cells.nth(4)).to_have_text(hmm(value["time_to_peak_min"]))
        expect(cells.nth(5)).to_have_text(polish(value["volume_m3"] / 1000, 1))

    # A row chooses its node: its chart (inflow and outflow) and numbers in Wyniki
    page.locator('.node-table tr[data-node-row="R_J1"] button').click()
    result = page.locator('[data-node-res="R_J1"]')
    expect(result.locator(".nogat-chart-legend")).to_contain_text("Dopływ J1")
    expect(result.locator(".nogat-chart-legend")).to_contain_text("Odpływ R_J1")
    expect(result.locator('[data-param="peak_attenuation_pct"] td').first).to_have_text(
        polish(expected["R_J1"]["peak_attenuation_pct"], 1)
    )
    expect(page.locator('[data-node-form="R_J1"]')).to_be_visible()


def test_a_network_file_with_its_files_opens_every_node_type(tab: Tab) -> None:
    urls = watch_requests(tab.page)
    tab.open("#network")
    page = tab.page
    load_network(
        page,
        FIXTURES / "network_flood.json",
        FIXTURES / "network_inflows.csv",
        FIXTURES / "pond_rating.csv",
    )
    expect(page.locator('[data-network-file="network_flood.json"]')).to_be_visible()
    # Both files are read in the browser: the rating table of D and the inflows file
    expect(page.locator('[data-rating="pond_rating.csv"]')).to_have_class("ok")
    expect(
        page.locator('[data-step="network"] [data-key="inflows_file"] select')
    ).to_have_value("network_inflows.csv")
    expect(page.locator("svg.schem g.node")).to_have_count(6)

    kinds = {
        "A": "subcatchment",
        "R1": "reach",
        "J1": "junction",
        "D": "reservoir",
        "OUT": "outlet",
    }
    for node, kind in kinds.items():
        page.locator(NODE.format(node)).click()
        expect(page.locator(f'[data-node-form="{node}"]')).to_have_attribute(
            "data-kind", kind
        )
    page.locator(NODE.format("D")).click()
    reservoir = page.locator('[data-node-form="D"]')
    expect(reservoir.get_by_role("radio", name="Plik")).to_have_attribute(
        "aria-checked", "true"
    )
    expect(
        reservoir.locator('[data-key="level-pool.rating_file"] select')
    ).to_have_value("pond_rating.csv")
    page.locator(NODE.format("R1")).click()
    channel = page.locator('[data-node-form="R1"]')
    expect(
        channel.locator('[data-key="muskingum-cunge.manning_n"] input')
    ).to_have_value("0,035")

    answer = compute(page)
    expected = routed(
        {
            "network_file": str(FIXTURES / "network_flood.json"),
            "inflows_file": str(FIXTURES / "network_inflows.csv"),
        },
        [str(FIXTURES)],
    )
    expect(page.locator('[data-tile="peak"] .v')).to_have_text(
        f"{polish(expected['OUT']['peak_m3s'], 1)} m³/s"
    )
    # The network went inline with the files' tables in its nodes, as Hydrolog reads
    # them: D's storage-outflow table, each subcatchment's column of the inflows file
    sent = answer.request.post_data_json or {}
    assert sorted(sent) == ["include_schematic", "network"]
    assert sent["include_schematic"] is True
    nodes = {node["id"]: node for node in sent["network"]["nodes"]}
    rating = load_rating(rating_file=FIXTURES / "pond_rating.csv")
    assert "rating_file" not in nodes["D"]
    assert nodes["D"]["storage_m3"] == rating.storage_m3.tolist()
    assert nodes["D"]["outflow_m3_per_s"] == rating.outflow_m3_per_s.tolist()
    assert rating.stage_m is not None
    assert nodes["D"]["stage_m"] == rating.stage_m.tolist()
    inflows = read_table(FIXTURES / "network_inflows.csv")
    for node, column in (("A", "A"), ("B", "tributary_B")):
        hydrograph = table_hydrograph(inflows, None, column)
        assert "value_column" not in nodes[node]
        assert nodes[node]["times_min"] == hydrograph.times_min.tolist()
        assert nodes[node]["discharge_m3s"] == hydrograph.discharge_m3s.tolist()
    assert private_calls(urls) == []


def test_keys_choose_nodes_and_a_new_method_marks_the_result_stale(tab: Tab) -> None:
    page = open_section(tab)
    compute(page)

    page.locator(NODE.format("J1")).focus()
    page.keyboard.press("Enter")
    expect(page.locator(NODE.format("J1"))).to_have_attribute("aria-pressed", "true")
    expect(page.locator('[data-node-form="J1"]')).to_have_attribute(
        "data-kind", "junction"
    )
    page.locator(NODE.format("R_A")).focus()
    page.keyboard.press(" ")
    expect(page).to_have_url(re.compile(r"#network/R_A$"))
    form = page.locator('[data-node-form="R_A"]')
    expect(form.locator('[data-key="lag.lag_min"] input')).to_have_value("25")

    form.locator('[data-key="#method"] select').select_option("muskingum")
    expect(form.locator('[data-key="lag.lag_min"]')).to_have_count(0)
    form.locator('[data-key="muskingum.k_min"] input').fill("30")
    form.locator('[data-key="muskingum.x"] input').fill("0,2")
    expect(page.locator(BADGE)).to_have_attribute("data-state", "stale")
    expect(page.locator('[data-stale="true"]')).to_be_visible()

    sent = (compute(page).request.post_data_json or {})["network"]
    expect(page.locator('[data-stale="true"]')).to_have_count(0)
    reach = next(node for node in sent["nodes"] if node["id"] == "R_A")
    x, y = library(example_network_document())[0]["R_A"]
    assert reach == {
        "id": "R_A",
        "type": "reach",
        "from": ["A"],
        "method": "muskingum",
        "k_min": 30,
        "x": 0.2,
        "position": {"x": x, "y": y},
    }


def test_the_svg_and_the_network_document_export(tab: Tab) -> None:
    page = open_section(tab)
    open_part(page, 'section[data-section="network"]', "exports")
    with page.expect_download() as saved:
        page.locator('[data-export="json-network"]').click()
    assert saved.value.suggested_filename == "hydrolog_network_example.json"
    document = json.loads(Path(saved.value.path()).read_text(encoding="utf-8"))
    example = example_network_document()
    assert document == as_written(with_cells(example, library(example)[0]))

    answer = compute(page)
    with page.expect_download() as drawing:
        page.locator('[data-export="svg"]').click()
    svg = Path(drawing.value.path()).read_text(encoding="utf-8")
    assert svg.lstrip().startswith("<svg")
    assert svg == answer.json()["result"]["schematic_svg"]
    assert drawing.value.suggested_filename == "hydrolog_network-schematic_example.svg"


def test_a_nodes_csv_is_the_table_route_network_writes(
    tab: Tab, tmp_path: Path
) -> None:
    """The CSV of a node, written in the page, is the table that ``route network
    --output-dir`` writes for the network sent (csv_with_attribution: the columns, the
    numbers in Python's shortest exact form, the providers' lines in the two trailing
    columns), so it stays a hand-off to a hydraulic model and to the ``route``
    commands."""
    lines = provider_lines()["imgw"]
    path = tmp_path / "network.json"
    document = {**example_network_document(), **lines}
    path.write_text(json.dumps(document), encoding="utf-8")
    tab.open("#network")
    page = tab.page
    load_network(page, path)
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    sent = compute(page).request.post_data_json or {}
    assert set(lines["attribution"]) <= set(sent["attribution"])
    written = tmp_path / "out"
    options = {key: value for key, value in sent.items() if key != "include_schematic"}
    options["output_dir"] = str(written)
    TOOL.run_command("route network", options)
    open_part(page, 'section[data-section="network"]', "exports")
    for node in ("C", "R_J1", "OUT"):
        page.locator(NODE.format(node)).click()
        with page.expect_download() as saved:
            page.locator('[data-export="csv-node"]').click()
        name = f"hydrolog_node-hydrograph_{node}.csv"
        assert saved.value.suggested_filename == name
        table = Path(saved.value.path()).read_text(encoding="utf-8")
        assert table == (written / name).read_text(encoding="utf-8")
    assert table.splitlines()[0] == "time_min,discharge_m3s,attribution,terms_notice"


def test_the_files_are_named_after_the_network_file(tab: Tab, tmp_path: Path) -> None:
    """Sieć names its files `hydrolog_<content>_<network>` (Nogat DEV-19.21): the
    network file's name in lower-case ASCII, a node's id as it is; a document it saved
    keeps its name when it is opened and saved again."""
    page = open_section(tab)
    named = tmp_path / "Kamiennik Dopływ.json"
    named.write_text(json.dumps(example_network_document()), encoding="utf-8")
    reopen(page, named)
    compute(page)
    page.locator(NODE.format("C")).click()
    open_part(page, 'section[data-section="network"]', "exports")
    names = {}
    for export in ("csv-node", "csv-all", "json-network", "json-result"):
        with page.expect_download() as saved:
            page.locator(f'[data-export="{export}"]').click()
        names[export] = saved.value.suggested_filename
    assert names == {
        "csv-node": "hydrolog_node-hydrograph_kamiennik-doplyw_C.csv",
        "csv-all": "hydrolog_network-nodes_kamiennik-doplyw.csv",
        "json-network": "hydrolog_network_kamiennik-doplyw.json",
        "json-result": "hydrolog_network-result_kamiennik-doplyw.json",
    }

    with page.expect_download() as saved:
        page.get_by_role("button", name="Zapisz sieć").click()
    first = tmp_path / saved.value.suggested_filename
    saved.value.save_as(first)
    assert first.name == "hydrolog_network_kamiennik-doplyw.json"
    reopen(page, first)
    with page.expect_download() as again:
        page.get_by_role("button", name="Zapisz sieć").click()
    assert again.value.suggested_filename == "hydrolog_network_kamiennik-doplyw.json"


def reopen(page: Page, path: Path) -> None:
    """Close the open network with „Wyczyść” and open the network file ``path``."""
    page.locator('section[data-section="network"]').get_by_role(
        "button", name="Wyczyść"
    ).click()
    expect(page.locator("svg.schem")).to_have_count(0)
    load_network(page, path)
    expect(page.locator("svg.schem g.node")).to_have_count(8)


def test_a_dragged_node_keeps_its_cell_after_a_reload_and_in_a_saved_file(
    tab: Tab, tmp_path: Path
) -> None:
    page = open_section(tab)
    compute(page)
    cells = library(example_network_document())[0]
    x, y = cells["C"]

    # A press that moves less than 4 px is a click; a longer one drags the node by
    # whole cells, and the edges follow rule D as the library draws the new cells
    drag(page, "C", (0, 1))
    moved = {**cells, "C": (x, y + 1)}
    expect(page.locator(NODE.format("C"))).to_have_attribute("data-y", str(y + 1))
    expect(page.locator(SAID)).to_have_text("Przesunięto C.")
    assert canvas_cells(page) == moved
    assert (
        canvas_routes(page) == library(with_cells(example_network_document(), moved))[1]
    )
    expect(page.locator(NODE.format("C"))).not_to_have_attribute(
        "transform", re.compile(".")
    )
    # A taken cell refuses the drop
    drag(page, "B", (0, 1))
    expect(page.locator(SAID)).to_have_text(
        "Nie można przesunąć B: to pole zajmuje R_A."
    )
    assert canvas_cells(page) == moved
    # A move is no change of the data: the result stays current
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    expect(page.locator('[data-stale="true"]')).to_have_count(0)

    page.reload()
    expect(page.locator(NODE.format("C"))).to_have_attribute("data-y", str(y + 1))
    assert canvas_cells(page) == moved

    with page.expect_download() as saved:
        page.get_by_role("button", name="Zapisz sieć").click()
    saved.value.save_as(tmp_path / "network.json")
    document = json.loads((tmp_path / "network.json").read_text(encoding="utf-8"))
    assert document == as_written(with_cells(example_network_document(), moved))
    page.locator('section[data-section="network"]').get_by_role(
        "button", name="Wyczyść"
    ).click()
    expect(page.locator("svg.schem")).to_have_count(0)
    load_network(page, tmp_path / "network.json")
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    assert canvas_cells(page) == moved
    expect(page.locator('[data-canvas="provisional"]')).to_have_count(0)


def test_uporzadkuj_brings_back_hydrologs_layout(tab: Tab) -> None:
    page = open_section(tab)
    cells = library(example_network_document())[0]
    drag(page, "C", (1, 1))
    drag(page, "A", (0, -1))
    expect(page.locator(NODE.format("A"))).to_have_attribute(
        "data-y", str(cells["A"][1] - 1)
    )
    assert canvas_cells(page) != cells

    page.get_by_role("button", name="Uporządkuj").click()
    expect(page.locator(SAID)).to_have_text(
        "Uporządkowano schemat: węzły stoją tak, jak układa je Hydrolog."
    )
    assert canvas_cells(page) == cells
    # The section keeps its state by an effect after the next frame, later on a slower
    # runner: the reload waits for the cells to be kept
    page.wait_for_function(KEPT, arg=cells)
    page.reload()
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    assert canvas_cells(page) == cells


def test_the_keys_go_between_nodes_move_them_and_zoom_without_a_mouse(
    tab: Tab,
) -> None:
    page = open_section(tab)
    cells = library(example_network_document())[0]
    canvas = page.locator("svg.schem")
    expect(canvas).to_have_attribute("aria-describedby", re.compile("."))
    focused = "() => document.activeElement.dataset.node"

    # One stop in the tab order (the chosen node); the arrows go to the nearest node
    page.locator(NODE.format("OUT")).focus()
    expect(page.locator(NODE.format("OUT"))).to_have_attribute("tabindex", "0")
    expect(page.locator(NODE.format("J2"))).to_have_attribute("tabindex", "-1")
    for key, node in [("ArrowUp", "J2"), ("ArrowUp", "R_J1"), ("ArrowRight", "C")]:
        page.keyboard.press(key)
        assert page.evaluate(focused) == node
    page.keyboard.press("Enter")
    expect(page.locator(NODE.format("C"))).to_have_attribute("aria-pressed", "true")
    expect(page.locator('[data-node-form="C"]')).to_be_visible()
    # Enter on a subcatchment takes the focus to its panel's first step; on the canvas
    # again, Space chooses and stays
    panel = page.locator('section[data-section="network"] .view-panel.detail')
    expect(panel.locator('[data-step="watershed"] > summary')).to_be_focused()
    page.locator(NODE.format("C")).focus()
    page.keyboard.press(" ")
    assert page.evaluate(focused) == "C"

    # Shift with an arrow moves the node one cell; a taken cell refuses
    x, y = cells["C"]
    page.keyboard.press("Shift+ArrowRight")
    expect(page.locator(NODE.format("C"))).to_have_attribute("data-y", str(y + 1))
    expect(page.locator(SAID)).to_have_text("Przesunięto C w prawo.")
    assert page.evaluate(focused) == "C"
    page.keyboard.press("Shift+ArrowLeft")
    page.keyboard.press("Shift+ArrowLeft")
    expect(page.locator(SAID)).to_have_text(
        "Nie można przesunąć C: to pole zajmuje R_J1."
    )
    assert canvas_cells(page) == cells
    page.keyboard.press("Shift+ArrowDown")
    expect(page.locator(NODE.format("C"))).to_have_attribute("data-x", str(x + 1))

    # The zoom: „+” and „−” step through the levels from the fitted scale (the panel of
    # C narrows the canvas), „Dopasuj” fits the picture again
    expect(canvas).to_have_attribute("data-zoom", "fit")
    width = float(canvas.get_attribute("width") or 0)
    fitted = page.evaluate("() => document.querySelector('svg.schem').getScreenCTM().a")
    levels = page.evaluate(
        "async () => (await import('./src/sections/network/editor/canvas.js')).ZOOMS"
    )
    up = next(level for level in levels if level > fitted * 1.01)
    page.keyboard.press("+")
    expect(canvas).to_have_attribute("data-zoom", str(up))
    assert float(canvas.get_attribute("width") or 0) == round(width * up)
    down = levels[levels.index(up) - 2]
    page.keyboard.press("-")
    page.keyboard.press("-")
    expect(canvas).to_have_attribute("data-zoom", str(down))
    expect(page.locator(SAID)).to_have_text(f"Powiększenie {round(down * 100)} %.")
    page.keyboard.press("?")
    expect(page.locator('[data-canvas="keys-list"]')).to_be_visible()
    expect(page.locator('[data-canvas="keys-list"]')).to_contain_text(
        "Shift + strzałka"
    )
    page.keyboard.press("Escape")
    expect(page.locator('[data-canvas="keys-list"]')).to_be_hidden()
    assert page.evaluate(focused) == "C"
    # The tools come before the picture: „Skróty”, then „Dopasuj”
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Shift+Tab")
    assert page.evaluate("() => document.activeElement.dataset.canvas") == "fit"
    page.keyboard.press("Enter")
    expect(canvas).to_have_attribute("data-zoom", "fit")


def test_przesun_and_a_click_move_the_chosen_node_without_a_drag(tab: Tab) -> None:
    page = open_section(tab)
    cells = library(example_network_document())[0]
    move = page.get_by_role("button", name="Przesuń")
    page.locator(NODE.format("B")).click()
    move.click()
    expect(page.locator('[data-canvas="prompt"]')).to_have_text(
        "Kliknij wolne pole, na które ma przejść B; Esc przerywa."
    )
    expect(page.get_by_role("button", name="Przerwij")).to_have_attribute(
        "aria-pressed", "true"
    )
    # A taken cell: the move waits for a free one
    page.mouse.click(*screen_point(page, "B", (0, 1)))
    expect(page.locator(SAID)).to_have_text(
        "Nie można przesunąć B: to pole zajmuje R_A."
    )
    page.mouse.click(*screen_point(page, "B", (0, -1)))
    expect(page.locator(SAID)).to_have_text("Przesunięto B.")
    expect(page.locator('[data-canvas="prompt"]')).to_have_count(0)
    x, y = cells["B"]
    assert canvas_cells(page) == {**cells, "B": (x, y - 1)}
    # Esc ends the move without one
    move.click()
    page.keyboard.press("Escape")
    expect(page.locator('[data-canvas="prompt"]')).to_have_count(0)
    expect(page.locator(SAID)).to_have_text("Przerwano przesuwanie B.")


def test_a_network_with_incomplete_nodes_opens_at_hydrologs_layout(
    tab: Tab, tmp_path: Path
) -> None:
    example = example_network_document()
    incomplete = {
        **example,
        "nodes": [
            {key: value for key, value in node.items() if key != "lag_min"}
            for node in example["nodes"]
        ],
    }
    (tmp_path / "network.json").write_text(json.dumps(incomplete), encoding="utf-8")
    tab.open("#network")
    page = tab.page
    watch_drawn(page)
    load_network(page, tmp_path / "network.json")
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    # The layout of the structure alone, R_A's missing lag notwithstanding, from the
    # first picture on: no provisional rows before it
    assert first_drawn(page) == library(example)[0]
    assert canvas_cells(page) == library(example)[0]
    expect(page.locator('[data-canvas="provisional"]')).to_have_count(0)
    tidy = page.get_by_role("button", name="Uporządkuj", exact=True)
    expect(tidy).to_be_enabled()
    expect(tidy).to_have_attribute(
        "title",
        "Ustaw węzły tak, jak układa je Hydrolog (route schematic --structure-only)",
    )


def test_a_structural_problem_stands_in_provisional_rows_until_mended(
    tab: Tab, tmp_path: Path
) -> None:
    example = example_network_document()
    # B is listed by nobody: J1 takes R_A alone
    broken = {
        **example,
        "nodes": [
            {**node, "from": ["R_A"]} if node["id"] == "J1" else node
            for node in example["nodes"]
        ],
    }
    (tmp_path / "network.json").write_text(json.dumps(broken), encoding="utf-8")
    tab.open("#network")
    page = tab.page
    load_network(page, tmp_path / "network.json")
    expect(page.locator('[data-canvas="provisional"]')).to_be_visible()
    expect(
        page.locator('[data-list="problems"] li[data-problem="disconnected_node"]')
    ).to_contain_text("B")
    tidy = page.get_by_role("button", name="Uporządkuj", exact=True)
    expect(tidy).to_be_disabled()
    expect(tidy).to_have_attribute(
        "title",
        "Uporządkuj działa, gdy budowa sieci nie ma problemów (lista „Problemy sieci”"
        " nad schematem); dane węzłów nie są potrzebne",
    )

    # B → J1 by „Węzeł…” and „Połącz z…”: the structure is the guide's again
    page.locator(NODE.format("B")).click()
    page.get_by_role("button", name="Węzeł…").click()
    page.locator('[data-canvas-menu] [data-item="link"]').click()
    page.locator(NODE.format("J1")).click()
    expect(page.locator(SAID)).to_have_text("Połączono B → J1.")
    expect(page.locator('[data-list="problems"] li')).to_have_count(0)
    expect(page.locator('[data-canvas="provisional"]')).to_have_count(0)
    expect(tidy).to_be_enabled()
    tidy.click()
    expect(page.locator(SAID)).to_have_text(
        "Uporządkowano schemat: węzły stoją tak, jak układa je Hydrolog."
    )
    assert canvas_cells(page) == library(example)[0]


def test_inputs_stored_before_the_canvas_are_laid_out_like_a_file(tab: Tab) -> None:
    page = open_section(tab)
    page.evaluate(
        """() => {
          const key = 'hydrolog-gui/network/1';
          const stored = JSON.parse(localStorage.getItem(key));
          delete stored.provisional;
          stored.skeleton = stored.skeleton.map(({position, ...node}) => node);
          localStorage.setItem(key, JSON.stringify(stored));
        }"""
    )
    page.add_init_script(DRAWN)
    page.reload()
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    assert first_drawn(page) == library(example_network_document())[0]
    assert canvas_cells(page) == library(example_network_document())[0]
    expect(page.locator('[data-canvas="provisional"]')).to_have_count(0)


def style_of(element: ElementTree.Element) -> dict[str, str]:
    """Return the declarations of an element's ``style`` attribute."""
    pairs = (
        item.split(":", 1)
        for item in element.get("style", "").split(";")
        if ":" in item
    )
    return {name.strip(): value.strip() for name, value in pairs}


def test_the_png_leaves_out_the_marks_of_editing(tab: Tab) -> None:
    page = open_section(tab)
    expect(page.locator(NODE.format("OUT"))).to_have_attribute("aria-pressed", "true")
    copied = page.evaluate(
        """async () => {
          const { svgText } = await import('./nogat/nogat-chart.js');
          const svg = document.querySelector('svg.schem');
          const fill = (selector) => getComputedStyle(svg.querySelector(selector)).fill;
          return {
            text: svgText(svg).text,
            shown: fill('g.node.sel circle.halo'),
            other: fill('g.node:not(.sel) circle.halo'),
            classes: svg.getAttribute('class'),
          };
        }"""
    )
    # The image the PNG is drawn from: the chosen node's halo as every other's, the
    # mark of a drop hidden; the canvas keeps its classes
    copy = ElementTree.fromstring(copied["text"])
    svg = "{http://www.w3.org/2000/svg}"
    halos = {
        group.get("data-node"): style_of(group.findall(f"{svg}circle")[0])["fill"]
        for group in copy.iter(f"{svg}g")
        if group.get("data-node")
    }
    marker = next(
        group for group in copy.iter(f"{svg}g") if "drop-cell" in group.get("class", "")
    )
    assert copied["shown"] != copied["other"]
    assert halos["OUT"] == copied["other"]
    assert set(halos.values()) == {copied["other"]}
    assert style_of(marker)["display"] == "none"
    assert "nogat-chart-exporting" not in copied["classes"]


def test_a_phone_in_the_dark_theme_shows_the_schematic(new_tab: Any) -> None:
    tab = new_tab(width=390, height=844, theme="dark")
    page = open_section(tab)
    expect(page.locator("svg.schem")).to_be_visible()
    assert page.evaluate(SIDEWAYS) == []
    # The chosen node (the outlet) moves by „Przesuń” and a tap on a free cell
    x, y = library(example_network_document())[0]["OUT"]
    page.get_by_role("button", name="Przesuń").click()
    page.mouse.click(*screen_point(page, "OUT", (0, -1)))
    expect(page.locator(NODE.format("OUT"))).to_have_attribute("data-y", str(y - 1))
    assert page.evaluate(SIDEWAYS) == []
    # A subcatchment chosen shows its panel's sheet; its settings stay in „Dane”
    page.locator(NODE.format("B")).click()
    expect(
        page.locator('section[data-section="network"] .view-panel.detail')
    ).to_be_visible()
    expect(page.locator('[data-node-form="B"]')).to_be_attached()
    assert page.evaluate(SIDEWAYS) == []


def test_a_reach_refused_at_its_step_takes_a_typed_lag_or_a_storage(tab: Tab) -> None:
    page = open_section(tab)
    error = page.locator('section[data-section="network"] [data-error="run"]')
    form = page.locator('[data-node-form="R_A"]')

    def refuse() -> None:
        # 100 sub-reaches of K = 60 min are outside the window of the network's step
        page.locator(NODE.format("R_A")).focus()
        page.keyboard.press(" ")
        form.locator('[data-key="#method"] select').select_option("muskingum")
        form.locator('[data-key="muskingum.k_min"] input').fill("60")
        form.locator('[data-key="muskingum.x"] input').fill("0,2")
        form.locator('[data-key="muskingum.subreaches"] input').fill("100")
        page.get_by_role("button", name="Oblicz sieć").click()
        expect(page.locator(BADGE)).to_have_attribute("data-state", "error")

    refuse()
    expect(error.locator("li")).to_contain_text(
        "Węzeł R_A: krok czasowy jest za długi dla parametrów tej metody. Krok czasowy "
        "sieci jest w kroku 1 „Sieć”, w polu „Krok czasowy”"
    )
    # The error gives no travel time: the lag is typed
    lag = error.locator('[data-fix-action="lag"]')
    expect(lag).to_have_text("Zamień na opóźnienie (lag)")
    expect(lag).to_be_disabled()
    error.locator('[data-fix-field="lag_min"]').fill("0")
    expect(lag).to_be_disabled()
    error.locator('[data-fix-field="lag_min"]').fill("12,5")
    with page.expect_response(lambda answer: ROUTE in answer.url) as answered:
        lag.click()
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    sent = (answered.value.request.post_data_json or {})["network"]
    reach = next(node for node in sent["nodes"] if node["id"] == "R_A")
    assert (reach["method"], reach["lag_min"]) == ("lag", 12.5)

    # A storage instead waits for its table in „Dane”
    refuse()
    error.locator('[data-fix-action="level-pool"]').click()
    expect(form.locator('[data-key="#method"] select')).to_have_value("level-pool")
    expect(error).to_have_count(0)
    expect(page.locator(BADGE)).to_have_attribute("data-state", "invalid")
    # The table read from a file is taken in the units of its columns
    table = form.locator(".table-edit")
    table.locator('input[type="file"]').set_input_files(
        {
            "name": "pond.csv",
            "mimeType": "text/csv",
            "buffer": b"storage_m3,outflow_m3s [l/s],stage_m [cm]\n"
            b"0,0,0\n6000,5000,250\n",
        }
    )
    cells = table.locator("tbody tr").nth(1).locator("input")
    expect(cells.nth(0)).to_have_value("6000")
    expect(cells.nth(1)).to_have_value("5")
    expect(cells.nth(2)).to_have_value("2,5")


def test_a_lag_clicked_right_after_a_render_computes_the_fixed_network(
    tab: Tab,
) -> None:
    """A render of the section in the same frame as the click on the lag (a letter typed
    into „Opis sieci”) leaves an effect pending with that render's closure; the click
    still sends the network with the lag, never the refused reach."""
    page = open_section(tab)
    error = page.locator('section[data-section="network"] [data-error="run"]')
    form = page.locator('[data-node-form="R_A"]')
    # 100 sub-reaches of K = 60 min are outside the window of the network's step
    page.locator(NODE.format("R_A")).focus()
    page.keyboard.press(" ")
    form.locator('[data-key="#method"] select').select_option("muskingum")
    form.locator('[data-key="muskingum.k_min"] input').fill("60")
    form.locator('[data-key="muskingum.x"] input').fill("0,2")
    form.locator('[data-key="muskingum.subreaches"] input').fill("100")
    page.get_by_role("button", name="Oblicz sieć").click()
    expect(page.locator(BADGE)).to_have_attribute("data-state", "error")
    error.locator('[data-fix-field="lag_min"]').fill("12,5")
    field = page.get_by_role("textbox", name="Opis sieci description").element_handle()
    lag = error.locator('[data-fix-action="lag"]').element_handle()

    with page.expect_response(lambda answer: ROUTE in answer.url) as answered:
        page.evaluate(TYPE_THEN_CLICK, [field, lag])
    sent = (answered.value.request.post_data_json or {})["network"]
    reach = next(node for node in sent["nodes"] if node["id"] == "R_A")
    assert (reach["method"], reach.get("lag_min")) == ("lag", 12.5)
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
