"""The network's rainfall first in „Sieć i trasowanie”.

„Nowa sieć” opens step 1 with the name, the description, the network's time
step and „Opad sieci” (Hydrogram zlewni's step 2, a design hyetograph at first), and the
empty canvas says to give that rainfall first. An Euler II storm takes its typed
depth-duration curve: the document gets the curve (``depth_duration_mm``) with its depth
at the duration as ``total_mm``, computes, and opens again from the saved file with that
curve; without the curve its field asks for it. A network the browser kept with a source
of rainfall of earlier versions opens with „Hietogram” and no depth. A subcatchment made
from rainfall in a network without a rainfall („Brak”) is the problem „Brak opadu” of
its node, and „Oblicz sieć” sends nothing until the network has a rainfall. Every
section mounted with Sieć's network open, a subcatchment chosen (its panel beside
„Dane”), keeps the page's ids unique.
"""

import json
import re
from pathlib import Path

from playwright.sync_api import Page, Request, expect

from tests.e2e.conftest import Tab, input_text, load_network
from tests.e2e.test_network import BADGE, NODE, ROUTE, compute, open_section
from tests.e2e.test_network_editor import (
    PANEL,
    SECTION,
    drag_link,
    drop,
    said,
    start,
    type_node,
)

STEP = f'{SECTION} [data-step="network"]'
RAIN = f'{STEP} [data-rain-part="net"]'
STORED = "hydrolog-gui/network/1"
CURVE = {"5": 8, "15": 14.5, "30": 20, "60": 26.25, "120": 33}
"""A depth-duration curve [mm] by duration [min]: h(60) = 26.25 mm, h(120) = 33 mm."""
# The parts of step 1 in the order of the page: the name, the description, the time step
# and the network's rainfall
ORDER = """() => {
  const step = document.querySelector(
    'section[data-section="network"] [data-step="network"]');
  const parts = ['[data-key="name"]', '[data-field="description"]',
                 '[data-field="timestep_min"]', '[data-rain-part="net"]'];
  const found = parts.map((part) => step.querySelectorAll(part));
  const counts = found.map((list) => list.length);
  const ordered = found.every((list, at) => at === 0
    || (found[at - 1][0].compareDocumentPosition(list[0])
        & Node.DOCUMENT_POSITION_FOLLOWING));
  return {counts, ordered};
}"""
DUPLICATES = """() => {
  const seen = new Map();
  for (const element of document.querySelectorAll('[id]')) {
    seen.set(element.id, (seen.get(element.id) || 0) + 1);
  }
  return [...seen].filter(([, count]) => count > 1).map(([id]) => id).sort();
}"""


def requests_to(page: Page, path: str) -> list[Request]:
    """Return the list the page's requests to ``path`` are appended to from now on."""
    found: list[Request] = []

    def keep(request: Request) -> None:
        if path in request.url:
            found.append(request)

    page.on("request", keep)
    return found


def test_a_new_network_opens_at_its_rainfall(tab: Tab) -> None:
    page = start(tab)
    assert page.evaluate(ORDER) == {"counts": [1, 1, 1, 1], "ordered": True}
    rain = page.locator(RAIN)
    expect(rain).to_be_visible()
    expect(rain.locator("h4")).to_contain_text("Opad sieci")
    sources = rain.locator('[aria-labelledby="net-rain-source-label"]')
    expect(sources.get_by_role("radio")).to_have_text(
        ["Brak", "Hietogram", "Własna seria"]
    )
    expect(sources.locator('[aria-checked="true"]')).to_have_text("Hietogram")
    # The network's time step only: „Opad sieci” has none of its own
    expect(page.locator(f'{STEP} [data-field="timestep_min"]')).to_have_count(1)
    expect(page.locator('[data-canvas="empty"]')).to_contain_text(
        "Najpierw podaj opad sieci w kroku 1 „Sieć”"
    )


def test_a_network_kept_with_a_source_of_earlier_versions_asks_for_the_depth(
    tab: Tab,
) -> None:
    page = start(tab)
    page.locator("#net-total_mm").fill("33")
    page.locator("#net-duration_min").fill("120")
    page.wait_for_function(
        "(key) => JSON.parse(localStorage.getItem(key))?.network?.duration_min"
        " === '120'",
        arg=STORED,
    )
    page.evaluate(
        """(key) => {
          const kept = JSON.parse(localStorage.getItem(key));
          kept.network.rain_source = 'atlas';
          kept.network.atlas_duration_min = '720';
          localStorage.setItem(key, JSON.stringify(kept));
        }""",
        STORED,
    )
    page.reload()
    rain = page.locator(RAIN)
    expect(
        rain.locator('[aria-labelledby="net-rain-source-label"] [aria-checked="true"]')
    ).to_have_text("Hietogram")
    expect(page.locator("#net-total_mm")).to_have_value("")
    expect(rain.locator("h4 .meta")).to_have_text("brak danych")


def test_a_typed_euler_ii_writes_its_curve_and_opens_again_with_it(
    tab: Tab, tmp_path: Path
) -> None:
    page = open_section(tab)
    rain = page.locator(RAIN)
    shapes = rain.locator('[aria-labelledby="net-shape-label"]')
    curve = page.locator("#net-depth_duration_mm")
    rain.get_by_role("radio", name="Hietogram", exact=True).click()
    page.locator("#net-total_mm").fill("")
    page.locator("#net-duration_min").fill("60")
    shapes.get_by_role("radio", name="Euler II", exact=True).click()
    curve.fill("\n".join(f"{d}; {input_text(h)}" for d, h in CURVE.items()))
    expect(rain.locator('[data-field="depth_duration_mm"] .aux')).to_have_text(
        "5 czasów trwania, od 5 min do 2 h"
    )
    expect(rain.locator("h4 .meta")).to_have_text("26,3 mm · 1 h")
    expect(rain.locator('[data-field="peak_position"]')).to_have_count(0)
    # The document's rainfall: the curve and its depth at the duration
    storm = {
        "kind": "design",
        "hyetograph_type": "euler_ii",
        "total_mm": 26.25,
        "duration_min": 60,
        "depth_duration_mm": CURVE,
    }
    sent = (compute(page).request.post_data_json or {})["network"]
    assert sent["rainfall"] == storm
    peak = page.locator('[data-tiles="network"] [data-tile="peak"] .v').inner_text()

    # Saved, cleared and opened again: Euler II with the file's curve, which computes
    # the same network
    with page.expect_download() as saved:
        page.get_by_role("button", name="Zapisz sieć").click()
    saved.value.save_as(tmp_path / "network.json")
    document = json.loads((tmp_path / "network.json").read_text(encoding="utf-8"))
    assert document["rainfall"] == storm
    page.locator(SECTION).get_by_role("button", name="Wyczyść").click()
    expect(page.locator("svg.schem")).to_have_count(0)
    load_network(page, tmp_path / "network.json")
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    expect(rain.get_by_role("radio", name="Hietogram", exact=True)).to_have_attribute(
        "aria-checked", "true"
    )
    expect(shapes.get_by_role("radio", name="Euler II", exact=True)).to_have_attribute(
        "aria-checked", "true"
    )
    expect(rain.locator('[data-field="depth_duration_mm"] .aux')).to_have_text(
        "5 czasów trwania, od 5 min do 2 h"
    )
    sent = (compute(page).request.post_data_json or {})["network"]
    assert sent["rainfall"] == storm
    expect(page.locator('[data-tiles="network"] [data-tile="peak"] .v')).to_have_text(
        peak
    )

    # Without its curve the file still opens as it is; the field asks for the curve and
    # „Oblicz sieć” sends nothing
    del document["rainfall"]["depth_duration_mm"]
    (tmp_path / "bez-krzywej.json").write_text(json.dumps(document), encoding="utf-8")
    page.locator(SECTION).get_by_role("button", name="Wyczyść").click()
    load_network(page, tmp_path / "bez-krzywej.json")
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    expect(curve).to_have_value("")
    runs = requests_to(page, ROUTE)
    page.get_by_role("button", name="Oblicz sieć").click()
    expect(rain.locator('[data-field="depth_duration_mm"] .err')).to_contain_text(
        "· required"
    )
    expect(page.locator(BADGE)).to_have_attribute("data-state", "invalid")
    page.wait_for_timeout(500)
    assert runs == []


def test_a_subcatchment_without_any_rainfall_is_a_problem_of_its_node(
    tab: Tab,
) -> None:
    page = start(tab)
    page.locator(RAIN).get_by_role("radio", name="Brak", exact=True).click()
    expect(page.locator(f'{RAIN} [data-rain="none"]')).to_be_visible()
    drop(page, "outlet", (1, 0))
    said(page, "Dodano OUT (wylot).")
    drop(page, "subcatchment", (0, 0))
    said(page, "Dodano Z1 (zlewnia).")
    drag_link(page, "Z1", "OUT")
    said(page, "Połączono Z1 → OUT.")
    # The guide's C takes the network's rainfall: all its values given, none is missing
    type_node(page, "C", "Z1", "mouse")
    item = page.locator('[data-list="problems"] li[data-node="Z1"]')
    expect(item).to_have_count(1)
    expect(item).to_have_attribute("data-problem", "missing_field")
    expect(item).to_contain_text(
        "Z1: Brak opadu: ustaw opad sieci w kroku 1 albo własny opad zlewni"
    )
    expect(page.locator(NODE.format("Z1"))).to_have_class(re.compile(r"\bwrong\b"))
    # The node's „Jak w sieci” in its panel points at step 1
    expect(page.locator(f'{PANEL} [data-goto="network-rain"]')).to_be_visible()
    # „Oblicz sieć” sends nothing
    runs = requests_to(page, ROUTE)
    page.get_by_role("button", name="Oblicz sieć").click()
    expect(page.locator(BADGE)).to_have_attribute("data-state", "invalid")
    expect(page.locator(BADGE)).to_contain_text("Z1 · rainfall")
    page.wait_for_timeout(500)
    assert runs == []
    # The network's rainfall mends it, and the network computes
    rain = page.locator(RAIN)
    rain.get_by_role("radio", name="Hietogram", exact=True).click()
    rain.get_by_role("radio", name="Blokowy", exact=True).click()
    page.locator("#net-total_mm").fill("30")
    page.locator("#net-duration_min").fill("60")
    expect(page.locator('[data-list="problems"]')).to_have_count(0)
    expect(page.locator(NODE.format("Z1"))).not_to_have_class(re.compile(r"\bwrong\b"))
    with page.expect_response(lambda answer: ROUTE in answer.url):
        page.get_by_role("button", name="Oblicz sieć").click()
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    assert len(runs) == 1


def test_every_section_with_the_network_open_keeps_ids_unique(tab: Tab) -> None:
    page = start(tab)
    expect(page.locator(RAIN)).to_be_visible()
    assert page.evaluate(DUPLICATES) == []
    # A subcatchment chosen: its panel with Hydrogram's steps beside „Opad sieci”, and
    # Hydrogram zlewni's own steps mounted
    drop(page, "subcatchment", (0, 0))
    said(page, "Dodano Z1 (zlewnia).")
    page.locator(NODE.format("Z1")).click()
    expect(page.locator('[data-node-form="Z1"]')).to_be_visible()
    expect(page.locator(f"{PANEL} #sn-rain-source-label")).to_be_visible()
    hydrograph = page.locator('section[data-section="hydrograph"]')
    expect(hydrograph.locator("#hg-rain-source-label")).to_be_attached()
    assert page.evaluate(DUPLICATES) == []
