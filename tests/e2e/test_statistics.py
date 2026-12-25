"""„Statystyka przepływów” in Chromium.

Against the real server of ``gui_server``, the page a client of ``hydrolog server`` and
of Statystyk's server beside it (Nogat ECO-108):
a first visit (inputs stored by version 2 are not read) has no series, shows every
distribution by L-moments and sends nothing, a hint names what to load and links the
guide's worked example; „Wyczyść” returns there. The panel's links to the other
analyses of a series open them in „Wszystkie polecenia”, Hydrolog's at ``stats/…`` and
Statystyk's at their own addresses (``series/trend``). A file is read in the browser as
Statystyk reads ``input_file`` and every run sends its series inline (``values``, the
``dates`` of a daily series, the file's lines as ``attribution``), never a file: with
the annual maxima of 1998 to 2023 (``tests/fixtures/maksima_roczne.csv``, those years
of ``annual_maxima.csv``) read and T = 100 highlighted, the section runs Statystyk's
``series frequency`` on ``statystyk/api/v1`` by itself (no „Oblicz”: every change of the
inputs sent runs again 250 ms later, a display-only choice does not) with every
distribution by every fit method, giving what Statystyk gives for that file: the GEV „Q
1% 324,9 m³/s” (L-moments, shown at first), the KZGW notice in Polish, the probability
plot, the density and distribution-function charts (one curve per combination shown, a
rug and the empirical points of the maxima) and the ranked maxima with their years; the
call shown, ``statystyk series frequency``, names the file with its column, as the
person runs it. The file stays in the browser over a reload; a store of before, which
named a file of the server's session, asks for it again. „Rozkłady” and „Metody
estymacji” only choose the
combinations shown, stored and without a request: a method added draws its curves in
its line style (maximum likelihood dashed) and the best shown, the lowest AIC, becomes
the active one; a distribution taken away hides its curves. A notice of a fit outside
its support names its combination and shows only while that is shown. The
distributions table has a row per combination shown with its method. A combination
ticked „W tabeli kwantyli” adds its column of quantiles to the quantile table and the
CSV; every row can leave it, the best one too, leaving a note and a CSV of the periods
and probabilities; a new result ticks the best one alone again. A click on a row of
the distributions table (or Enter on it) makes that combination the active one: the
tiles, the full curve of the three charts and „Do porównania” follow it, the other
curves dimmed, until a new result. The axis ranges follow the result alone: neither
the active combination nor the filters move them, and the density's frame ignores the
spikes at a distribution's bound (a Weibull's of shape 0.40 on twelve maxima by least
squares, clipped at it; the GEV by maximum likelihood stays inside the frame).
No period is highlighted at first („brak”): no highlighted tile or row, no marked
quantile on the charts and „Do porównania” off until one is chosen, the choice stored.
A daily series takes its date column from its header and sends its dates; the guide's
station file (``hydrolog_station-series_example.csv``, Q with missing days) and a file
with its providers' lines give the result, the notices and the lines Statystyk gives
reading them; a file read gives the result of the same values pasted; a file Statystyk
would refuse says why and runs nothing; pasted maxima run as ``values``; „Do
porównania” hands the stressed quantile to the store. „Jednorodność ciągu” runs
Statystyk's ``series homogeneity`` on the same series: the guide's pasted maxima pass
the three tests, split by their positions; a
file with a step after 2010 fails them, with the split and Pettitt's change point in
years (its year column sent as ``years``) and the notice in Polish. A station's series
handed off by Archiwista (``hydrolog-series/1``, ADR-0020) opens here with „Wczytaj z
Archiwisty” as the section's file, its hand-off read as Hydrolog reads it: annual
maxima with their years, so the run shows its range and the homogeneity tests split by
year, daily values with their dates (also under the host's prefix) and one ``POST
api/stats/station``; annual minima are refused. No request of the section goes
elsewhere than ``api/v1`` (Hydrolog's catalog), ``statystyk/api/v1`` (the runs),
``api/terms`` and the daily totals; none reaches a route of ``stats`` or ``meteo``
that Statystyk or Meteorolog took over (``REMOVED_ROUTE``).
"""

import csv
import json
import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import Locator, Page, Request, Response, expect
from statystyk import TOOL

from hydrolog._attribution import Attribution, csv_with_attribution
from tests.e2e.conftest import Tab, open_part

COMMAND = "series frequency"
"""Statystyk's command of the section, ``statystyk series frequency``."""
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
GUIDE = Path(__file__).resolve().parents[2] / "src/hydrolog/gui/web/guide/index.html"
MAXIMA = FIXTURES / "maksima_roczne.csv"
STATION = (
    Path(__file__).resolve().parents[2]
    / "src/hydrolog/gui/web/guide/examples/hydrolog_station-series_example.csv"
)
"""The guide's station file: five years of daily H, Q and T, Q with gaps."""
SECTION = 'section[data-section="statistics"]'
RIGHT = f"{SECTION} .view-panel.right"
BADGE = ".topbar .badge.status"
CALC = f"{SECTION} .panel-foot [data-calc]"
HOMOGENEITY = f'{RIGHT} [data-part="homogeneity"]'
PROBABILITY = f"{SECTION} .view-center .st-chart svg.nogat-chart-svg"
DENSITY = f'{SECTION} .view-center [data-chart="density"] svg.nogat-chart-svg'
DISTRIBUTION = f'{SECTION} .view-center [data-chart="distribution"] svg.nogat-chart-svg'
CHARTS = [PROBABILITY, DENSITY, DISTRIBUTION]
STORED = "() => JSON.parse(localStorage.getItem('hydrolog-gui/statistics/1'))"
DEFAULT_PERIODS = [2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 500.0, 1000.0]
NAMES = {
    "gev": "GEV",
    "log_normal": "log-normalny",
    "pearson3": "Pearson III",
    "weibull": "Weibull",
}
NBSP = "\u00a0"
ENDS = ("_m3s", "_ci95_lower_m3s", "_ci95_upper_m3s")
"""The CSV columns of a combination: its quantiles and the ends of its 95 % interval."""
CURVES_FIRST = 100 / 99.5
"""The first return period of the curves' run (p 99,5 %): it tells that run apart."""


def bracket(fit: dict[str, Any], period: float) -> str:
    """Return the tile's interval of ``fit`` at ``period``: "[201,2–560,8]"."""
    (entry,) = fit["intervals"]
    at = fit["return_periods"].index(period)
    low, high = (
        f"{entry[end][at]:.1f}".replace(".", ",") for end in ("ci_lower", "ci_upper")
    )
    return f"[{low}–{high}]"


def shown_fits(
    result: dict[str, Any],
    methods: tuple[str, ...] = ("l_moments",),
    names: tuple[str, ...] = tuple(NAMES),
) -> list[dict[str, Any]]:
    """Return the fits of ``result`` the filters show, in its order (by AIC)."""
    return [
        fit
        for fit in result["distributions"]
        if fit["fit_method"] in methods and fit["distribution_name"] in names
    ]


def lowest_aic(fits: list[dict[str, Any]]) -> dict[str, Any]:
    """Return the fit of the lowest AIC (none ranks last), the first of a tie."""
    return min(fits, key=lambda fit: math.inf if fit["aic"] is None else fit["aic"])


def key(fit: dict[str, Any]) -> str:
    """Return the key of a fit's combination: ``gev/l_moments``."""
    return f"{fit['distribution_name']}/{fit['fit_method']}"


def channel_of(request: Request) -> str | None:
    """Return the run channel of a request of the section: ``statistics`` the tables,
    ``statistics-curves`` the curves (the dense grid of periods),
    ``statistics-homogeneity`` the homogeneity tests; None for any other request."""
    if request.method != "POST":
        return None
    path = urlsplit(request.url).path
    if path.endswith("/statystyk/api/v1/series/homogeneity"):
        return "statistics-homogeneity"
    if not path.endswith("/statystyk/api/v1/series/frequency"):
        return None
    periods = (request.post_data_json or {}).get("return_periods") or []
    return "statistics-curves" if periods[:1] == [CURVES_FIRST] else "statistics"


# The newest request of each run channel of the section, by page (``visit``)
RUNS: dict[Page, dict[str, Request]] = {}


def visit(tab: Tab) -> Page:
    """Open the section, keeping the newest request of each of its run channels."""
    newest: dict[str, Request] = {}

    def keep(request: Request) -> None:
        channel = channel_of(request)
        if channel:
            newest[channel] = request

    tab.page.on("request", keep)
    RUNS[tab.page] = newest
    tab.open("#statistics")
    return tab.page


def open_section(tab: Tab) -> Page:
    """Open the section, read the maxima of 1998–2023 and wait for their columns."""
    page = visit(tab)
    upload(page, MAXIMA)
    expect(
        page.locator(f'{SECTION} .handoff[data-file="maksima_roczne.csv"]')
    ).to_contain_text("26 wierszy")
    return page


def upload(page: Page, path: Path) -> None:
    """Choose ``path`` with the file field of the series (it is read in the page)."""
    page.locator(
        f'{SECTION} [data-option="input_file"] input[type="file"]'
    ).set_input_files(path)


def compute(page: Page, channel: str = "statistics") -> Response:
    """Wait until the result is the live run of the inputs shown; return that run's
    answer on ``channel`` (the tables; ``statistics-curves`` the curves,
    ``statistics-homogeneity`` the homogeneity tests)."""
    expect(page.locator(CALC)).to_have_attribute("data-calc", "ok")
    answer = RUNS[page][channel].response()
    assert answer is not None
    return answer


def compute_tested(page: Page) -> Response:
    """Wait for the live run; return the answer of its homogeneity tests."""
    return compute(page, "statistics-homogeneity")


def rerun(page: Page, change: Callable[[], None]) -> Response:
    """Make ``change`` of the inputs sent while a result is shown; wait for the run it
    starts and return its answer of the tables."""
    with page.expect_request(lambda request: channel_of(request) == "statistics"):
        change()
    return compute(page)


def test_the_discharges_of_a_file_in_litres_are_analysed_in_cubic_metres(
    tab: Tab, tmp_path: Path
) -> None:
    with MAXIMA.open(encoding="utf-8", newline="") as file:
        rows = list(csv.reader(file))
    column = next(at for at, name in enumerate(rows[0]) if name.startswith("Q"))
    values = [float(row[column].replace(",", ".")) for row in rows[1:]]
    path = tmp_path / "litres.csv"
    path.write_text(
        "Q [l/s]\n" + "".join(f"{value * 1000:.0f}\n" for value in values), "utf-8"
    )
    page = visit(tab)

    upload(page, path)

    options = compute(page).request.post_data_json or {}
    assert options["values"] == pytest.approx(values)
    # The call has the values sent: the file has them in litres
    expect(page.locator(f"{SECTION} .cli pre")).not_to_contain_text("--input-file")


def sent(response: Response) -> dict[str, Any]:
    """Return the options a run sent."""
    options = response.request.post_data_json
    assert isinstance(options, dict)
    return options


def download(page: Page, trigger: Locator) -> tuple[str, bytes]:
    """Click ``trigger``; return the name and the bytes of the download it starts."""
    with page.expect_download() as started:
        trigger.click()
    return started.value.suggested_filename, Path(started.value.path()).read_bytes()


def highlight(page: Page, period: str) -> None:
    """Choose ``period`` („brak” for none) in „Wyróżniony w wynikach”."""
    page.locator(f"{SECTION} .st-chosen").get_by_role(
        "button", name=period, exact=True
    ).click()


def chip(page: Page, name: str, label: str) -> Locator:
    """Return the chip ``label`` of the filter ``name`` (distributions or methods)."""
    return page.locator(f'{SECTION} [data-shown="{name}"]').get_by_role(
        "button", name=label, exact=True
    )


def dashes(curves: Locator) -> list[str]:
    """Return the computed stroke-dasharray of each curve ("none" when solid)."""
    found = curves.evaluate_all(
        "(paths) => paths.map((path) => getComputedStyle(path).strokeDasharray)"
    )
    assert isinstance(found, list)
    return [str(item) for item in found]


def test_a_first_visit_is_empty_and_clearing_returns_there(tab: Tab) -> None:
    posted: list[str] = []
    tab.page.on(
        "request",
        lambda request: (
            posted.append(request.url) if request.method == "POST" else None
        ),
    )
    # The inputs of version 2 (one distribution and one method a run, under the
    # section's id before 0.11.1) are not read
    tab.page.add_init_script(
        "try { localStorage.setItem('hydrolog-gui/statystyka/2', JSON.stringify({"
        "source: 'paste', values: {values: '100; 120; 140', distribution: 'gev',"
        " fit_method: 'mle'}, chosen: 100})); } catch (error) {}"
    )
    page = visit(tab)
    hint = page.locator(f'{SECTION} [data-empty="statistics"]')
    expect(hint).to_contain_text("Wczytaj plik CSV")
    expect(hint.get_by_role("link")).to_have_attribute(
        "href", "guide/#example-statistics"
    )
    # No file: no box naming one, no columns to choose, the file's button alone
    expect(page.locator(f"{SECTION} .handoff[data-file]")).to_have_count(0)
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_count(0)
    expect(page.locator(f"{SECTION} #st-input_file")).to_have_text("Wczytaj plik…")
    # Every distribution shown, by L-moments only; the last method shown stays
    for label in ["GEV", "Log-normalny", "Pearson III", "Weibull"]:
        expect(chip(page, "distributions", label)).to_have_attribute(
            "aria-pressed", "true"
        )
    expect(chip(page, "methods", "L-momenty")).to_have_attribute("aria-pressed", "true")
    expect(chip(page, "methods", "L-momenty")).to_be_disabled()
    for label in ["Największa wiarygodność", "Momenty", "Najmniejsze kwadraty"]:
        expect(chip(page, "methods", label)).to_have_attribute("aria-pressed", "false")
    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Wklej").click()
    expect(page.locator(f"{SECTION} #st-values")).to_have_value("")
    expect(hint).to_contain_text("Wklej co najmniej kilka maksimów")
    assert posted == []  # nothing sent, no run

    # No „Oblicz” and nothing to run: the series typed and emptied says it is required,
    # and nothing is sent
    expect(page.locator(f"{SECTION} .panel-foot .btn.primary")).to_have_count(0)
    expect(page.locator(CALC)).to_have_attribute("data-calc", "idle")
    pasted = page.locator(f"{SECTION} #st-values")
    pasted.fill("x")
    pasted.fill("")
    expect(pasted).to_have_attribute("aria-invalid", "true")
    expect(page.locator(CALC)).to_have_attribute("data-calc", "warn")
    assert posted == []

    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Plik CSV").click()
    upload(page, MAXIMA)
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Qmax")
    page.locator(f"{SECTION} .panel-foot").get_by_role("button", name="Wyczyść").click()
    expect(page.locator(f"{SECTION} .handoff[data-file]")).to_have_count(0)
    expect(hint).to_be_visible()
    page.reload()
    expect(hint).to_be_visible()
    expect(page.locator(f"{SECTION} .handoff[data-file]")).to_have_count(0)


def test_the_other_analyses_of_a_series_open_in_all_commands(tab: Tab) -> None:
    """The panel's links to the other analyses of a series: Hydrolog's low flows and
    characteristic values, Statystyk's trend, homogeneity and aggregates, each at its
    address in „Wszystkie polecenia”."""
    page = visit(tab)
    links = page.locator(f"{SECTION} .st-more a")
    expect(links).to_have_text(
        [
            "low-flow",
            "low-flow-sequences",
            "trend",
            "homogeneity",
            "characteristic",
            "monthly",
            "daily",
        ]
    )
    assert links.evaluate_all("items => items.map((item) => item.title)") == [
        f"Otwórz {command}"
        for command in (
            "stats low-flow",
            "stats low-flow-sequences",
            "statystyk series trend",
            "statystyk series homogeneity",
            "stats characteristic",
            "statystyk aggregate monthly",
            "statystyk aggregate daily",
        )
    ]
    assert links.evaluate_all(
        "items => items.map((item) => item.getAttribute('href'))"
    ) == [
        "#commands/stats/low-flow",
        "#commands/stats/low-flow-sequences",
        "#commands/series/trend",
        "#commands/series/homogeneity",
        "#commands/stats/characteristic",
        "#commands/aggregate/monthly",
        "#commands/aggregate/daily",
    ]
    links.filter(has_text=re.compile(r"^trend$")).click()
    expect(
        page.locator('section[data-section="commands"] .cmd-form .cmd-head code')
    ).to_have_text("statystyk series trend")
    expect(page).to_have_url(tab.base + "#commands/series/trend")


def test_the_maxima_give_the_mockups_gev_quantile_and_the_kzgw_notice(
    tab: Tab,
) -> None:
    page = open_section(tab)
    lines = MAXIMA.read_text(encoding="utf-8").splitlines()
    assert lines[0] == "year,Qmax [m3/s]" and len(lines) == 27
    fixture = (FIXTURES / "annual_maxima.csv").read_text(encoding="utf-8").splitlines()
    assert lines[1:] == [
        line for line in fixture[1:] if 1998 <= int(line.split(",")[0]) <= 2023
    ]
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Qmax")
    highlight(page, "100")

    response = compute(page)
    options = sent(response)
    # The file's values inline, in the file's order; never the file
    assert options == {
        "values": [float(line.split(",")[1]) for line in lines[1:]],
        "distribution": "all",
        "fit_method": "all",
        "return_periods": DEFAULT_PERIODS,
    }
    # What Statystyk gives reading the file itself
    call = {
        "input_file": "maksima_roczne.csv",
        "value_column": "Qmax",
        "distribution": "all",
        "fit_method": "all",
        "return_periods": DEFAULT_PERIODS,
    }
    envelope = response.json()
    expected = TOOL.run_command(COMMAND, {**call, "input_file": str(MAXIMA)}).to_dict()
    assert envelope["result"] == expected["result"]
    assert envelope["notices"] == expected["notices"]

    right = page.locator(RIGHT)
    expect(right.locator('.kpi[data-key="distribution"] .v')).to_have_text("GEV")
    expect(right.locator('.kpi[data-key="q-100"] .k')).to_have_text("Q 1%")
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_have_text("324,9 m³/s")
    expect(right.locator('.kpi[data-key="n_years"] .v')).to_have_text("26 lat")
    kzgw = right.locator('.notes li[data-code="short_record"]')
    expect(kzgw).to_contain_text(
        "Liczba lat w szeregu: 26; KZGW (2017) wymaga co najmniej 30 lat danych"
    )
    expect(kzgw).not_to_contain_text("(EN)")
    expect(right.locator('.dtable tr[aria-current="true"] th')).to_contain_text("GEV")
    expect(right.locator('.kpi[data-key="distribution"] .k')).to_have_text("Najlepszy")
    expect(right.locator(".dtable tr.hl")).to_contain_text("324,9")
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    expect(page.locator(".crumb-context")).to_have_text(
        "maksima_roczne.csv · 26 lat (1998–2023)"
    )

    # The plot: 26 points, four curves of the L-moments (the best one active, the others
    # dimmed), the quantile marked
    chart = page.locator(PROBABILITY)
    expect(chart.locator(".emp circle")).to_have_count(26)
    expect(chart.locator("path.ser")).to_have_count(4)
    expect(chart.locator('path.ser.active[data-series="gev/l_moments"]')).to_have_count(
        1
    )
    expect(chart.locator("path.ser.dim")).to_have_count(3)
    expect(chart.locator(".peak-label")).to_have_text("Q 1% = 324,9 m³/s (GEV)")

    # The density: one curve per distribution, the maxima as a rug on the Q axis; the
    # distribution function: one curve per distribution and the maxima as points
    density = page.locator(DENSITY)
    expect(density.locator("path.ser")).to_have_count(4)
    expect(
        density.locator('path.ser.active[data-series="gev/l_moments"]')
    ).to_have_count(1)
    expect(density.locator("path.ser.dim")).to_have_count(3)
    expect(density.locator('.rug[data-series="maxima"] line')).to_have_count(26)
    distribution = page.locator(DISTRIBUTION)
    expect(distribution.locator("path.ser")).to_have_count(4)
    expect(
        distribution.locator('path.ser.active[data-series="gev/l_moments"]')
    ).to_have_count(1)
    expect(distribution.locator("path.ser.dim")).to_have_count(3)
    expect(distribution.locator(".emp circle")).to_have_count(26)

    # The call names the file with its column, as the person runs it with that file
    shown = right.locator(".cli pre")
    expect(shown).to_have_text(re.compile(r"^statystyk series frequency"))
    line = (shown.text_content() or "").replace(" \\\n  ", " ")
    assert line == TOOL.format_command(COMMAND, call)
    assert TOOL.parse_command(line).options["value_column"] == "Qmax"

    # A change of the inputs sent runs again by itself
    response = rerun(
        page, lambda: page.locator(f"{SECTION} #st-return_periods").fill("10; 100")
    )
    assert sent(response)["return_periods"] == [10.0, 100.0]
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")


def test_one_run_fits_every_combination_and_the_filters_only_show_them(
    tab: Tab,
) -> None:
    page = open_section(tab)
    runs: list[str] = []
    page.on(
        "request",
        lambda request: runs.append(request.url) if channel_of(request) else None,
    )
    highlight(page, "100")
    response = compute(page)
    curves = compute(page, "statistics-curves")
    # Both runs: every distribution by every method, sixteen combinations
    for answer in (response, curves):
        assert {sent(answer)[name] for name in ("distribution", "fit_method")} == {
            "all"
        }
    result = response.json()["result"]
    assert len(result["distributions"]) == 16
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    asked = len(runs)
    right = page.locator(RIGHT)
    subtitle = page.locator(f"{SECTION} .st-chart .card-sub")
    legend = page.locator(f"{SECTION} .st-chart .nogat-chart-legend")

    # At first every distribution by L-moments: four solid curves a chart, a key of the
    # colours and one of the line styles
    for chart in CHARTS:
        curves_drawn = page.locator(chart).locator("path.ser")
        expect(curves_drawn).to_have_count(4)
        expect(page.locator(chart).locator("path.ser.fm-lmom")).to_have_count(4)
        assert dashes(curves_drawn) == ["none"] * 4
    expect(subtitle).to_contain_text("4 rozkłady dopasowane metodą L-momentów")
    expect(legend.locator("span:not(.legend-break)")).to_have_text(
        [
            "Maksima roczne",
            re.compile(r"^przedział ufności 95\s%$"),
            "Rozkłady:",
            "GEV",
            "Log-normalny",
            "Pearson III",
            "Weibull",
            "Metody:",
            "L-momenty",
        ]
    )
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_have_text("324,9 m³/s")
    # A notice per fit outside its support, each naming its combination: only those of
    # the combinations shown
    notices = response.json()["notices"]
    nulls = [fit for fit in result["distributions"] if fit["aic"] is None]
    assert sum(item["code"] == "outside_support" for item in notices) == len(nulls)
    outside = right.locator('.notes li[data-code="outside_support"]')
    expect(outside).to_have_count(sum(fit["aic"] is None for fit in shown_fits(result)))

    # Maximum likelihood added: four dashed curves more, in the line style of its key;
    # the best one shown is now its GEV (the lowest AIC), active with its quantile
    chip(page, "methods", "Największa wiarygodność").click()
    best = lowest_aic(shown_fits(result, ("l_moments", "mle")))
    assert key(best) == "gev/mle"
    for chart in CHARTS:
        expect(page.locator(chart).locator("path.ser")).to_have_count(8)
        dashed = page.locator(chart).locator("path.ser.fm-mle")
        expect(dashed).to_have_count(4)
        assert "none" not in dashes(dashed)
        expect(
            page.locator(chart).locator('path.ser.active[data-series="gev/mle"]')
        ).to_have_count(1)
    swatch = legend.locator("svg.sw-stroke.fm-mle line")
    assert (
        dashes(swatch)
        == dashes(page.locator(PROBABILITY).locator("path.ser.fm-mle"))[:1]
    )
    expect(outside).to_have_count(
        sum(fit["aic"] is None for fit in shown_fits(result, ("l_moments", "mle")))
    )
    expect(legend).to_contain_text("Największa wiarygodność")
    expect(subtitle).to_contain_text(
        "4 rozkłady dopasowane metodami L-momentów i największej wiarygodności"
    )
    expect(page.locator(PROBABILITY).locator(".peak-label")).to_have_text(
        "Q 1% = 307,3 m³/s (GEV, największa wiarygodność)"
    )
    tile = right.locator('.kpi[data-key="distribution"]')
    expect(tile.locator(".k")).to_have_text("Najlepszy")
    expect(tile.locator(".v")).to_have_text("GEV")
    expect(tile.locator(".sub")).to_have_text("największa wiarygodność")
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_have_text("307,3 m³/s")

    # The distributions table: a row per combination shown, its method beside it; the
    # quantile table follows the best one, named with its method
    table = right.get_by_role("region", name="Rozkłady")
    expect(table.locator("thead th").nth(1)).to_have_text("Metoda")
    expect(table.locator("tbody tr")).to_have_count(8)
    expect(table.locator('tbody tr[aria-current="true"] td').first).to_have_text(
        "największa wiarygodność"
    )
    quantiles = right.get_by_role(
        "region", name="Kwantyle: GEV, największa wiarygodność"
    )
    expect(quantiles.locator("tr.hl td").nth(1)).to_have_text("307,3")

    # GEV taken away: its curves go and the best of the others becomes the active one
    chip(page, "distributions", "GEV").click()
    rest = shown_fits(
        result, ("l_moments", "mle"), ("log_normal", "pearson3", "weibull")
    )
    best = lowest_aic(rest)
    for chart in CHARTS:
        expect(page.locator(chart).locator("path.ser")).to_have_count(len(rest))
        expect(
            page.locator(chart).locator('path.ser[data-series^="gev/"]')
        ).to_have_count(0)
        expect(
            page.locator(chart).locator(f'path.ser.active[data-series="{key(best)}"]')
        ).to_have_count(1)
    expect(legend).not_to_contain_text("GEV")
    expect(tile.locator(".v")).to_have_text(NAMES[best["distribution_name"]])

    # Nothing was computed again and the result is not stale; the filters are stored
    assert len(runs) == asked
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    page.wait_for_function(f"() => ({STORED})()?.shown?.distributions?.length === 3")
    assert page.evaluate(STORED)["shown"] == {
        "distributions": ["log_normal", "pearson3", "weibull"],
        "methods": ["l_moments", "mle"],
    }
    page.reload()
    expect(chip(page, "distributions", "GEV")).to_have_attribute(
        "aria-pressed", "false"
    )
    expect(chip(page, "methods", "Największa wiarygodność")).to_have_attribute(
        "aria-pressed", "true"
    )


def test_the_ranked_maxima_carry_their_years(tab: Tab) -> None:
    page = open_section(tab)
    compute(page)
    page.locator(f"{SECTION} .view-bar").get_by_role(
        "radio", name="Maksima roczne"
    ).click()
    rows = page.locator(f"{SECTION} .view-center .dtable tbody tr")
    expect(rows).to_have_count(26)
    expect(rows.first.locator("th, td")).to_have_text(["1", "2006", "315,4", "3,7"])
    expect(rows.nth(16).locator("th, td")).to_have_text(["17", "2022", "123,8", "63,0"])
    expect(rows.last.locator("th, td")).to_have_text(["26", "2020", "81,6", "96,3"])


def test_no_period_is_highlighted_until_one_is_chosen(tab: Tab) -> None:
    page = open_section(tab)
    chips = page.locator(f"{SECTION} .st-chosen button")
    expect(chips.filter(has_text="brak")).to_have_attribute("aria-pressed", "true")
    compute(page)
    right = page.locator(RIGHT)
    charts = [
        page.locator(PROBABILITY),
        page.locator(DENSITY),
        page.locator(DISTRIBUTION),
    ]
    hand = right.get_by_role("button", name="Do porównania")
    open_part(page, SECTION, "exports")

    # „brak”: no highlighted tile or row, no marked quantile, „Do porównania” off
    expect(right.locator(".kpi.hi")).to_have_count(0)
    expect(right.locator('.kpi[data-key="q-100"]')).to_have_count(0)
    expect(right.locator(".dtable tr.hl")).to_have_count(0)
    for chart in charts:
        expect(chart.locator("path.ser")).to_have_count(4)
        expect(chart.locator(".peak-dot, .peak-line, .peak-label")).to_have_count(0)
    expect(hand).to_be_disabled()
    expect(hand).to_have_attribute("title", re.compile("^Wybierz okres"))

    # A period chosen: its tile, its row, its quantile on the probability plot, and it
    # can be handed over; the choice is stored
    highlight(page, "100")
    expect(right.locator('.kpi[data-key="q-100"]')).to_have_class(re.compile(r"\bhi\b"))
    expect(right.locator(".dtable tr.hl th")).to_have_text("100")
    expect(charts[0].locator(".peak-label")).to_have_text("Q 1% = 324,9 m³/s (GEV)")
    expect(hand).to_be_enabled()
    page.reload()
    expect(chips.filter(has_text=re.compile(r"^100$"))).to_have_attribute(
        "aria-pressed", "true"
    )
    # The file stays in the browser over the reload: read once, it runs again by itself
    expect(
        page.locator(f'{SECTION} .handoff[data-file="maksima_roczne.csv"]')
    ).to_contain_text("26 wierszy")
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Qmax")
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_have_text("324,9 m³/s")

    # „brak” again turns it all off
    highlight(page, "brak")
    compute(page)
    open_part(page, SECTION, "exports")
    expect(right.locator(".kpi.hi")).to_have_count(0)
    expect(right.locator(".dtable tr.hl")).to_have_count(0)
    expect(charts[0].locator(".peak-dot, .peak-line, .peak-label")).to_have_count(0)
    expect(hand).to_be_disabled()


def test_ticked_distributions_add_their_quantiles_to_the_table_and_the_csv(
    tab: Tab,
) -> None:
    page = open_section(tab)
    highlight(page, "100")
    result = compute(page).json()["result"]
    # The combinations shown: every distribution by L-moments, the best one first
    fits = shown_fits(result)
    assert fits[0]["distribution_name"] == result["best_distribution"] == "gev"
    right = page.locator(RIGHT)
    boxes = right.get_by_role("checkbox", name=re.compile(r"^W tabeli kwantyli: "))
    expect(boxes).to_have_count(4)
    # Only the best one is ticked at first
    best = right.get_by_role("checkbox", name="W tabeli kwantyli: GEV")
    expect(best).to_be_checked()
    expect(best).to_be_enabled()
    quantiles = right.get_by_role("region", name="Kwantyle: GEV")
    expect(quantiles.locator("thead th")).to_have_text(
        ["T [lata]", "p [%]", "Q GEV [m³/s]"]
    )

    # Ticked third, then second: the columns follow the distributions table
    third, second = fits[2], fits[1]
    for fit in (third, second):
        right.get_by_role(
            "checkbox", name=f"W tabeli kwantyli: {NAMES[fit['distribution_name']]}"
        ).check()
    shown = [fits[0], second, third]
    title = "Kwantyle: " + ", ".join(NAMES[fit["distribution_name"]] for fit in shown)
    expect(
        right.get_by_role("heading", name=re.compile(rf"^{re.escape(title)} "))
    ).to_be_visible()
    quantiles = right.get_by_role("region", name=title)
    expect(quantiles.locator("thead th")).to_have_text(
        ["T [lata]", "p [%]"]
        + [f"Q {NAMES[fit['distribution_name']]} [m³/s]" for fit in shown]
    )
    expect(best).to_be_enabled()
    rows = quantiles.locator("tbody tr")
    expect(rows).to_have_count(len(DEFAULT_PERIODS))
    for index in range(len(DEFAULT_PERIODS)):
        expect(rows.nth(index).locator("td").nth(-2)).to_have_text(
            f"{second['quantiles'][index]:.1f}".replace(".", ",")
        )
    # The highlighted period (T = 100) is still the marked row
    expect(quantiles.locator("tr.hl th")).to_have_text("100")
    expect(quantiles.locator("tr.hl td").nth(1)).to_have_text("324,9")

    open_part(page, SECTION, "exports")
    name, data = download(
        page, right.locator(".export-row button").filter(has_text="CSV")
    )
    assert name == "hydrolog_quantiles_maksima-roczne.csv"
    header, *lines = [line.split(",") for line in data.decode("utf-8").splitlines()]
    # Each combination's quantiles, then the ends of its interval at the level asked
    names = [f"{fit['distribution_name']}_{fit['fit_method']}" for fit in shown]
    assert header == [
        "return_period_years",
        "exceedance_probability",
        *(f"{name}{end}" for name in names for end in ENDS),
    ]
    assert [float(line[0]) for line in lines] == DEFAULT_PERIODS
    for column, fit in enumerate(shown):
        (entry,) = fit["intervals"]
        at = 2 + len(ENDS) * column
        assert [float(line[at]) for line in lines] == fit["quantiles"]
        assert [float(line[at + 1]) for line in lines] == entry["ci_lower"]
        assert [float(line[at + 2]) for line in lines] == entry["ci_upper"]

    # Every row can leave the quantile table, the best one too: a note instead of the
    # columns, and the CSV keeps the periods with their probabilities only
    for fit in shown:
        right.get_by_role(
            "checkbox", name=f"W tabeli kwantyli: {NAMES[fit['distribution_name']]}"
        ).uncheck()
    expect(right.get_by_role("checkbox", checked=True)).to_have_count(0)
    expect(right.get_by_role("region", name=re.compile(r"^Kwantyle"))).to_have_count(0)
    expect(
        right.get_by_text("Żaden wiersz tabeli rozkładów nie jest zaznaczony")
    ).to_be_visible()
    _, data = download(page, right.locator(".export-row button").filter(has_text="CSV"))
    header, *lines = [line.split(",") for line in data.decode("utf-8").splitlines()]
    assert header == ["return_period_years", "exceedance_probability"]
    assert [float(line[0]) for line in lines] == DEFAULT_PERIODS
    assert [float(line[1]) for line in lines] == fits[0]["exceedance_probabilities"]

    # A new result (of other periods) ticks the best one alone again
    rerun(page, lambda: page.locator(f"{SECTION} #st-return_periods").fill("10; 100"))
    expect(right.get_by_role("checkbox", checked=True)).to_have_count(1)
    expect(best).to_be_checked()
    expect(right.get_by_role("region", name="Kwantyle: GEV")).to_be_visible()


def test_a_clicked_row_drives_the_tiles_the_plot_and_the_comparison(tab: Tab) -> None:
    page = open_section(tab)
    highlight(page, "100")
    result = compute(page).json()["result"]
    other = shown_fits(result)[1]
    name = key(other)
    assert name == "log_normal/l_moments" and result["best_distribution"] == "gev"
    q100 = other["quantiles"][other["return_periods"].index(100.0)]
    right = page.locator(RIGHT)
    tile = right.locator('.kpi[data-key="distribution"]')
    chart = page.locator(PROBABILITY)
    shapes = [page.locator(DENSITY), page.locator(DISTRIBUTION)]
    rows = right.get_by_role("region", name="Rozkłady").locator("tbody tr")

    rows.nth(1).locator("th").click()
    expect(tile.locator(".k")).to_have_text("Rozkład")
    expect(tile.locator(".v")).to_have_text("log-normalny")
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_have_text(
        f"{q100:.1f}".replace(".", ",") + " m³/s"
    )
    expect(rows.nth(1)).to_have_attribute("aria-current", "true")
    expect(rows.nth(0)).not_to_have_attribute("aria-current", "true")
    expect(chart.locator(f'path.ser.active[data-series="{name}"]')).to_have_count(1)
    expect(chart.locator('path.ser.dim[data-series="gev/l_moments"]')).to_have_count(1)
    expect(chart.locator("path.ser.dim")).to_have_count(3)
    for shape in shapes:
        expect(shape.locator(f'path.ser.active[data-series="{name}"]')).to_have_count(1)
        expect(
            shape.locator('path.ser.dim[data-series="gev/l_moments"]')
        ).to_have_count(1)
    expect(chart.locator(".peak-label")).to_have_text(
        f"Q 1% = {q100:.1f}".replace(".", ",") + " m³/s (Log-normalny)"
    )

    # A checkbox ticks, it does not make its combination active
    rows.nth(2).get_by_role("checkbox").check()
    expect(rows.nth(1)).to_have_attribute("aria-current", "true")

    # „Do porównania” hands the active combination's quantile, named with its method
    open_part(page, SECTION, "exports")
    right.get_by_role("button", name="Do porównania").click()
    reference = page.evaluate(
        "async () => (await import('./src/store.js')).getStore('reference')"
    )
    assert reference["peak_m3s"] == q100
    assert reference["label"] == "Q 1% (log-normalny, L-momenty)"

    # The keyboard: Enter on a focused row; a new result (of other periods) makes the
    # best one active again
    rows.nth(3).focus()
    page.keyboard.press("Enter")
    expect(tile.locator(".v")).to_have_text("Weibull")
    rerun(page, lambda: page.locator(f"{SECTION} #st-return_periods").fill("10; 100"))
    expect(tile.locator(".k")).to_have_text("Najlepszy")
    expect(tile.locator(".v")).to_have_text("GEV")
    expect(chart.locator('path.ser.active[data-series="gev/l_moments"]')).to_have_count(
        1
    )
    for shape in shapes:
        expect(
            shape.locator('path.ser.active[data-series="gev/l_moments"]')
        ).to_have_count(1)


def test_the_active_combinations_interval_is_a_band_and_brackets_its_tiles(
    tab: Tab,
) -> None:
    page = open_section(tab)
    highlight(page, "100")
    result = compute(page).json()["result"]
    best = shown_fits(result)[0]
    (entry,) = best["intervals"]
    method = (entry["confidence_level"], entry["ci_method"])
    assert method == (0.95, "parametric_bootstrap")
    right = page.locator(RIGHT)
    chart = page.locator(PROBABILITY)
    caption = right.locator(".st-interval")

    # The best one's interval: brackets under its quantiles, a caption naming the level
    # and the method, one band on the probability plot alone, read with the curve at
    # T = 100
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_have_text("324,9 m³/s")
    tile = right.locator('.kpi[data-key="q-100"] .ci')
    expect(tile).to_have_text(bracket(best, 100.0))
    expect(right.locator('.kpi[data-key="q-10"] .ci')).to_have_text(bracket(best, 10.0))
    expect(caption).to_have_text(
        re.compile(
            r"^\[dolna–górna\]: przedział ufności 95\s% \(bootstrap parametryczny\)$"
        )
    )
    expect(chart.locator('path.band.s1[data-series="interval"]')).to_have_count(1)
    for other in (DENSITY, DISTRIBUTION):
        expect(page.locator(other).locator("path.band")).to_have_count(0)
    chart.focus()
    page.keyboard.press("End")
    for _ in range(6):  # the dense grid's 0,1 % back to 1 %
        page.keyboard.press("ArrowLeft")
    live = page.locator(f"{SECTION} .st-chart .nogat-chart-sr")
    expect(live).to_contain_text("T = 100 lat")
    expect(live).to_contain_text(
        f"przedział ufności 95{NBSP}%: {bracket(best, 100.0)[1:-1]}{NBSP}m³/s"
    )

    # Maximum likelihood shown, its GEV the active one: the delta method's interval
    chip(page, "methods", "Największa wiarygodność").click()
    mle = lowest_aic(shown_fits(result, ("l_moments", "mle")))
    assert key(mle) == "gev/mle" and mle["intervals"][0]["ci_method"] == "delta"
    expect(tile).to_have_text(bracket(mle, 100.0))
    expect(caption).to_have_text(re.compile(r"\(metoda delta\)$"))
    expect(chart.locator("path.band")).to_have_count(1)

    # Moments shown: a notice per combination says why it has no interval; one made
    # active shows its quantiles alone, without a caption or a band
    chip(page, "methods", "Momenty").click()
    methods = ("l_moments", "mle", "moments")
    shown = shown_fits(result, methods)
    moments = [fit for fit in shown if fit["fit_method"] == "moments"]
    worded = right.locator('.notes li[data-code="interval_not_computed"]')
    expect(worded).to_have_count(len(moments))
    expect(worded.first).to_contain_text(
        "dla metody momentów i najmniejszych kwadratów przedział ufności nie jest "
        "wyznaczany"
    )
    expect(worded.first).not_to_contain_text("(EN)")
    rows = right.get_by_role("region", name="Rozkłady").locator("tbody tr")
    rows.nth(shown.index(moments[0])).locator("th").click()
    expect(right.locator('.kpi[data-key="q-100"] .v')).to_be_visible()
    expect(right.locator(".kpi .ci")).to_have_count(0)
    expect(caption).to_have_count(0)
    expect(chart.locator("path.band")).to_have_count(0)


def test_a_daily_series_takes_its_date_column(tab: Tab) -> None:
    page = open_section(tab)
    upload(page, FIXTURES / "daily_flows_3y.csv")
    expect(
        page.locator(f'{SECTION} .handoff[data-file="daily_flows_3y.csv"]')
    ).to_contain_text("1096 wierszy, kolumny date, Q [m3/s]")
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Q")
    expect(page.locator(f"{SECTION} #st-date_column")).to_have_value("date")
    response = compute(page)
    # The daily values with their dates, as the file holds them
    rows = [
        line.split(",")
        for line in (FIXTURES / "daily_flows_3y.csv")
        .read_text("utf-8")
        .splitlines()[1:]
    ]
    options = sent(response)
    assert options["dates"] == [day for day, _ in rows]
    assert options["values"] == [float(value) for _, value in rows]
    result = response.json()["result"]
    assert result["hydrological_years"] == [2022, 2023, 2024]
    page.locator(f"{SECTION} .view-bar").get_by_role(
        "radio", name="Maksima roczne"
    ).click()
    years = page.locator(f"{SECTION} .view-center .dtable tbody td.t")
    expect(years).to_have_text(["2024", "2022", "2023"])
    expect(page.locator(f'{RIGHT} .notes li[data-code="small_sample"]')).to_be_visible()


def test_the_guides_station_file_gives_what_statystyk_reads_through_its_api(
    tab: Tab,
) -> None:
    """The acceptance of G4: the guide's station file read from disk, Q chosen, gives
    the flood quantiles, the curves and the homogeneity tests Statystyk gives reading
    that file (its missing days left out with the same notice), and the page asks
    nothing but ``api/v1``, ``statystyk/api/v1``, ``api/terms`` and the daily
    totals."""
    asked: list[str] = []
    tab.page.on(
        "request",
        lambda request: (
            asked.append(urlsplit(request.url).path) if "/api/" in request.url else None
        ),
    )
    page = visit(tab)
    upload(page, STATION)
    station = page.locator(f'{SECTION} .handoff[data-file="{STATION.name}"]')
    expect(station).to_contain_text("1821 wierszy")
    page.locator(f"{SECTION} #st-value_column").select_option("Q")
    tables = compute(page)
    curves = compute(page, "statistics-curves")
    tested = compute_tested(page)
    columns = {"input_file": str(STATION), "value_column": "Q", "date_column": "date"}
    # Every run: the values without the missing days, with their dates; no file
    for answer in (tables, curves, tested):
        options = sent(answer)
        assert not {"input_file", "value_column", "date_column"} & set(options)
        assert len(options["values"]) == len(options["dates"]) == 1821 - 10
    for answer, command in ((tables, COMMAND), (curves, COMMAND)):
        options = sent(answer)
        series = {key: options[key] for key in ("distribution", "fit_method")}
        given = {**columns, **series, "return_periods": options["return_periods"]}
        expected = TOOL.run_command(command, given).to_dict()
        assert answer.json()["result"] == expected["result"]
    expected = TOOL.run_command("series homogeneity", columns).to_dict()
    assert tested.json()["result"] == expected["result"]
    # The notices: Statystyk's for the file, the page's of the missing days it left out
    envelope = tables.json()
    read = TOOL.run_command(
        COMMAND, {**columns, "distribution": "all", "fit_method": "all"}
    ).to_dict()
    (removed,) = [
        item for item in read["notices"] if item["code"] == "missing_values_removed"
    ]
    assert removed["details"] == {
        "missing": 10,
        "total": 1821,
        "first_date": "2021-03-10",
    }
    assert envelope["notices"] == [item for item in read["notices"] if item != removed]
    expect(
        page.locator(f'{RIGHT} .notes li[data-code="missing_values_removed"]')
    ).to_contain_text("Usunięto 10 z 1821 wartości bez danych (pierwsza: 2021-03-10).")
    expect(page.locator(".crumb-context")).to_have_text(
        "hydrolog_station-series_example.csv · 5 lat (2019–2023)"
    )
    # Nothing but the APIs of hydrolog server (its catalog) and of Statystyk (the runs),
    # the deployment and the daily totals
    allowed = r"/(?:statystyk/)?api/v1/.+|/api/terms|/api/stats/[a-z]+"
    assert asked
    assert [path for path in asked if not re.fullmatch(allowed, path)] == []
    assert any(path.startswith("/statystyk/api/v1/series/") for path in asked)


def test_a_file_read_gives_the_result_of_its_values_pasted(tab: Tab) -> None:
    page = open_section(tab)
    highlight(page, "100")
    from_file = compute(page).json()
    values = [line.split(",")[1] for line in MAXIMA.read_text("utf-8").splitlines()[1:]]
    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Wklej").click()
    pasted = rerun(
        page, lambda: page.locator(f"{SECTION} #st-values").fill("; ".join(values))
    )
    assert sent(pasted)["values"] == [float(value) for value in values]
    assert pasted.json()["result"] == from_file["result"]
    expect(page.locator(f'{RIGHT} .kpi[data-key="q-100"] .v')).to_have_text(
        "324,9 m³/s"
    )


def test_a_file_brings_its_providers_lines_to_every_run(
    tab: Tab, tmp_path: Path
) -> None:
    lines = Attribution.of("imgw")
    text = (FIXTURES / "daily_flows_3y.csv").read_text("utf-8")
    path = tmp_path / "raba_dobowe.csv"
    path.write_text(csv_with_attribution(text, lines), encoding="utf-8")
    page = visit(tab)
    upload(page, path)
    # The columns of lines are not data
    expect(
        page.locator(f'{SECTION} .handoff[data-file="raba_dobowe.csv"]')
    ).to_contain_text("kolumny date, Q [m3/s]")
    tables = compute(page)
    given = [*lines.lines, *lines.terms_notice]
    for answer in (tables, compute(page, "statistics-curves"), compute_tested(page)):
        assert sent(answer)["attribution"] == given
    # The envelope carries the lines Statystyk gives for the file it reads
    expected = TOOL.run_command(
        COMMAND,
        {
            "input_file": str(path),
            "value_column": "Q",
            "date_column": "date",
            "distribution": "all",
            "fit_method": "all",
        },
    ).to_dict()
    envelope = tables.json()
    assert envelope["attribution"] == expected["attribution"] == list(lines.lines)
    assert envelope["terms_notice"] == expected["terms_notice"]
    assert envelope["result"] == expected["result"]


def test_a_file_statystyk_refuses_says_why_and_runs_nothing(
    tab: Tab, tmp_path: Path
) -> None:
    runs: list[str] = []
    tab.page.on(
        "request",
        lambda request: runs.append(request.url) if channel_of(request) else None,
    )
    page = visit(tab)
    # A cell of the one column that is no number: said at the value column, with its row
    bad = tmp_path / "zle.csv"
    bad.write_text("Qmax\n120.5\nabc\n130\n", encoding="utf-8")
    upload(page, bad)
    column = page.locator(f'{SECTION} [data-option="value_column"]')
    expect(column.locator(".err")).to_have_text(
        "Wiersz danych 2, kolumna „Qmax”: „abc” nie jest liczbą."
    )
    expect(page.locator(CALC)).to_have_attribute("data-calc", "warn")
    expect(page.locator(BADGE)).to_have_attribute("data-state", "invalid")
    # Bytes that are not UTF-8 (a file saved in Windows-1250): said at the file
    legacy = tmp_path / "przeplywy.csv"
    legacy.write_bytes("rok;Przepływ\n2001;120\n".encode("cp1250"))
    upload(page, legacy)
    box = page.locator(f'{SECTION} .handoff[data-file="przeplywy.csv"]')
    expect(box).to_contain_text(
        "Nie udało się odczytać pliku przeplywy.csv: Plik nie jest tekstem UTF-8"
    )
    expect(page.locator(f'{SECTION} [data-option="input_file"] .err')).to_contain_text(
        "zapisz go jako UTF-8"
    )
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_count(0)
    page.wait_for_timeout(400)  # past the 250 ms of a run that would start
    assert runs == []


def test_a_store_naming_a_session_file_asks_for_it_again(tab: Tab) -> None:
    """A store of before the page read files itself names a file of the server's
    session, which is gone: no file is chosen, a note names it, nothing runs."""
    runs: list[str] = []
    tab.page.on(
        "request",
        lambda request: runs.append(request.url) if channel_of(request) else None,
    )
    stored = {
        "source": "file",
        "values": {
            "input_file": "in/maksima_roczne.csv",
            "value_column": "Qmax",
            "date_column": "",
            "values": "",
            "return_periods": "10; 100",
        },
        "chosen": 100,
        "shown": {"distributions": ["gev"], "methods": ["l_moments"]},
        "axes": {},
    }
    seed = json.dumps(json.dumps(stored))
    tab.page.add_init_script(
        f"localStorage.setItem('hydrolog-gui/statistics/1', {seed});"
    )
    page = visit(tab)
    expect(
        page.locator(f'{SECTION} .handoff[data-file="maksima_roczne.csv"]')
    ).to_have_text(
        "Plik maksima_roczne.csv był w sesji serwera, której już nie ma: strona czyta "
        "teraz pliki w przeglądarce. Wczytaj go ponownie z dysku."
    )
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_count(0)
    expect(page.locator(CALC)).to_have_attribute("data-calc", "idle")
    upgraded = page.evaluate(STORED)
    assert "input_file" not in upgraded["values"]
    assert upgraded["file"] == {
        "name": "maksima_roczne.csv",
        "text": None,
        "why": "session",
    }
    assert (upgraded["values"]["return_periods"], upgraded["chosen"]) == (
        "10; 100",
        100,
    )
    page.wait_for_timeout(400)
    assert runs == []
    # The file read again runs with the periods and the filters kept
    upload(page, MAXIMA)
    options = sent(compute(page))
    assert options["return_periods"] == [10.0, 100.0]
    expect(page.locator(f'{RIGHT} .kpi[data-key="q-100"] .v')).to_have_text(
        "324,9 m³/s"
    )


def test_the_axis_ranges_follow_the_result_alone(tab: Tab) -> None:
    # Twelve maxima on which some combinations have a density spike at a bound (the
    # Weibull by least squares, shape 0.40), the log-normal by L-moments 0,0089 at most
    page = visit(tab)
    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Wklej").click()
    page.locator(f"{SECTION} #st-values").fill(
        "100,9; 148,6; 130; 140,3; 133,4; 87,2; 170,9; 141,1; 315,4; 126; 177,5; 116,9"
    )
    result = compute(page).json()["result"]
    assert lowest_aic(shown_fits(result))["distribution_name"] == "log_normal"
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    density = page.locator(DENSITY)
    expect(
        density.locator('path.ser.active[data-series="log_normal/l_moments"]')
    ).to_have_count(1)
    expect(density.locator("path.ser")).to_have_count(4)

    def ticks() -> list[list[str]]:
        return [
            page.locator(chart).locator("text.tick").all_text_contents()
            for chart in CHARTS
        ]

    def heights() -> dict[str, float]:
        shown = density.evaluate(
            """svg => {
              const frame = svg.querySelector('g.grid.v line');
              const top = Number(frame.getAttribute('y1'));
              const bottom = Number(frame.getAttribute('y2'));
              return [...svg.querySelectorAll('path.ser')].map((path) =>
                [path.dataset.series, (bottom - path.getBBox().y) / (bottom - top)]);
            }"""
        )
        return dict(shown)

    first = ticks()
    # No axis below 0 (a negative number starts with U+2212)
    assert not [label for chart in first for label in chart if "\u2212" in label]
    # The body of the curves fills the frame: the log-normal's peak in its upper part
    assert heights()["log_normal/l_moments"] > 0.5
    assert max(heights().values()) <= 1.01

    # Another active combination moves no axis
    rows = (
        page.locator(RIGHT).get_by_role("region", name="Rozkłady").locator("tbody tr")
    )
    rows.nth(2).locator("th").click()
    expect(rows.nth(2)).to_have_attribute("aria-current", "true")
    assert ticks() == first

    # Nor does a method added: maximum likelihood's GEV inside the frame, the spike of
    # least squares' Weibull at its bound cut at the top
    chip(page, "methods", "Największa wiarygodność").click()
    expect(density.locator('path.ser[data-series="gev/mle"]')).to_have_count(1)
    assert ticks() == first
    assert heights()["gev/mle"] < 1.0
    chip(page, "methods", "Najmniejsze kwadraty").click()
    expect(
        density.locator('path.ser[data-series="weibull/least_squares"]')
    ).to_have_count(1)
    assert ticks() == first
    assert heights()["weibull/least_squares"] == pytest.approx(1.0, abs=0.01)
    assert max(heights().values()) <= 1.01


def test_pasted_maxima_run_and_go_to_the_comparison(tab: Tab) -> None:
    page = visit(tab)
    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Wklej").click()
    page.locator(f"{SECTION} #st-values").fill(
        "100,9; 148,6; 130; 140,3; 133,4; 87,2; 170,9; 141,1; 315,4; 126; 177,5; 116,9"
    )
    highlight(page, "50")
    response = compute(page)
    options = sent(response)
    assert set(options) == {"values", "distribution", "fit_method", "return_periods"}
    assert options["values"][:2] == [100.9, 148.6]
    result = response.json()["result"]
    best = lowest_aic(shown_fits(result))
    q50 = best["quantiles"][best["return_periods"].index(50.0)]
    right = page.locator(RIGHT)
    expect(right.locator('.kpi[data-key="q-50"]')).to_have_class(re.compile(r"\bhi\b"))
    expect(page.locator(".crumb-context")).to_have_text("wklejony szereg · 12 lat")
    open_part(page, SECTION, "exports")
    hand = right.get_by_role("button", name="Do porównania")
    hand.click()
    expect(page.locator(".toast")).to_contain_text("Q 2% = ")
    reference = page.evaluate(
        "async () => (await import('./src/store.js')).getStore('reference')"
    )
    assert reference["peak_m3s"] == q50
    assert reference["label"].startswith("Q 2% (")
    assert reference["source"] == "statystyk series frequency · wklejony szereg"
    pressed = right.locator('button[aria-pressed="true"]')
    expect(pressed).to_have_count(1)
    pressed.click()
    assert (
        page.evaluate(
            "async () => (await import('./src/store.js')).getStore('reference')"
        )
        is None
    )


def test_the_guides_series_passes_the_three_homogeneity_tests(tab: Tab) -> None:
    found = re.search(
        r'data-paste="statistics-values">([^<]*)<', GUIDE.read_text(encoding="utf-8")
    )
    assert found
    page = visit(tab)
    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Wklej").click()
    page.locator(f"{SECTION} #st-values").fill(found.group(1))

    response = compute_tested(page)
    options = sent(response)
    assert set(options) == {"values"} and len(options["values"]) == 26
    expected = TOOL.run_command("series homogeneity", options).to_dict()["result"]
    assert response.json()["result"] == expected
    panel = page.locator(HOMOGENEITY)
    table = panel.get_by_role("region", name="Jednorodność ciągu")
    rows = table.locator("tbody tr")
    expect(rows).to_have_count(3)
    expect(table.locator("thead th")).to_have_text(
        ["Test", "Statystyka", "p", "Jednorodny"]
    )
    expect(rows.nth(0).locator("th, td")).to_have_text(
        ["Mann-Whitney", "U = 94", "0,644", "✓ tak"]
    )
    expect(rows.nth(1).locator("th, td")).to_have_text(
        ["Kołmogorow-Smirnow", "D = 0,308", "0,571", "✓ tak"]
    )
    expect(rows.nth(2).locator("th, td")).to_have_text(
        ["Pettitt", "K = 50", "0,879", "✓ tak"]
    )
    # Pasted values have no years: the split and the change point are positions
    expect(panel.locator(".note")).to_have_text(
        "Podział: wartości 1–13 i 14–26. Najbardziej prawdopodobny punkt zmiany "
        "(Pettitt): po 22. wartości (nieistotny przy α = 0,05). Test odrzuca "
        "jednorodność, gdy p < α = 0,05."
    )
    expect(
        page.locator(f'{RIGHT} .notes li[data-code="homogeneity_rejected"]')
    ).to_have_count(0)
    panel.locator('[data-info="stats-homogeneity"]').click()
    expect(page.locator(".info-pop #info-pop-title")).to_have_text(
        "Jednorodność ciągu: testy Manna-Whitneya, Kołmogorowa-Smirnowa i Pettitta"
    )


def test_a_step_in_the_series_fails_the_tests_at_its_year(
    tab: Tab, tmp_path: Path
) -> None:
    path = tmp_path / "skok.csv"
    rows = [f"{2001 + index},{50 + index}" for index in range(10)]
    rows += [f"{2011 + index},{100 + index}" for index in range(10)]
    path.write_text("year,Qmax [m3/s]\n" + "\n".join(rows) + "\n", encoding="utf-8")
    page = visit(tab)
    upload(page, path)
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Qmax")

    response = compute_tested(page)
    # The file's year column goes with its values, as Statystyk's `year_column`: the
    # split and the change point have years
    assert sent(response) == {
        "values": [float(50 + index) for index in range(10)]
        + [float(100 + index) for index in range(10)],
        "years": list(range(2001, 2021)),
    }
    expected = TOOL.run_command(
        "series homogeneity",
        {"input_file": str(path), "value_column": "Qmax", "year_column": "year"},
    ).to_dict()
    assert response.json()["result"] == expected["result"]
    panel = page.locator(HOMOGENEITY)
    rows_shown = panel.get_by_role("region", name="Jednorodność ciągu")
    expect(rows_shown.locator("tbody tr td:last-child")).to_have_text(["✗ nie"] * 3)
    expect(rows_shown.locator("tbody tr td:nth-child(3)")).to_have_text(
        ["< 0,001", "< 0,001", "0,002"]
    )
    expect(panel.locator(".note")).to_have_text(
        "Podział od roku 2011: 10 lat wcześniej, 10 lat od 2011. Najbardziej "
        "prawdopodobny punkt zmiany (Pettitt): 2011, pierwszy rok po zmianie. Test "
        "odrzuca jednorodność, gdy p < α = 0,05."
    )
    rejected = page.locator(f'{RIGHT} .notes li[data-code="homogeneity_rejected"]')
    expect(rejected).to_contain_text(
        "Testy odrzucające jednorodność ciągu przy α = 0,05: Mann-Whitney, "
        "Kołmogorow-Smirnow, Pettitt."
    )
    expect(rejected).not_to_contain_text("(EN)")


def test_a_phone_in_the_dark_recomputes_through_the_sheets(
    new_tab: Callable[..., Tab],
) -> None:
    tab = new_tab(width=390, height=844, theme="dark")
    page = open_section(tab)
    sideways = """() => [document.documentElement,
      ...document.querySelectorAll('.view-panel.open .view-panel-body')]
      .filter((element) => element.scrollWidth > element.clientWidth).length"""
    page.locator(f"{SECTION} .view-bar").get_by_role(
        "button", name="Dane", exact=True
    ).click()
    left = page.locator(f"{SECTION} .view-panel.left")
    expect(left).to_be_visible()
    assert page.evaluate(sideways) == 0
    highlight(page, "100")
    compute(page)
    page.locator(f"{SECTION} .view-bar").get_by_role(
        "button", name="Wyniki", exact=True
    ).click()
    expect(page.locator(RIGHT)).to_be_visible()
    expect(page.locator(f'{RIGHT} .kpi[data-key="q-100"] .v')).to_have_text(
        "324,9 m³/s"
    )
    assert page.evaluate(sideways) == 0


# --- a station's series handed off by Archiwista (ADR-0020) ------------------------


def handoff(payload: dict[str, Any], subject: str) -> dict[str, Any]:
    """Return a hand-off from Archiwista carrying ``payload``."""
    return {
        "schema": "nogat-handoff/1",
        "created_at": "2026-11-05T20:00:00Z",
        "producer": {"tool": "archiwista", "version": "0.3.0.dev0"},
        "subject": subject,
        "provenance": {"series": {"source": "imgw-pib", "station": "149190310"}},
        "payload": payload,
    }


def open_handoff(page: Page, doc: dict[str, Any], tmp_path: Path) -> None:
    """Open ``doc`` with „Wczytaj z Archiwisty” → „Plik przekazania…”."""
    path = tmp_path / "seria.handoff.json"
    path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    page.locator(f"{SECTION} .view-panel.left").get_by_role(
        "button", name="Wczytaj z Archiwisty"
    ).click()
    with page.expect_file_chooser() as chooser:
        page.get_by_role("menuitem").filter(has_text="Plik przekazania").click()
    chooser.value.set_files(str(path))


def test_annual_maxima_from_archiwista_keep_their_years(
    tab: Tab, tmp_path: Path
) -> None:
    """G03-1: the hand-off's years reach the series' range and the homogeneity tests."""
    rows = [line.split(",") for line in MAXIMA.read_text("utf-8").splitlines()[1:]]
    maxima = [float(value) for _, value in rows]
    years = [int(year) for year, _ in rows]
    payload = {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q max",
        "variable": "Q",
        "unit": "m3/s",
        "step": "year",
        "statistic": "max",
        "year_type": "hydrological",
        "years": [1997, *years],
        "values": [None, *maxima],
    }
    page = visit(tab)

    open_handoff(page, handoff(payload, "Raba — maksima roczne"), tmp_path)

    expect(
        page.locator(f'{SECTION} [data-handoff-source="archiwista"]')
    ).to_contain_text("Z Archiwisty: Raba — maksima roczne")
    expect(
        page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Plik CSV")
    ).to_be_checked()
    # The series is the section's file, read as Hydrolog reads a hand-off: the years and
    # the variable, the year 1997 without a value
    expect(
        page.locator(f'{SECTION} .handoff[data-file="Raba — maksima roczne"]')
    ).to_contain_text("27 wierszy, kolumny year, Q")
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Q")
    expect(page.locator(f"{SECTION} #st-date_column")).to_have_value("")
    highlight(page, "100")
    options = sent(compute(page))
    # The maxima inline, the missing year left out (and said so); no file
    assert options["values"] == maxima
    assert not {"input_file", "value_column"} & set(options)
    expect(page.locator(f'{RIGHT} .kpi[data-key="q-100"] .v')).to_have_text(
        "324,9 m³/s"
    )
    expect(
        page.locator(f'{RIGHT} .notes li[data-code="missing_values_removed"]')
    ).to_contain_text("Usunięto z szeregu wartości bez danych.")
    expect(page.locator(".crumb-context")).to_have_text(
        "Raba — maksima roczne · 26 lat (1998–2023)"
    )
    # The homogeneity tests split by the years, not by the positions of the values
    assert sent(compute_tested(page))["years"] == years
    expect(page.locator(f"{HOMOGENEITY} .note")).to_contain_text("Podział od roku 2011")
    # Another series is the person's: the origin goes
    upload(page, MAXIMA)
    expect(page.locator(f"{SECTION} [data-handoff-source]")).to_have_count(0)


@pytest.mark.parametrize("prefixed", [False, True], ids=["root", "prefixed"])
def test_a_daily_series_from_archiwista_opens_with_its_dates(
    new_tab: Callable[..., Tab], tmp_path: Path, prefixed: bool
) -> None:
    lines = (FIXTURES / "daily_flows_3y.csv").read_text("utf-8").splitlines()[1:]
    days = [line.split(",") for line in lines]
    payload = {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q",
        "variable": "Q",
        "unit": "m3/s",
        "step": "day",
        "dates": [day for day, _ in days],
        "values": [float(value) for _, value in days],
    }
    page = visit(new_tab(prefixed=prefixed))
    counted: list[Request] = []
    page.on(
        "request",
        lambda request: (
            counted.append(request) if "/api/stats/" in request.url else None
        ),
    )

    with page.expect_response(lambda answer: "/api/stats/station" in answer.url):
        open_handoff(page, handoff(payload, "Raba — Q dobowe"), tmp_path)

    # The columns of the series: its dates and its variable
    expect(
        page.locator(f'{SECTION} .handoff[data-file="Raba — Q dobowe"]')
    ).to_contain_text("1096 wierszy, kolumny date, Q")
    expect(page.locator(f"{SECTION} #st-value_column")).to_have_value("Q")
    expect(page.locator(f"{SECTION} #st-date_column")).to_have_value("date")
    response = compute(page)
    options = sent(response)
    assert (options["dates"], options["values"]) == (
        payload["dates"],
        payload["values"],
    )
    assert response.json()["result"]["hydrological_years"] == [2022, 2023, 2024]
    # The station's series opened is counted once, nothing is written on the server
    assert [(request.method, request.url.split("/api/")[1]) for request in counted] == [
        ("POST", "stats/station")
    ]


def test_annual_minima_and_a_short_series_are_refused_with_the_reason(
    tab: Tab, tmp_path: Path
) -> None:
    minima = {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q min",
        "variable": "Q",
        "unit": "m3/s",
        "step": "year",
        "statistic": "min",
        "year_type": "hydrological",
        "years": [2020, 2021],
        "values": [1.2, 0.9],
    }
    page = visit(tab)
    problems = page.locator(f"{SECTION} [data-handoff-problems] li")

    open_handoff(page, handoff(minima, "Raba — minima"), tmp_path)
    expect(problems).to_have_text([re.compile(r"^To są minima roczne")])

    open_handoff(
        page, handoff({**minima, "statistic": "max", "values": [1.2]}, "Raba"), tmp_path
    )
    expect(problems).to_have_text(
        ["Szereg ma 2 dat albo lat i 1 wartości: powinno być tyle samo."]
    )
    expect(page.locator(f"{SECTION} [data-handoff-source]")).to_have_count(0)
