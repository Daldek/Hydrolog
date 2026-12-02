"""„Kalkulatory” (plan S5, D11, D13, D14) in Chromium.

Against the real server of ``gui_server``, with the Kamiennik watershed in the store
(``useStore("watershed")``, which Hydrogram zlewni sets): the comparison runs ``tc
watershed`` once per method and lists the six methods with their range words, coloured
by Hydrolog's notices, with the shell loop of the calls; „Użyj w Hydrogramie zlewni”
routes the chosen method to Hydrogram. The list holds sixteen calculators; a calculator
is the catalog's form filled from the watershed, and its call and result are the CLI's.
"""

import contextlib
import io
import json
import re
import shlex
from collections.abc import Callable

from playwright.sync_api import Page, Response, expect

from hydrolog.catalog import format_command, run_command
from hydrolog.cli.main import main
from tests.e2e.conftest import KAMIENNIK, Tab, seed_hydrograph
from tests.e2e.test_commands import options_sent

SECTION = 'section[data-section="calculators"]'
RIGHT = f"{SECTION} .view-panel.right"
TC = "/api/v1/tc/watershed"
"""The comparison's runs of ``tc watershed``, one per method (a ``POST``)."""
METHODS = ["kirpich", "nrcs", "giandotti", "faa", "kerby", "kerby_kirpich"]
WORDS = {
    "kirpich": "poza zakresem",
    "nrcs": "poza zakresem",
    "giandotti": "poza zakresem",
    "faa": "nie dla zlewni",
    "kerby": "nie dla zlewni",
    "kerby_kirpich": "w zakresie",
}
"""The range words for Kamiennik: Hydrolog's notices and the overland flow."""


def open_section(tab: Tab, path: str = "") -> Page:
    """Open the section (at ``path``) with the Kamiennik watershed in the store.

    Hydrogram zlewni, mounted with the shell, holds the guide's worked example (stored
    with ``seed_hydrograph``, SCS chosen, as „Użyj w Hydrogramie zlewni” needs) and
    writes its watershed into the store; the store is set here only after its first
    result is shown, so that write cannot follow and change the data of a comparison.
    """
    seed_hydrograph(tab)
    tab.open(f"#calculators{path}")
    page = tab.page
    expect(page.locator(f"{SECTION} .cmd-list .cmd-item")).to_have_count(16)
    expect(
        page.locator('section[data-section="hydrograph"] [data-kpi="q"] .v')
    ).to_have_text(re.compile(r"^57,90\s*m³/s$"))
    page.evaluate(
        "async (ws) => (await import('./src/store.js')).setStore('watershed', ws)",
        KAMIENNIK,
    )
    expect(page.locator(f"{SECTION} .kc-watershed").first).to_have_attribute(
        "data-watershed", str(KAMIENNIK["name"])
    )
    return page


def compute(page: Page) -> None:
    """Press „Oblicz” of the panel Dane."""
    page.locator(f"{SECTION} .panel-foot .btn.primary").click()


def compares(method: str) -> Callable[[Response], bool]:
    """Return whether an answer is the comparison's run of ``method``."""
    return lambda response: (
        TC in response.url
        and (response.request.post_data_json or {}).get("method") == method
    )


def test_the_tc_comparison_lists_six_methods_with_their_range_words(tab: Tab) -> None:
    page = open_section(tab)
    expect(page.locator(".crumb-context")).to_have_text(
        f"Porównanie metod tc · {KAMIENNIK['name']}"
    )
    with page.expect_response(compares("giandotti")) as answer:
        compute(page)
    assert answer.value.request.post_data_json == {
        "watershed": KAMIENNIK,
        "method": "giandotti",
    }

    rows = page.locator(f"{RIGHT} .dtable tbody tr")
    expect(rows).to_have_count(6)
    for index, method in enumerate(METHODS):
        expected = run_command(
            "tc watershed", {"watershed": KAMIENNIK, "method": method}
        ).to_dict()
        row = rows.nth(index)
        expect(row.locator(".row-sub").first).to_have_text(method)
        expect(row.locator(".badge")).to_have_text(WORDS[method])
        tc = f"{expected['result']['tc_min']:.1f}".replace(".", ",")
        expect(row.locator("td").first).to_have_text(tc)
        expect(row.locator("td").last).to_have_text(str(len(expected["notices"])))
    expect(rows.first.locator(".kc-range")).to_have_text(
        "A = 37,22 poza 0,005–0,45 km²; L = 15,88 poza 0,10668–1,2192 km;"
        " S = 0,0114 poza 0,025–0,1"
    )
    expect(rows.nth(2).locator(".kc-range")).to_have_text(
        "A = 37,22 poza 170–70\u00a0000 km²"
    )
    expect(rows.nth(3).locator(".kc-range")).to_have_text(
        "tylko spływ powierzchniowy, L 0,3 km"
    )

    # The bars: the watershed's methods by tc, then those of the overland flow; the
    # method Hydrogram zlewni computes with (Kirpich on its first visit) is marked
    bars = page.locator(f"{SECTION} .view-center .chart rect.hbar")
    expect(bars).to_have_count(6)
    names = page.locator(f"{SECTION} .view-center .chart .bar-sub").all_text_contents()
    assert names == ["kirpich", "kerby_kirpich", "giandotti", "nrcs", "faa", "kerby"]
    classes = bars.evaluate_all(
        "rects => rects.map((rect) => rect.getAttribute('class'))"
    )
    assert classes == [
        "hbar warn used",
        "hbar ok",
        "hbar warn",
        "hbar warn",
        "hbar bad",
        "hbar bad",
    ]

    # Hydrolog's notices in Polish, once each; the loop of the calls
    notices = page.locator(f'{RIGHT} .notes li[data-code="outside_applicability"]')
    expect(notices).to_have_count(7)
    expect(notices.first).to_contain_text(
        "kirpich: area_km2 = 37,22 poza zakresem stosowania od 0,005 do 0,45."
    )
    loop = page.locator(f"{RIGHT} .kc-loop pre")
    expect(loop).to_have_text(
        re.compile(
            r"^for m in kirpich nrcs giandotti faa kerby kerby_kirpich; do\n"
            r"  hydrolog tc watershed"
        )
    )
    expect(loop).to_contain_text('--method "$m"')
    # The comparison's CSV is named by Nogat DEV-19.21
    with page.expect_download() as saved:
        page.locator(f"{RIGHT} button", has_text="CSV").first.click()
    assert saved.value.suggested_filename == "hydrolog_tc-comparison.csv"

    # The chosen method goes to Hydrogram zlewni, which computes with it (the mockup's
    # run); back in Kalkulatory it is the one marked
    rows.nth(1).get_by_role("button", name="NRCS (NEH 630)", exact=True).click()
    expect(rows.nth(1)).to_have_class(re.compile(r"\bsel\b"))
    page.get_by_role("button", name="Użyj w Hydrogramie zlewni").click()
    page.wait_for_function("location.hash.startsWith('#hydrograph')")
    hydrograph = 'section[data-section="hydrograph"]'
    expect(page.locator(f"{hydrograph} #hg-tc_method")).to_have_value("nrcs")
    expect(
        page.locator(f'{hydrograph} .view-panel.right [data-kpi="q"] .v')
    ).to_have_text(re.compile(r"^41,66\s*m³/s$"))
    page.go_back()
    expect(bars.nth(3)).to_have_attribute("class", "hbar warn used")
    expect(bars.first).to_have_attribute("class", "hbar warn")


def test_a_method_left_out_and_an_overland_field_changed_make_the_result_stale(
    tab: Tab,
) -> None:
    page = open_section(tab)
    compute(page)
    expect(page.locator(".topbar .badge.status")).to_have_attribute("data-state", "ok")
    page.locator(f"{SECTION} .kc-compare").get_by_label("Kerby", exact=True).uncheck()
    expect(page.locator(".topbar .badge.status")).to_have_attribute(
        "data-state", "stale"
    )
    page.locator(f"{SECTION} #kc-retardance").fill("0")
    expect(page.locator(f'{SECTION} [data-option="retardance"] .err')).to_contain_text(
        "exclusive_minimum"
    )
    expect(page.locator(f"{SECTION} .panel-foot .btn.primary")).to_be_disabled()
    page.locator(f"{SECTION} #kc-retardance").fill("0,6")
    with page.expect_response(compares("kerby_kirpich")) as answer:
        compute(page)
    body = answer.value.request.post_data_json
    assert isinstance(body, dict)
    assert body["watershed"]["retardance"] == 0.6
    expect(page.locator(f"{RIGHT} .dtable tbody tr")).to_have_count(5)


def test_the_list_filters_and_routes_the_calculators(tab: Tab) -> None:
    page = open_section(tab)
    items = page.locator(f"{SECTION} .cmd-list .cmd-item")
    page.locator(f"{SECTION} .cmd-tools select").select_option("uh")
    expect(items).to_have_count(4)
    page.locator(f"{SECTION} .cmd-tools select").select_option("")
    page.locator(f"{SECTION} .cmd-tools").get_by_role("searchbox").fill("LUTZ")
    expect(items).to_have_count(1)
    expect(items).to_have_attribute("data-calculator", "uh nash")
    items.first.get_by_role("button").click()
    assert page.evaluate("location.hash") == "#calculators/uh/nash"
    form = page.locator(f"{SECTION} .cmd-form")
    expect(form.locator(".cmd-head code")).to_have_text("uh nash")
    # Lutz from the watershed: the pane of Lutz, filled with its fields (L of the
    # longest flow path and J the equal-area slope of its profile, as `hydrograph
    # generate` estimates n and K)
    expect(form.locator('.one-of [role="radio"][aria-checked="true"]')).to_have_text(
        "Lutz"
    )
    for name, text in {
        "lutz_length_km": "15,88",
        "lutz_centroid_length_km": "6,76",
        "lutz_slope_m_per_m": "0,00848",
    }.items():
        expect(form.locator(f'[data-option="{name}"] input')).to_have_value(text)


def test_a_calculators_call_and_result_are_the_clis(tab: Tab) -> None:
    page = open_section(tab, "/tc/giandotti")
    form = page.locator(f"{SECTION} .cmd-form")
    # What tc watershed derives from the watershed: the area, the channel, the relief
    expect(form.locator('[data-option="area_km2"] input')).to_have_value("37,22")
    expect(form.locator('[data-option="length_km"] input')).to_have_value("14,78")
    expect(form.locator('[data-option="elevation_diff_m"] input')).to_have_value(
        "105,9"
    )
    with page.expect_response(
        lambda response: "/api/v1/tc/giandotti" in response.url
    ) as answer:
        compute(page)
    response: Response = answer.value
    # Its options are scalars: a GET with them in the query
    assert response.request.method == "GET"
    options = options_sent(response.request)
    assert options == {"area_km2": 37.22, "length_km": 14.78, "elevation_diff_m": 105.9}
    shown = page.locator(f"{RIGHT} .cli pre")
    expect(shown).to_have_text(re.compile(r"^hydrolog tc giandotti"))
    line = (shown.text_content() or "").replace(" \\\n  ", " ")
    assert line == format_command("tc giandotti", options)

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main([*shlex.split(line)[1:], "--json"])
    assert code == 0
    cli = json.loads(out.getvalue())
    assert cli["result"] == response.json()["result"]
    expect(page.locator(f'{RIGHT} .kpi[data-key="tc_min"] .v')).to_have_text(
        "339,4 min"
    )
    expect(page.locator(".topbar .badge.status")).to_have_attribute("data-state", "ok")
