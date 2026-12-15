"""The addresses of releases before 0.11.1 and of the statistics Statystyk took over in
0.14.0 (Nogat ECO-108), in Chromium.

An old section id of the hash opens its section and the address then shows the new id,
without a history entry for the old one; Back and Forward go between the new ones. The
old path of a command, ``precip/hietogram``, opens ``precip hyetograph``, and the path
of each of Hydrolog's statistics that Statystyk took over (``stats/mann-kendall``…;
Hydrolog 0.15.0 has no command of that name) opens its replacement (``statystyk series
trend``) at its address (``series/trend``); the inputs kept of such a statistic open as
its replacement's and those of the meteorological ones, which Meteorolog took over, are
dropped. The inputs a person kept under a section's old storage key open under the new
key, which „Wyczyść” removes. Every old id of the guide scrolls to its part and the
address shows the new id, also through the old folder ``instrukcja/``, which answers
``308`` and keeps the fragment, at the root and under a host's prefix.
"""

import json
import re
from collections.abc import Callable

import pytest
from playwright.sync_api import expect

from tests.e2e.conftest import Tab, load_network, seed_hydrograph

SECTION = 'section.section[data-section="{}"]'
COMMANDS = SECTION.format("commands")
HEAD = f"{COMMANDS} .cmd-form .cmd-head code"
NETWORK_KEY = "hydrolog-gui/network/1"
OLD_NETWORK_KEY = "hydrolog-gui/siec/1"
COMMANDS_KEY = "hydrolog-gui/commands/1"
MOVED = [
    ("stats daily", "statystyk aggregate daily"),
    ("stats duration-curve", "statystyk series duration-curve"),
    ("stats flood-frequency", "statystyk series frequency"),
    ("stats harmonics", "statystyk series harmonics"),
    ("stats homogeneity", "statystyk series homogeneity"),
    ("stats mann-kendall", "statystyk series trend"),
    ("stats monthly", "statystyk aggregate monthly"),
    ("stats seasonality", "statystyk series seasonality"),
    ("stats threshold-events", "statystyk series threshold-events"),
]
"""Hydrolog's statistics that Statystyk took over in 0.14.0, each with its replacement
(ADR-0081)."""
KEYS = """() => Object.keys(localStorage)
  .filter((key) => /^hydrolog-gui\\/(siec|network)\\//.test(key)).sort()"""
# Each old id of the guide in turn: the address shows its new id, the part is on screen
GUIDE_ALIASES = """async () => {
  const { ANCHOR_ALIASES } = await import('./guide.js');
  const frame = () => new Promise((resolve) => requestAnimationFrame(() => resolve()));
  const wrong = [];
  for (const [old, id] of Object.entries(ANCHOR_ALIASES)) {
    location.hash = old;
    await frame();
    await frame();
    const part = document.getElementById(id);
    const top = part ? part.getBoundingClientRect().top : NaN;
    if (location.hash !== `#${id}` || !(top >= 0 && top < innerHeight)) {
      wrong.push([old, location.hash, top]);
    }
  }
  return { count: Object.keys(ANCHOR_ALIASES).length, wrong };
}"""


@pytest.mark.parametrize(
    ("old", "new", "section"),
    [
        ("#hydrogram", "#hydrograph", "hydrograph"),
        ("#siec", "#network", "network"),
        ("#statystyka", "#statistics", "statistics"),
        ("#kalkulatory", "#calculators", "calculators"),
        ("#polecenia", "#commands", "commands"),
        ("#polecenia/uh/nash", "#commands/uh/nash", "commands"),
        ("#kalkulatory/porownanie-tc", "#calculators/tc-comparison", "calculators"),
        ("#statistics", "#statistics", "statistics"),  # Obserwator's link
        # the command's old name (Test 15), under the section's new and old ids
        ("#commands/precip/hietogram", "#commands/precip/hyetograph", "commands"),
        ("#polecenia/precip/hietogram", "#commands/precip/hyetograph", "commands"),
        (
            "#kalkulatory/precip/hietogram",
            "#calculators/precip/hyetograph",
            "calculators",
        ),
    ],
)
def test_an_old_hash_opens_its_section_and_the_address_shows_the_new_one(
    tab: Tab, old: str, new: str, section: str
) -> None:
    tab.open(old)
    page = tab.page
    expect(page.locator(SECTION.format(section))).to_be_visible()
    expect(page).to_have_url(tab.base + new)
    if new == "#commands/uh/nash":
        expect(
            page.locator(f'{SECTION.format(section)} [data-option="n"]')
        ).to_be_visible()
    if new == "#calculators/tc-comparison":
        expect(page.locator("nav.crumbs strong")).to_have_text("Porównanie metod tc")
    if new.endswith("/precip/hyetograph"):
        expect(
            page.locator(f'{SECTION.format(section)} [data-option="hyetograph_type"]')
        ).to_be_visible()
    # No history entry holds the old address: Back leaves the page
    page.go_back()
    assert old not in page.url or old == new


def test_an_old_route_of_a_tc_method_and_of_a_node_open_what_they_opened(
    tab: Tab,
) -> None:
    seed_hydrograph(tab)
    tab.open("#hydrogram/tc_method/kirpich")
    page = tab.page
    expect(page).to_have_url(tab.base + "#hydrograph")
    expect(page.locator(f"{SECTION.format('hydrograph')} #hg-tc_method")).to_have_value(
        "kirpich"
    )

    page.evaluate("() => { location.hash = '#siec'; }")
    expect(page).to_have_url(tab.base + "#network")
    load_network(page)
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    page.evaluate("() => { location.hash = '#siec/C'; }")
    expect(page).to_have_url(tab.base + "#network/C")
    expect(page.locator('svg.schem g.node[data-node="C"]')).to_have_attribute(
        "aria-pressed", "true"
    )


def test_back_and_forward_go_between_the_new_hashes(tab: Tab) -> None:
    tab.open("#siec")
    page = tab.page
    expect(page).to_have_url(tab.base + "#network")
    page.locator('nav.rail .rail-item[data-section="statistics"]').click()
    expect(page).to_have_url(tab.base + "#statistics")
    page.go_back()
    expect(page).to_have_url(tab.base + "#network")
    expect(page.locator(SECTION.format("network"))).to_be_visible()
    page.go_forward()
    expect(page).to_have_url(tab.base + "#statistics")
    expect(page.locator(SECTION.format("statistics"))).to_be_visible()


@pytest.mark.parametrize(("old", "replacement"), MOVED, ids=[old for old, _ in MOVED])
def test_the_address_of_a_moved_statistic_opens_its_replacement(
    tab: Tab, old: str, replacement: str
) -> None:
    old_hash = "#commands/" + old.replace(" ", "/")
    new_hash = "#commands/" + replacement.removeprefix("statystyk ").replace(" ", "/")
    tab.open(old_hash)
    page = tab.page
    expect(page.locator(HEAD)).to_have_text(replacement)
    expect(page).to_have_url(tab.base + new_hash)
    chosen = page.locator(f"{COMMANDS} .cmd-item button[aria-current]")
    expect(chosen).to_have_count(1)
    expect(chosen.locator("xpath=..")).to_have_attribute("data-command", replacement)
    # No history entry holds the old address: Back leaves the page
    page.go_back()
    assert old_hash not in page.url


def test_kept_inputs_of_a_moved_statistic_open_as_its_replacements(tab: Tab) -> None:
    # A browser that kept the trend test chosen, its values and SPI's, before 0.14.0
    kept = {
        "command": "stats mann-kendall",
        "group": "meteo",
        "query": "",
        "values": {
            "stats mann-kendall": {"values": "312; 287,5; 401,2; 355,9"},
            "meteo spi": {"scale_months": "3"},
            "uh nash": {"n": "3"},
        },
    }
    seeded = json.dumps(json.dumps(kept))
    tab.page.add_init_script(
        "try { if (!sessionStorage.getItem('hydrolog-test/seeded')) {"
        f" localStorage.setItem({json.dumps(COMMANDS_KEY)}, {seeded});"
        " sessionStorage.setItem('hydrolog-test/seeded', '1'); } } catch (error) {}"
    )
    tab.open("#commands")
    page = tab.page
    expect(page.locator(HEAD)).to_have_text("statystyk series trend")
    values = page.locator(f'{COMMANDS} .cmd-form [data-option="values"] textarea')
    expect(values).to_have_value("312; 287,5; 401,2; 355,9")
    # Stored as the replacement's; SPI's inputs and its group are gone
    stored = page.evaluate(
        "(key) => JSON.parse(localStorage.getItem(key))", COMMANDS_KEY
    )
    assert stored["command"] == "statystyk series trend"
    assert stored["group"] == ""
    assert set(stored["values"]) == {"statystyk series trend", "uh nash"}


def test_inputs_kept_under_an_old_key_open_under_the_new_one_until_cleared(
    new_tab: Callable[..., Tab],
) -> None:
    # The guide's network as the page stores it
    first = new_tab()
    first.open("#network")
    load_network(first.page)
    expect(first.page.locator("svg.schem g.node")).to_have_count(8)
    stored = first.page.evaluate("(key) => localStorage.getItem(key)", NETWORK_KEY)
    assert stored

    # A browser that kept it under Sieć's key before 0.11.1
    tab = new_tab()
    tab.page.add_init_script(
        "try { if (!sessionStorage.getItem('hydrolog-test/seeded')) {"
        f" localStorage.setItem({json.dumps(OLD_NETWORK_KEY)}, {json.dumps(stored)});"
        " sessionStorage.setItem('hydrolog-test/seeded', '1'); } } catch (error) {}"
    )
    tab.open("#siec")
    page = tab.page
    expect(page.locator("svg.schem g.node")).to_have_count(8)
    assert page.evaluate(KEYS) == [NETWORK_KEY]
    stored_now = page.evaluate("(key) => localStorage.getItem(key)", NETWORK_KEY)
    assert json.loads(stored_now)["skeleton"] == json.loads(stored)["skeleton"]

    section = page.locator(SECTION.format("network"))
    hint = section.locator('[data-empty="network"]')
    question = page.locator('dialog[data-confirm="clear"][open]')
    section.get_by_role("button", name="Wyczyść").click()
    expect(hint.or_(question)).to_be_visible()
    if question.is_visible():  # the network's layout moved since it was stored
        question.get_by_role("button", name="Wyczyść").click()
    expect(hint).to_be_visible()
    expect(page.locator("svg.schem")).to_have_count(0)
    assert page.evaluate(KEYS) == []
    page.reload()
    expect(hint).to_be_visible()


@pytest.mark.parametrize("prefixed", [False, True], ids=["root", "prefix"])
def test_every_old_id_of_the_guide_shows_its_part_and_the_new_id(
    new_tab: Callable[..., Tab], prefixed: bool
) -> None:
    tab = new_tab(prefixed=prefixed)
    # The old folder answers 308 to the guide, the fragment kept, and the alias shows
    tab.open("instrukcja/#slowniczek")
    page = tab.page
    expect(page).to_have_url(tab.base + "guide/#glossary")
    expect(page.locator("#glossary")).to_be_in_viewport()

    got = page.evaluate(GUIDE_ALIASES)
    assert got["count"] == 87
    assert got["wrong"] == []
    # The guide's examples by their old addresses
    for old, new in [
        (
            "instrukcja/przyklady/siec.json",
            "guide/examples/hydrolog_network_example.json",
        ),
        (
            "instrukcja/przyklady/stacja.csv",
            "guide/examples/hydrolog_station-series_example.csv",
        ),
    ]:
        answer = page.request.get(tab.base + old)
        assert answer.ok
        assert answer.url == tab.base + new
    assert re.search(r"/guide/$", page.request.get(tab.base + "instrukcja").url)
