"""The kit's chart module (Nogat ``design/kit/nogat-chart.js``, DEV-15.16, ADR-0076)
in the GUI's page, in Chromium.

The scales the GUI's time and probability axes rest on are the module's pure
functions, called through ``page.evaluate(import("./nogat/nogat-chart.js"))``,
without a Node toolchain: a short time axis in minutes, a long one in whole
hours, Gumbel paper. The module draws a hydrograph with its hyetograph and peak, a
unit hydrograph, a probability plot, a band, the tc comparison and a legend of keys
into the GUI's page (its policy, its tokens); the readout follows the keys and the
pointer, over every series, and stays within the chart; ``toPng`` gives a PNG twice
the drawn size with the providers' lines under it. ``Chart`` (Preact) draws in both
themes and a theme switch recolours without a redraw.

The views: Hydrogram zlewni's main chart zooms by a drag, Ctrl with the wheel, the
keys and the bar, the wheel alone scrolling the page, and its PNG is the chart as
shown with its lines; on a phone it is drawn at the page's width, a finger along it
reads the values and two fingers zoom it; Sieć's chart of a node zooms; Statystyka's
density zooms and keeps its range when another combination becomes active, while its
probability plot, Kalkulatory's comparison and a chart of the months never zoom.
``Tab`` fails a test on any console error, page error or Content-Security-Policy
violation.
"""

import math
import re
import struct
from collections.abc import Callable
from itertools import pairwise
from typing import Any
from xml.etree import ElementTree

import pytest
from playwright.sync_api import CDPSession, Locator, Page, expect

from tests.e2e.conftest import Tab, open_part, seed_hydrograph
from tests.e2e.test_calculators import compute as compute_comparison
from tests.e2e.test_calculators import open_section as open_calculators
from tests.e2e.test_hydrograph import MOCKUP, shows
from tests.e2e.test_network import compute as compute_network
from tests.e2e.test_network import open_section as open_network
from tests.e2e.test_statistics import compute as compute_statistics
from tests.e2e.test_statistics import open_section as open_statistics

NBSP = "\u00a0"
# Hosts of the charts over the shell, at fixed places (set through the CSSOM).
HOSTS = """
() => {
  const places = {host: [0, 0], host2: [470, 0], host3: [0, 820]};
  for (const [id, [top, left]] of Object.entries(places)) {
    const host = document.createElement("div");
    host.id = id;
    host.style.cssText = `position: fixed; top: ${top}px; left: ${left}px; `
      + "width: 800px; z-index: 1000; background: var(--surface);";
    document.body.append(host);
  }
}
"""
# Nogat's tokens of both themes (tokens.css): --info, --surface.
INFO = {"light": "rgb(29, 78, 216)", "dark": "rgb(88, 166, 255)"}
SURFACE = {"light": "rgb(255, 255, 255)", "dark": "rgb(22, 27, 34)"}
KIT = "./nogat/nogat-chart.js"
"""The kit's chart module, relative to the page."""

# Kamiennik-like data: 10 min steps, rain over 12 h, a flood wave over 24 h.
HYDROGRAPH = """
const dt = 10;
const p = Array.from({length: 72}, (_, k) => {
  const t = (k + 0.5) / 72;
  return 105 * 30 * t * (1 - t) ** 4 / 72;
});
const pe = p.map((v, k) => (k < 20 ? 0 : v * 0.6));
const q = Array.from({length: 145}, (_, i) => {
  const t = i * dt;
  return t < 140 ? 0 : 60.2148 * Math.exp(-(((t - 380) / 150) ** 2));
});
const spec = {
  title: "Hietogram i hydrogram",
  x: {label: "czas [{unit}]", scale: "time"},
  y: {label: "Q [m³/s]", unit: "m³/s"},
  y2: {label: "P, Pe [mm / 10 min]", unit: "mm"},
  series: [
    {id: "p", kind: "bars", axis: "y2", cls: "bar-p", label: "Opad całkowity P",
     data: p.map((v, k) => [k * dt, v])},
    {id: "pe", kind: "bars", axis: "y2", cls: "bar-pe", label: "Opad efektywny Pe",
     data: pe.map((v, k) => [k * dt, v])},
    {id: "q", kind: "area", cls: "s1", label: "Przepływ Q",
     data: q.map((v, i) => [i * dt, v])},
  ],
  marks: [{kind: "peak", x: 380, y: 60.2148, label: "Qmax 60,2 m³/s · 6:20 h"},
          {kind: "vline", axis: "y2", x: 200, label: "Pe > 0 od 3:20", extend: 8}],
  legend: true,
  readout: {series: "q"},
};
"""

# The mockup's sample: GEV quantiles and 26 annual maxima, probabilities in %.
PROBABILITY = """
const ps = [99, 95, 90, 80, 50, 20, 10, 5, 2, 1, 0.5, 0.2, 0.1];
const gev = ps.map((p) => {
  const u = -Math.log(-Math.log(1 - p / 100));
  return [p, 120 + 40 * u + 2 * u * u];
});
const empirical = Array.from({length: 26}, (_, i) => {
  const p = 100 * (i + 1) / 27;
  const u = -Math.log(-Math.log(1 - p / 100));
  return [p, 118 + 41 * u];
});
const spec = {
  title: "Krzywe prawdopodobieństwa przewyższenia",
  x: {label: "prawdopodobieństwo przewyższenia (siatka Gumbela)", scale: "gumbel",
      domain: [99.3, 0.09]},
  y: {label: "Q [m³/s]", unit: "m³/s"},
  series: [
    {id: "gev", kind: "line", cls: "s1 best", label: "GEV", data: gev},
    {id: "max", kind: "points", label: "Maksima roczne", data: empirical},
  ],
  marks: [{kind: "peak", x: 1, y: 307.3, guides: "xy",
           label: "Q 1% = 307,3 m³/s (GEV)"}],
  legend: true,
  readout: {series: "gev"},
};
"""

# A band of an interval with its own grid of probabilities over a GEV curve, its lower
# end missing at 50 %: the band breaks there.
BAND = """
const q = (p) => {
  const u = -Math.log(-Math.log(1 - p / 100));
  return 120 + 40 * u + 2 * u * u;
};
const ps = [99, 95, 90, 80, 50, 20, 10, 5, 2, 1, 0.5, 0.2, 0.1];
const spec = {
  x: {label: "prawdopodobieństwo przewyższenia (siatka Gumbela)", scale: "gumbel",
      domain: [99.3, 0.09]},
  y: {label: "Q [m³/s]", unit: "m³/s"},
  series: [
    {id: "gev", kind: "line", cls: "s1", label: "GEV", digits: 1,
     data: ps.map((p) => [p, q(p)])},
    {id: "ci", kind: "band", cls: "s1", label: "przedział ufności 95 %", digits: 1,
     data: [99, 90, 50, 10, 1, 0.1]
       .map((p) => [p, p === 50 ? null : 0.8 * q(p), 1.25 * q(p)])},
  ],
  legend: true,
  readout: {series: "gev"},
};
"""


def gev(p: float) -> float:
    """The curve of ``BAND`` at the exceedance probability ``p`` [%]."""
    u = -math.log(-math.log(1 - p / 100))
    return 120 + 40 * u + 2 * u * u


def tenths(value: float) -> str:
    """``value`` as the readout writes it with one decimal: "50,9"."""
    return f"{value:.1f}".replace(".", ",")


def open_page(tab: Tab) -> Any:
    """Open the GUI's page in ``tab`` and add the chart hosts; return the page."""
    tab.open()
    tab.page.evaluate(HOSTS)
    return tab.page


@pytest.fixture
def page(tab: Tab) -> Any:
    """Yield the GUI's page with the chart hosts (the tab checks errors and CSP)."""
    return open_page(tab)


def kit_js(page: Any, body: str) -> Any:
    """Evaluate ``body`` (an expression of ``k``, the kit's chart module)."""
    return page.evaluate(
        f"async () => {{ const k = await import('{KIT}'); return {body}; }}"
    )


def draw(page: Any, data: str, host: str = "host") -> None:
    """Draw ``spec`` (defined by the script ``data``) into ``#<host>`` with the kit."""
    page.evaluate(
        f"async () => {{ const {{drawChart}} = await import('{KIT}');"
        f"{data} window.__chart = drawChart("
        f"document.getElementById('{host}'), spec); }}"
    )


def plot_frame(page: Any, host: str = "host") -> dict[str, float]:
    """The plot's frame in the viewBox: the ends of the x axis's line, the top and
    bottom of the dashed lines at the x ticks (across the panel above too)."""
    found: dict[str, float] = page.evaluate(
        """(id) => {
          const at = (line, name) => Number(line.getAttribute(name));
          const across = document.querySelector(`#${id} line.axis`);
          const up = document.querySelector(`#${id} .grid.v line`);
          return {left: at(across, "x1"), right: at(across, "x2"),
                  top: at(up, "y1"), bottom: at(up, "y2")};
        }""",
        host,
    )
    return found


def tick_labels(axis: dict[str, Any]) -> list[str]:
    """Return the tick labels of a result of ``timeTicks`` or ``timeDomain``."""
    return [tick["label"] for tick in axis["ticks"]]


def ticks(svg: Locator, anchor: str) -> list[str]:
    """The labels of a chart's x ticks (anchor "middle") or of its y ticks ("end")."""
    return [
        str(label)
        for label in svg.locator(
            f'text.tick[text-anchor="{anchor}"]'
        ).all_text_contents()
    ]


# --- the scales of the GUI's axes -----------------------------------------------------


def test_a_short_time_axis_is_in_minutes_and_a_long_one_in_whole_hours(
    page: Any,
) -> None:
    day, short, hour, small, edge, hours, rain, domain = kit_js(
        page,
        "[k.timeTicks(0, 1440), k.timeTicks(0, 90, 8), k.timeTicks(0, 60),"
        " k.timeTicks(0, 60, 8), k.timeTicks(0, 210, 8), k.timeTicks(0, 240, 8),"
        " k.timeDomain([0, 15], {count: 8}), k.timeDomain([0, 10, 1430])]",
    )
    # A long axis in whole hours
    assert (day["step"], day["unit"]) == (120, "h")
    assert tick_labels(day) == [str(h) for h in range(0, 25, 2)]
    # A short one in minutes, not in fractions of an hour („0,2” h for 12 min)
    assert (short["step"], short["unit"]) == (15, "min")
    assert tick_labels(short) == ["0", "15", "30", "45", "60", "75", "90"]
    assert hour["unit"] == "min"
    assert tick_labels(hour) == [str(m) for m in range(0, 61, 5)]
    # The report's one-hour rain on a small chart
    assert small["unit"] == "min"
    assert tick_labels(small) == ["0", "10", "20", "30", "40", "50", "60"]
    # Minutes up to 30 min between ticks, whole hours from an hour on
    assert (edge["step"], edge["unit"], tick_labels(edge)[-1]) == (30, "min", "210")
    assert (hours["step"], hours["unit"]) == (60, "h")
    assert tick_labels(hours) == ["0", "1", "2", "3", "4"]
    # A 15 min rain ends at 15 min, not at the next tenth of an hour (18 min)
    assert (rain["max"], rain["unit"]) == (15, "min")
    assert tick_labels(rain) == ["0", "5", "10", "15"]
    assert (domain["min"], domain["max"], domain["unit"]) == (0, 1440, "h")


def test_a_time_label_reads_its_tick_in_the_axis_unit(page: Any) -> None:
    # Every span from 1 min to 3 days on both sizes of chart: a whole number of the
    # unit (minutes under an hour's step, hours from it on), never a fraction of an hour
    wrong = kit_js(
        page,
        "(() => { const wrong = [];"
        " for (const count of [8, 13]) for (let span = 1; span <= 4320; span += 1) {"
        "  const {step, unit, ticks} = k.timeTicks(0, span, count);"
        "  const minutes = unit === 'h' ? 60 : 1;"
        "  const read = (t) => /^\\d+$/.test(t.label)"
        "   && Number(t.label) * minutes === t.value;"
        "  if ((unit === 'h') !== (step >= 60) || ticks.length > count"
        "      || !ticks.every(read)) wrong.push([count, span, step, unit]); }"
        " return wrong; })()",
    )
    assert wrong == []


def test_the_gumbel_axis_is_linear_in_the_reduced_variate(page: Any) -> None:
    got = kit_js(
        page,
        "(() => { const g = k.gumbelScale([99.3, 0.09], [64, 744]);"
        " return {u1: k.reducedVariate(1), back: k.exceedanceFromVariate("
        "k.reducedVariate(0.5)), at: [90, 1, 0.1].map(g), inv: g.invert(g(2)),"
        " ticks: k.gumbelTicks(g), pos: k.gumbelTicks(g).map((t) => g(t.value)),"
        " domain: k.gumbelDomain([50, 1])}; })()",
    )
    assert got["u1"] == pytest.approx(4.60015, abs=1e-5)
    assert got["back"] == pytest.approx(0.5)
    assert got["inv"] == pytest.approx(2)
    # The mockup's probability paper: 90 % at 124.6, 1 % at 554.2, 0.1 % at 736.7.
    x90, x1, x01 = got["at"]
    assert (x1 - x90) / (x01 - x90) == pytest.approx(429.6 / 612.1, abs=2e-3)
    labels = {tick["label"]: tick["sub"] for tick in got["ticks"]}
    assert labels["50"] == "2"
    assert labels["1"] == "100"
    assert labels["0,1"] == "1000"
    assert labels["90"] == "1,11"
    assert "95" not in labels  # too near 90 on this axis
    assert "99" not in labels  # beside the row labels "p [%]" and "T [lata]"
    positions = got["pos"]
    assert positions == sorted(positions)
    assert min(b - a for a, b in pairwise(positions)) >= 30
    left, right = got["domain"]
    assert left > 50
    assert right < 1


# --- drawing --------------------------------------------------------------------------


def test_a_hydrograph_with_its_hyetograph_and_peak(page: Any) -> None:
    draw(page, HYDROGRAPH)
    host = page.locator("#host")
    svg = host.locator("svg.nogat-chart-svg")
    assert svg.get_attribute("viewBox") == "0 0 760 432"
    assert svg.get_attribute("aria-label") == "Hietogram i hydrogram"
    expect(host).to_have_class(re.compile(r"\bnogat-chart-wide\b"))
    bars = host.locator(".bars.bar-p rect")
    assert bars.count() == 72
    frame = plot_frame(page)
    hanging = {float(bars.nth(i).get_attribute("y") or "nan") for i in range(72)}
    assert hanging == {frame["top"]}  # every bar hangs from the top of the upper panel
    assert host.locator(".bars.bar-pe rect").count() == 52
    assert (host.locator("path.q-area.s1").get_attribute("d") or "").endswith("Z")
    peak = page.evaluate(
        "(() => { const c = document.querySelector('#host .peak-dot');"
        " return Number(c.getAttribute('cx')); })()"
    )
    assert host.locator(".peak-dot").count() == 1
    width = frame["right"] - frame["left"]
    assert peak == pytest.approx(frame["left"] + width * 380 / 1440, abs=0.1)
    assert host.locator(".peak-label").text_content() == "Qmax 60,2 m³/s · 6:20 h"
    box = page.evaluate(
        "(() => { const b = document.querySelector('#host .peak-box').getBBox();"
        " const t = document.querySelector('#host .peak-label').getBBox();"
        " return [b.x, b.width, t.x, t.width]; })()"
    )
    assert box[0] < box[2] and box[2] + box[3] < box[0] + box[1]
    assert ticks(svg, "middle") == [str(h) for h in range(0, 25, 2)]
    assert "czas [h]" in host.locator("text.axis-label").all_text_contents()
    assert host.locator(".mark.vline .note").text_content() == "Pe > 0 od 3:20"
    legend = host.locator(".nogat-chart-legend > span")
    assert legend.all_text_contents() == [
        "Opad całkowity P",
        "Opad efektywny Pe",
        "Przepływ Q",
    ]
    assert host.locator(".nogat-chart-legend i.sw.bar-p").count() == 1
    assert host.locator(".nogat-chart-legend i.sw-line.s1").count() == 1


def test_a_small_unit_hydrograph(page: Any) -> None:
    uh = """
    const u = Array.from({length: 31},
      (_, i) => [i * 10, 1.2 * (i / 9) ** 3 * Math.exp(3 - i / 3)]);
    const spec = {size: "small", x: {label: "czas [{unit}]", scale: "time", max: 300},
      y: {label: "u [m³/s na 1 mm]"}, series: [{id: "u", kind: "area", data: u}],
      marks: [{kind: "peak", x: 90, y: 1.2, label: "qp 1,20 · tp 1:30"}],
      readout: true};
    """
    draw(page, uh)
    host = page.locator("#host")
    svg = host.locator("svg")
    assert svg.get_attribute("viewBox") == "0 0 360 178"
    expect(host).not_to_have_class(re.compile(r"\bnogat-chart-wide\b"))
    assert host.locator(".peak-tag").text_content() == "qp 1,20 · tp 1:30"
    assert host.locator(".peak-box").count() == 0
    labels = ticks(svg, "end")
    assert labels[0] == "0,0" and "1,5" in labels
    assert host.locator(".nogat-chart-legend").count() == 0
    assert ticks(svg, "middle") == ["0", "1", "2", "3", "4", "5"]
    assert "czas [h]" in host.locator("text.axis-label").all_text_contents()


def test_a_short_time_axis_is_labelled_in_minutes(page: Any) -> None:
    # The report's „Opad i straty narastająco”: a one-hour rain of 28,5 mm, 5 min steps
    rain = """
    const p = Array.from({length: 13}, (_, i) => [i * 5, 28.5 * (i / 12) ** 2]);
    const spec = {size: "small", x: {label: "czas [{unit}]", scale: "time"},
      y: {label: "suma [mm]"}, series: [{id: "p", kind: "line", data: p}]};
    """
    draw(page, rain)
    svg = page.locator("#host svg")
    assert ticks(svg, "middle") == ["0", "10", "20", "30", "40", "50", "60"]
    assert "czas [min]" in page.locator("#host text.axis-label").all_text_contents()


def test_a_probability_plot_on_gumbel_paper_never_zooms(page: Any) -> None:
    draw(page, PROBABILITY)
    host = page.locator("#host")
    assert host.locator(".emp > *").count() == 26
    assert host.locator("path.ser.s1.best").count() == 1
    subs = host.locator("text.tick.sub").all_text_contents()
    assert "100" in subs and "1000" in subs and "1,11" in subs
    labels = host.locator("text.axis-label").all_text_contents()
    assert labels[:2] == ["p [%]", "T [lata]"]
    assert host.locator(".peak-line").count() == 2  # guides to both axes
    assert host.locator(".nogat-chart-legend i.sw-dot").count() == 1
    # A probability axis keeps its ticks: no bar, a drag and „+” leave it whole (C9)
    expect(host).not_to_have_class(re.compile(r"nogat-chart-zoomable"))
    expect(host.locator(".nogat-chart-zoom")).to_be_hidden()
    before = ticks(host.locator("svg"), "middle")
    box = host.locator("svg").bounding_box()
    assert box is not None
    page.mouse.move(box["x"] + box["width"] * 0.3, box["y"] + box["height"] * 0.5)
    page.mouse.down()
    page.mouse.move(
        box["x"] + box["width"] * 0.6, box["y"] + box["height"] * 0.5, steps=6
    )
    page.mouse.up()
    host.locator("svg").focus()
    page.keyboard.press("+")
    assert ticks(host.locator("svg"), "middle") == before
    assert page.evaluate("window.__chart.zoom.range()") is None


def test_a_band_fills_between_its_ends_under_its_line_and_breaks_at_a_gap(
    page: Any,
) -> None:
    draw(page, BAND)
    band = page.locator("#host path.band.s1")
    assert band.count() == 1
    shape = band.get_attribute("d") or ""
    # Two runs where both ends are known: 99–90 % and 10–0,1 %
    assert shape.count("M") == 2 and shape.count("Z") == 2
    drawn = page.evaluate(
        "() => [...document.querySelector('#host path.band').parentElement.children]"
        ".filter((element) => element.tagName === 'path')"
        ".map((path) => path.getAttribute('class'))"
    )
    assert drawn == ["band s1", "ser s1"]  # under the line
    key = page.locator("#host .nogat-chart-legend span").filter(
        has=page.locator("i.sw.band.s1")
    )
    assert key.text_content() == "przedział ufności 95 %"

    def reading(index: int) -> str:
        page.evaluate(f"window.__chart.readout.show({index})")
        return page.locator("#host .nogat-chart-sr").text_content() or ""

    def ends(low: float, high: float) -> str:
        return f"przedział ufności 95 %: {tenths(low)}–{tenths(high)}{NBSP}m³/s"

    # At its own points, between them (5 % lies between 10 and 1 %, linear in the
    # reduced variate), and nothing within its gap; the band has no readout dot
    assert ends(0.8 * gev(99), 1.25 * gev(99)) in reading(0)
    assert page.locator("#host .readout-dot").count() == 1
    assert ends(0.8 * gev(10), 1.25 * gev(10)) in reading(6)
    u = {p: -math.log(-math.log(1 - p / 100)) for p in (10, 5, 1)}
    share = (u[5] - u[10]) / (u[1] - u[10])
    low = 0.8 * (gev(10) + share * (gev(1) - gev(10)))
    assert ends(low, 1.25 * low / 0.8) in reading(7)
    for index in (3, 5):  # 80 % and 20 %: beside the missing end at 50 %
        text = reading(index)
        assert "GEV: " in text and "przedział ufności" not in text


def test_horizontal_bars_on_a_band_axis_never_zoom(page: Any) -> None:
    tc = """
    const spec = {x: {label: "tc [min]"}, y: {scale: "band"},
      series: [{id: "tc", data: [
      {y: "Kirpich", sub: "kirpich", x: 162.9, cls: "warn used", text: "162,9 min"},
      {y: "NRCS (NEH 630)", sub: "nrcs", x: 377.5, cls: "ok", text: "377,5 min"},
      {y: "FAA", sub: "faa", x: 23.8, cls: "bad", text: "23,8 min"}]}],
      legend: [{kind: "box", cls: "ok", label: "w zakresie"}]};
    """
    draw(page, tc)
    host = page.locator("#host")
    bars = host.locator("rect.hbar")
    assert bars.count() == 3
    assert bars.nth(0).get_attribute("class") == "hbar warn used"
    names = host.locator(".bar-name").all_text_contents()
    assert names == ["Kirpich", "NRCS (NEH 630)", "FAA"]
    assert host.locator(".bar-val").nth(1).text_content() == "377,5 min"
    widths = [float(bars.nth(i).get_attribute("width") or "nan") for i in range(3)]
    assert widths[1] > widths[0] > widths[2]
    # Named bars: no readout, no zoom (C9)
    assert host.locator("svg").get_attribute("tabindex") is None
    expect(host).not_to_have_class(re.compile(r"nogat-chart-zoomable"))
    expect(host.locator(".nogat-chart-zoom")).to_be_hidden()
    assert host.locator(".nogat-chart-legend i.sw.ok").count() == 1


def test_a_legend_keys_line_styles_on_a_line_of_its_own(page: Any) -> None:
    keys = """
    const spec = {size: "small", x: {label: "Q"}, y: {label: "F"},
      series: [{id: "a", kind: "line", cls: "s2 fm-mle", data: [[0, 0], [1, 1]]}],
      legend: [{kind: "text", label: "Rozkłady:"},
               {kind: "stroke", cls: "s2", label: "Log-normalny"}, {kind: "break"},
               {kind: "text", label: "Metody:"},
               {kind: "stroke", cls: "fm-mle", label: "Największa wiarygodność"}]};
    """
    draw(page, keys)
    dashes = page.evaluate(
        "() => ['path.ser', '.sw-stroke.s2 line', '.sw-stroke.fm-mle line']"
        ".map((selector) => document.querySelector(`#host ${selector}`))"
        ".map((element) => getComputedStyle(element).strokeDasharray)"
    )
    # A swatch draws its line as the curves are: the method's dashes, else solid
    assert dashes[0] != "none" and dashes[2] == dashes[0] and dashes[1] == "none"
    tops = page.evaluate(
        "() => [...document.querySelectorAll('#host .nogat-chart-legend > span.muted')]"
        ".map((span) => span.getBoundingClientRect().top)"
    )
    assert tops[1] > tops[0]  # „Metody:” starts a line of its own


# --- readout --------------------------------------------------------------------------


def test_the_readout_follows_the_keys(page: Any) -> None:
    draw(page, HYDROGRAPH)
    svg = page.locator("#host svg")
    assert svg.get_attribute("tabindex") == "0"
    live = page.locator("#host .nogat-chart-sr")
    svg.focus()
    page.keyboard.press("Home")
    assert (live.text_content() or "").startswith("t = 0:00 · ")
    for _ in range(38):
        page.keyboard.press("ArrowRight")
    text = live.text_content() or ""
    assert text.startswith("t = 6:20 · ")
    assert f"Przepływ Q: 60,21{NBSP}m³/s" in text
    assert "Opad całkowity P: " in text and f"{NBSP}mm" in text
    page.keyboard.press("Shift+ArrowLeft")
    assert (live.text_content() or "").startswith("t = 4:40 · ")
    page.keyboard.press("End")
    assert (live.text_content() or "").startswith("t = 24:00 · ")
    assert "Opad całkowity P" not in (live.text_content() or "")  # no rain after 12 h
    readout = page.locator("#host g.readout")
    assert readout.get_attribute("visibility") is None
    assert page.locator("#host .readout-line").count() == 1
    assert page.locator("#host .readout-box").count() == 1
    page.keyboard.press("Escape")
    assert readout.get_attribute("visibility") == "hidden"
    assert live.text_content() == ""


def test_the_readout_follows_the_pointer_and_survives_an_update(page: Any) -> None:
    draw(page, HYDROGRAPH)
    box = page.locator("#host svg").bounding_box()
    assert box is not None
    scale = box["width"] / 760
    frame = plot_frame(page)
    at = frame["left"] + (frame["right"] - frame["left"]) * 380 / 1440
    page.mouse.move(box["x"] + at * scale, box["y"] + 300 * scale)
    head = page.locator("#host .readout-head")
    assert head.text_content() == "t = 6:20"
    assert page.locator("#host .readout-dot.s1").count() == 1
    page.mouse.move(box["x"] + 5, box["y"] + 5)
    assert page.locator("#host g.readout").get_attribute("visibility") == "hidden"
    page.locator("#host svg").focus()
    page.keyboard.press("End")
    page.evaluate(
        f"() => {{ {HYDROGRAPH} spec.series[2].data = spec.series[2].data.map("
        "([t, v]) => [t, v * 2]); window.__chart.update(spec); }"
    )
    text = page.locator("#host .nogat-chart-sr").text_content() or ""
    assert text.startswith("t = 24:00")
    labels = ticks(page.locator("#host svg"), "end")
    assert "140" in labels and "70" not in labels


def test_a_probability_readout_names_the_return_period(page: Any) -> None:
    draw(page, PROBABILITY)
    page.locator("#host svg").focus()
    page.keyboard.press("Home")
    for _ in range(9):
        page.keyboard.press("ArrowRight")
    text = page.locator("#host .nogat-chart-sr").text_content() or ""
    assert text.startswith("p = 1,0 % · T = 100 lat · GEV: ")


def test_a_readout_too_wide_for_either_side_stays_within_the_chart(page: Any) -> None:
    wide = """
    const spec = {size: "small", x: {label: "Q"}, y: {label: "f"},
      readout: {series: "a"},
      series: [{id: "a", kind: "line", unit: "1/(m³/s)",
                label: "Log-normalny, największa wiarygodność",
                data: Array.from({length: 41}, (_, i) => [i, i * (40 - i)])}]};
    """
    draw(page, wide)
    page.locator("#host svg").focus()
    page.keyboard.press("Home")
    page.keyboard.press("PageUp")
    page.keyboard.press("PageUp")  # the middle, too narrow on either side for the box
    box = page.locator("#host .readout-box")
    left = float(box.get_attribute("x") or "nan")
    width = float(box.get_attribute("width") or "nan")
    assert left >= 0 and left + width <= 360


# A junction of Sieć whose inflows end at different times: A's hydrograph at 2 h, B's
# and the sum's at 4 h, every 10 min (the network's step).
JUNCTION = """
const {nodeChartSpec} = await import('./src/sections/network/charts.js');
const times = (end) => Array.from({length: end / 10 + 1}, (_, i) => i * 10);
const a = times(120);
const b = times(240);
const result = {nodes: [
  {id: "A", type: "subcatchment", times_min: a, discharge_m3s: a.map((t) => 1 + t/60)},
  {id: "B", type: "subcatchment", times_min: b, discharge_m3s: b.map((t) => 2 + t/60)},
  {id: "J", type: "junction", from: ["A", "B"], times_min: b, time_to_peak_min: 120,
   peak_m3s: 7, discharge_m3s: b.map((t) => (t <= 120 ? 3 + t / 30 : 2 + t / 60))},
]};
const spec = nodeChartSpec(result, "J");
"""


def test_the_readout_steps_over_the_x_values_of_every_series(page: Any) -> None:
    """Without ``readout.series`` the readout reaches the points of every series it
    reads (Nogat kit 1.4.0, ECO-099): the sum after A's last point is read."""
    draw(page, JUNCTION)
    svg = page.locator("#host svg")
    live = page.locator("#host .nogat-chart-sr")
    svg.focus()
    page.keyboard.press("Home")
    text = live.text_content() or ""
    assert text.startswith("t = 0:00 · ")
    assert all(name in text for name in ("Dopływ A: ", "Dopływ B: ", "Suma J: "))
    page.keyboard.press("End")
    text = live.text_content() or ""
    assert text.startswith("t = 4:00 · ")
    assert f"Suma J: 6,00{NBSP}m³/s" in text and "Dopływ B: " in text
    assert "Dopływ A" not in text  # beyond its last point
    assert page.locator("#host .readout-dot").count() == 2
    page.keyboard.press("Shift+ArrowLeft")
    assert (live.text_content() or "").startswith("t = 2:20 · ")
    # The pointer at the plot's right edge reads the last hour too
    page.keyboard.press("Escape")
    right = plot_frame(page)["right"]
    box = svg.bounding_box()
    assert box is not None
    scale = box["width"] / 360
    page.mouse.move(box["x"] + (right - 6) * scale, box["y"] + 80 * scale)
    assert page.locator("#host .readout-head").text_content() == "t = 4:00"


def test_the_readout_box_takes_its_side_by_its_measured_width(page: Any) -> None:
    """A box whose texts measure wider than their estimate (wide letters) moves left of
    the cursor where it would run past the plot's right edge (ECO-099)."""
    wide = """
    const spec = {size: "small", x: {label: "Q"}, y: {label: "f"}, readout: true,
      series: [{id: "a", kind: "line", label: "WWWWWWWWWWWWWW",
                data: Array.from({length: 61}, (_, i) => [i, 20 + i / 10])}]};
    """
    draw(page, wide)
    right = plot_frame(page)["right"]
    page.locator("#host svg").focus()
    page.keyboard.press("Home")
    past = []
    for step in range(61):
        at = float(page.locator("#host .readout-line").get_attribute("x1") or "nan")
        box = page.locator("#host .readout-box")
        left = float(box.get_attribute("x") or "nan")
        width = float(box.get_attribute("width") or "nan")
        assert left >= 0
        if left > at and left + width > right + 0.5:
            past.append(step)
        page.keyboard.press("ArrowRight")
    assert past == []


# --- PNG ------------------------------------------------------------------------------


def png_size(data: bytes) -> tuple[int, int]:
    """The width and height of a PNG from its header."""
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def test_to_png_is_twice_the_drawn_size_with_the_lines_under_it(page: Any) -> None:
    draw(page, HYDROGRAPH)
    got = page.evaluate(
        f"async () => {{ const {{toPng}} = await import('{KIT}');"
        " const svg = window.__chart.svg; const r = svg.getBoundingClientRect();"
        " const bytes = async (blob) =>"
        "  Array.from(new Uint8Array(await blob.arrayBuffer()));"
        " const bare = await toPng(svg);"
        " const lined = await toPng(svg, {footer: ['Źródło danych: IMGW-PIB',"
        "  'Dane IMGW-PIB zostały przetworzone']});"
        " return {type: bare.type, w: Math.round(r.width), h: Math.round(r.height),"
        "  bare: (await bytes(bare)).slice(0, 24),"
        "  lined: (await bytes(lined)).slice(0, 24), size: bare.size}; }"
    )
    assert got["type"] == "image/png"
    assert png_size(bytes(got["bare"])) == (2 * got["w"], 2 * got["h"])
    assert got["size"] > 5_000  # drawn, not blank
    width, height = png_size(bytes(got["lined"]))
    # The providers' lines under the chart (DEV-20.5): as wide, taller by two rows
    assert width == 2 * got["w"] and height > 2 * got["h"] + 2 * 2 * 11


def test_to_png_inlines_the_styles_and_leaves_the_readout_out(page: Any) -> None:
    draw(page, BAND)
    page.locator("#host svg").focus()
    page.keyboard.press("Home")
    assert page.locator("#host .readout-box").count() == 1
    got = page.evaluate(
        f"async () => {{ const {{svgText}} = await import('{KIT}');"
        " const {text, width} = svgText(window.__chart.svg);"
        " return {text, width}; }"
    )
    text = got["text"]
    assert text.startswith("<svg")
    assert 'xmlns="http://www.w3.org/2000/svg"' in text
    assert f'width="{got["width"]}"' in text
    assert "stroke-dasharray" in text and "tabindex" not in text
    assert "readout" not in text
    # The band keeps its colour in the picture: its fill written into the copy
    copy = ElementTree.fromstring(text)
    band = next(
        element
        for element in copy.iter("{http://www.w3.org/2000/svg}path")
        if "band" in (element.get("class") or "")
    )
    fill = re.search(r"fill:\s*([^;]+)", band.get("style") or "")
    assert fill is not None and fill.group(1).strip() not in ("none", "rgb(0, 0, 0)")


# --- Chart (Preact) and the themes ----------------------------------------------------

CHART_RENDER = """
async () => {
  const htm = (await import('./vendor/htm/htm.mjs')).default;
  const {h, render} = await import('./vendor/preact/preact.mjs');
  const {Chart} = await import('./src/charts/chart.js');
  const html = htm.bind(h);
  window.__render = (id, spec, ref) =>
    render(html`<${Chart} spec=${spec} svgRef=${ref} />`, document.getElementById(id));
  window.__unmount = (id) => render(null, document.getElementById(id));
}
"""
UH = """
const spec = {size: "small", x: {label: "czas [{unit}]", scale: "time", max: 300},
  y: {label: "u [m³/s na 1 mm]"}, readout: true,
  series: [{id: "u", kind: "area", label: "u(t)", data: Array.from({length: 31},
    (_, i) => [i * 10, 1.2 * (i / 9) ** 3 * Math.exp(3 - i / 3)])}],
  marks: [{kind: "peak", x: 90, y: 1.2, label: "qp 1,20 · tp 1:30"}]};
"""


def render_all(page: Any) -> None:
    """Render the hydrograph, the unit hydrograph and the probability plot.

    ``Chart`` draws in an effect, after the render: wait until all three are drawn.
    """
    page.evaluate(CHART_RENDER)
    for host, data in (("host", HYDROGRAPH), ("host2", UH), ("host3", PROBABILITY)):
        page.evaluate(
            f"() => {{ {data} window.__ref_{host} = {{current: null}};"
            f" window.__render('{host}', spec, window.__ref_{host}); }}"
        )
    page.wait_for_function(
        "() => ['host', 'host2', 'host3'].every((id) => window['__ref_' + id].current)"
    )


def colours(page: Any) -> dict[str, str]:
    """Return the computed colours of the drawn charts."""
    found: dict[str, str] = page.evaluate(
        """() => {
          const style = (selector, name) =>
            getComputedStyle(document.querySelector(selector)).getPropertyValue(name);
          return {
            q: style("#host .ser.s1", "stroke"),
            area: style("#host .q-area.s1", "fill"),
            rain: style("#host .bars.bar-p rect", "fill"),
            rainEff: style("#host .bars.bar-pe rect", "fill"),
            peakBox: style("#host .peak-box", "fill"),
            uh: style("#host2 .ser.s1", "stroke"),
            gev: style("#host3 .ser.s1", "stroke"),
            tick: style("#host .tick", "fill"),
          };
        }"""
    )
    return found


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_charts_render_in_both_themes(
    new_tab: Callable[..., Tab], theme: str
) -> None:
    page = open_page(new_tab(theme=theme))
    render_all(page)
    assert page.locator("#host .bars.bar-p rect").count() == 72
    assert page.locator("#host .peak-label").text_content() == (
        "Qmax 60,2 m³/s · 6:20 h"
    )
    assert page.locator("#host2 svg").get_attribute("viewBox") == "0 0 360 178"
    assert page.locator("#host3 .emp > *").count() == 26
    got = colours(page)
    assert got["q"] == INFO[theme]
    assert got["uh"] == INFO[theme]
    assert got["gev"] == INFO[theme]
    assert got["peakBox"] == SURFACE[theme]
    assert got["rain"] != got["rainEff"]
    assert "none" not in (got["area"], got["rain"], got["tick"])
    for host in ("host", "host2", "host3"):
        assert page.evaluate(f"window.__ref_{host}.current.tagName") == "svg"


def test_a_theme_switch_recolours_without_a_redraw(
    new_tab: Callable[..., Tab],
) -> None:
    page = open_page(new_tab(theme="light"))
    render_all(page)
    page.evaluate("window.__q = document.querySelector('#host .ser.s1')")
    before = colours(page)
    page.evaluate("document.documentElement.dataset.theme = 'dark'")
    after = colours(page)
    assert page.evaluate("document.querySelector('#host .ser.s1') === window.__q")
    assert (before["q"], after["q"]) == (INFO["light"], INFO["dark"])
    assert before["rain"] != after["rain"]
    assert after["peakBox"] == SURFACE["dark"]


def test_chart_redraws_its_svg_in_place_keeps_a_range_of_the_same_data_and_unmounts(
    page: Any,
) -> None:
    render_all(page)
    svg = page.locator("#host2 svg")
    page.evaluate("window.__svg = window.__ref_host2.current")
    # A range shown (the keys) outlives a redraw of the same data and goes with new data
    # Chart draws in an effect, after the render: the key waits for the new spec's draw,
    # or that draw, of new data, drops the range the key showed (macOS CI, 2026-12-01)
    page.evaluate(
        f"() => {{ {UH} window.__data = spec.series[0].data; spec.title = 'uh';"
        " window.__render('host2', spec, window.__ref_host2); }"
    )
    expect(svg).to_have_attribute("aria-label", "uh")
    svg.focus()
    page.keyboard.press("+")
    expect(page.locator("#host2 .chart")).to_have_class(
        re.compile(r"nogat-chart-zoomed")
    )
    zoomed = ticks(svg, "middle")
    page.evaluate(
        f"() => {{ {UH} spec.series[0].data = window.__data; spec.title = 'u';"
        " window.__render('host2', spec, window.__ref_host2); }"
    )
    expect(svg).to_have_attribute("aria-label", "u")
    expect(page.locator("#host2 .chart")).to_have_class(
        re.compile(r"nogat-chart-zoomed")
    )
    assert ticks(svg, "middle") == zoomed
    page.evaluate(
        f"() => {{ {UH} spec.series[0].data = spec.series[0].data.map(([t, v]) =>"
        " [t, v * 3]); window.__render('host2', spec, window.__ref_host2); }"
    )
    assert page.evaluate("window.__ref_host2.current === window.__svg")
    expect(page.locator("#host2 .chart")).not_to_have_class(
        re.compile(r"nogat-chart-zoomed")
    )
    expect(
        svg.locator("text.tick[text-anchor=end]").filter(has_text=re.compile(r"^4$"))
    ).to_have_count(1)
    page.evaluate("window.__unmount('host2')")
    assert page.locator("#host2 svg").count() == 0
    assert page.evaluate("window.__ref_host2.current") is None


# --- the charts of the views ----------------------------------------------------------

HG = 'section.section[data-section="hydrograph"]'
MAIN = f'{HG} .view-center [data-chart="main"] .chart'
"""Hydrogram zlewni's main chart: the hyetograph above the hydrograph."""


def open_hydrograph(tab: Tab) -> Page:
    """Open Hydrogram zlewni with the worked example; wait for its result and chart,
    a fitted one (a phone) drawn at its container's settled width."""
    seed_hydrograph(tab)
    tab.open("#hydrograph")
    shows(tab.page, *MOCKUP[("scs", "kirpich", "II")])
    expect(tab.page.locator(f"{MAIN} svg.nogat-chart-svg")).to_be_visible()
    # A fitted chart's first draw reserves the scroll bar's gutter of its view, which
    # narrows the container; the chart draws again at the new width on the resize
    # observer's callback, a frame later (macOS CI, run 48859538760: 348 px for 333)
    tab.page.wait_for_function(
        """(selector) => { const svg = document.querySelector(selector);
          const box = svg.parentElement;
          return !box.classList.contains('nogat-chart-fit')
            || Math.abs(svg.viewBox.baseVal.width - box.clientWidth) <= 1; }""",
        arg=f"{MAIN} svg.nogat-chart-svg",
    )
    return tab.page


def drag(
    page: Page, svg: Locator, start: tuple[float, float], end: tuple[float, float]
) -> None:
    """A mouse drag over a chart between two points, as shares of its SVG's box."""
    svg.scroll_into_view_if_needed()
    box = svg.bounding_box()
    assert box is not None
    x0 = box["x"] + box["width"] * start[0]
    y0 = box["y"] + box["height"] * start[1]
    x1 = box["x"] + box["width"] * end[0]
    y1 = box["y"] + box["height"] * end[1]
    page.mouse.move(x0, y0)
    page.mouse.down()
    page.mouse.move((x0 + x1) / 2, (y0 + y1) / 2, steps=4)
    page.mouse.move(x1, y1, steps=4)
    page.mouse.up()


def flow_ticks(svg: Locator) -> list[float]:
    """The values of the ticks of Q, the main panel's y axis (the SVG's lower half)."""
    found: list[str] = svg.evaluate(
        """(svg) => { const middle = svg.viewBox.baseVal.height / 2;
          return [...svg.querySelectorAll('text.tick[text-anchor="end"]')]
            .filter((tick) => Number(tick.getAttribute('y')) > middle)
            .map((tick) => tick.textContent); }"""
    )
    return [float(label.replace(",", ".").replace("\u2212", "-")) for label in found]


TIME_RANGE = re.compile(r"^\d+:\d{2} – \d+:\d{2}$")
"""The range a time chart's bar shows: „h:mm – h:mm”."""


@pytest.mark.parametrize("width", [1440, 390])
def test_hydrographs_chart_zooms_by_a_drag_and_shows_its_full_range_again(
    new_tab: Callable[..., Tab], width: int
) -> None:
    page = open_hydrograph(new_tab(width=width, height=900 if width > 860 else 844))
    chart = page.locator(MAIN)
    svg = chart.locator("svg.nogat-chart-svg")
    zoom_in = chart.locator(".nogat-chart-zoom-in")
    reset = chart.locator(".nogat-chart-zoom-reset")
    shown = chart.locator(".nogat-chart-zoom-range")
    whole = ticks(svg, "middle")
    peak = max(flow_ticks(svg))
    # Before a zoom the bar under the chart is a lone „+”
    expect(zoom_in).to_be_visible()
    expect(zoom_in).to_have_attribute("aria-label", "Przybliż")
    expect(reset).to_be_hidden()

    # A drag over the end of the recession shows that part, its Q axis fitted to it
    drag(page, svg, (0.78, 0.8), (0.97, 0.8))
    expect(shown).to_have_text(TIME_RANGE)
    assert ticks(svg, "middle") != whole
    assert max(flow_ticks(svg)) < peak
    expect(reset).to_have_text("Cały zakres")
    expect(chart).to_have_class(re.compile(r"nogat-chart-zoomed"))
    # One line under the chart, its buttons at least 24 px (WCAG 2.2 SC 2.5.8)
    bar = chart.locator(".nogat-chart-zoom")
    heights = bar.locator("button:visible").evaluate_all(
        "(buttons) => buttons.map((button) => button.getBoundingClientRect().height)"
    )
    assert min(heights) >= 24
    bar_box = bar.bounding_box()
    assert bar_box is not None and bar_box["height"] < 2 * min(heights)

    reset.click()
    expect(shown).to_be_hidden()
    expect(reset).to_be_hidden()
    expect(zoom_in).to_be_visible()
    assert ticks(svg, "middle") == whole
    # Nothing of the page scrolls sideways, on a phone neither
    assert page.evaluate("document.documentElement.scrollWidth") <= width
    assert svg.evaluate(
        "(svg) => svg.parentElement.scrollWidth <= svg.parentElement.clientWidth"
    )


def test_hydrographs_chart_zooms_by_ctrl_and_the_wheel_by_keys_and_by_its_bar(
    new_tab: Callable[..., Tab],
) -> None:
    page = open_hydrograph(new_tab(height=700))  # low enough for the centre to scroll
    chart = page.locator(MAIN)
    svg = chart.locator("svg.nogat-chart-svg")
    shown = chart.locator(".nogat-chart-zoom-range")
    whole = ticks(svg, "middle")
    svg.scroll_into_view_if_needed()
    box = svg.bounding_box()
    assert box is not None
    point = (box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.8)
    scroller = page.locator(f"{HG} .view-center .view-body")
    # The wheel alone scrolls the page and leaves the chart as it was
    page.mouse.move(*point)
    before = scroller.evaluate("(body) => body.scrollTop")
    page.mouse.wheel(0, 200)
    page.wait_for_function(
        "([selector, before]) => document.querySelector(selector).scrollTop !== before",
        arg=[f"{HG} .view-center .view-body", before],
    )
    assert ticks(svg, "middle") == whole
    expect(shown).to_be_hidden()

    # Ctrl with the wheel zooms around the cursor; the range settles in the bar
    svg.scroll_into_view_if_needed()
    box = svg.bounding_box()
    assert box is not None
    page.mouse.move(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.8)
    page.keyboard.down("Control")
    for _ in range(4):
        page.mouse.wheel(0, -100)
    page.keyboard.up("Control")
    expect(shown).to_have_text(TIME_RANGE)
    assert ticks(svg, "middle") != whole

    # A double click shows the whole again; „+” of the bar zooms, „−” and 0 go back
    page.mouse.dblclick(box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.8)
    expect(shown).to_be_hidden()
    chart.locator(".nogat-chart-zoom-in").click()
    expect(shown).to_have_text(TIME_RANGE)
    chart.locator(".nogat-chart-zoom-out").click()
    expect(shown).to_be_hidden()
    svg.focus()
    page.keyboard.press("End")
    live = chart.locator(".nogat-chart-sr")
    last = live.text_content() or ""
    assert last.startswith("t = ")
    page.keyboard.press("+")
    expect(shown).to_have_text(TIME_RANGE)
    # „+” zoomed around the readout, which stays at its time; the live region says so
    expect(live).to_have_text(f"{last} · {shown.text_content()}")
    page.keyboard.press("0")
    expect(shown).to_be_hidden()
    assert ticks(svg, "middle") == whole


def test_the_png_of_a_zoomed_hydrograph_is_the_range_shown(tab: Tab) -> None:
    page = open_hydrograph(tab)
    chart = page.locator(MAIN)
    svg = chart.locator("svg.nogat-chart-svg")
    drag(page, svg, (0.3, 0.8), (0.6, 0.8))
    expect(chart.locator(".nogat-chart-zoom-range")).to_have_text(TIME_RANGE)
    svg.focus()
    page.keyboard.press("Home")  # a readout shown: never in the picture
    shown = ticks(svg, "middle")
    # The picture's source: the ticks of the range shown, no readout, no selection
    copied = page.evaluate(
        f"async (selector) => {{ const {{svgText}} = await import('{KIT}');"
        " return svgText(document.querySelector(selector)).text; }",
        f"{MAIN} svg.nogat-chart-svg",
    )
    copy = ElementTree.fromstring(copied)
    labels = [
        text.text
        for text in copy.iter("{http://www.w3.org/2000/svg}text")
        if "tick" in (text.get("class") or "").split()
        and text.get("text-anchor") == "middle"
    ]
    assert labels == shown
    assert "readout" not in copied and "zoom-selection" not in copied
    # The export panel's PNG: twice the chart as drawn
    open_part(page, HG, "exports")
    with page.expect_download() as started:
        page.locator(
            f"{HG} .view-panel.right .export-row button", has_text="PNG"
        ).click()
    with open(started.value.path(), "rb") as file:
        data = file.read()
    assert (
        started.value.suggested_filename
        == "hydrolog_hydrograph_kamiennik-swierzawa.png"
    )
    box = svg.bounding_box()
    assert box is not None
    drawn = (math.floor(box["width"] + 0.5), math.floor(box["height"] + 0.5))
    assert png_size(data) == (2 * drawn[0], 2 * drawn[1])
    # The chart stays zoomed after its picture
    expect(chart.locator(".nogat-chart-zoom-range")).to_have_text(TIME_RANGE)


class Fingers:
    """Touch points of DevTools on a page with a touch screen."""

    def __init__(self, page: Page) -> None:
        self.cdp: CDPSession = page.context.new_cdp_session(page)

    def send(self, kind: str, points: list[tuple[float, float]]) -> None:
        touches = [{"x": x, "y": y, "id": n} for n, (x, y) in enumerate(points)]
        self.cdp.send(
            "Input.dispatchTouchEvent", {"type": kind, "touchPoints": touches}
        )

    def slide(
        self,
        start: list[tuple[float, float]],
        end: list[tuple[float, float]],
        steps: int = 8,
    ) -> None:
        """Put the fingers down at ``start`` and move them to ``end``, still down."""
        self.send("touchStart", start)
        for step in range(1, steps + 1):
            share = step / steps
            self.send(
                "touchMove",
                [
                    (x0 + (x1 - x0) * share, y0 + (y1 - y0) * share)
                    for (x0, y0), (x1, y1) in zip(start, end, strict=True)
                ],
            )

    def lift(self) -> None:
        self.send("touchEnd", [])


def test_on_a_phone_the_hydrograph_spans_the_page_and_fingers_read_and_zoom_it(
    new_tab: Callable[..., Tab],
) -> None:
    page = open_hydrograph(new_tab(width=390, height=844, theme="dark", touch=True))
    chart = page.locator(MAIN)
    svg = chart.locator("svg.nogat-chart-svg")
    # Drawn at its container's width (C6), not at 560 px scrolled sideways
    expect(chart).to_have_class(re.compile(r"nogat-chart-fit"))
    drawn = svg.evaluate(
        "(svg) => [svg.viewBox.baseVal.width, svg.getBoundingClientRect().width,"
        " svg.parentElement.clientWidth]"
    )
    assert drawn[0] == pytest.approx(drawn[2], abs=1) and drawn[1] <= drawn[2] + 0.5
    assert drawn[2] < 390
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    svg.evaluate("(svg) => svg.scrollIntoView({block: 'center'})")
    box = svg.bounding_box()
    assert box is not None
    y = box["y"] + box["height"] * 0.7
    fingers = Fingers(page)
    # One finger along the plot reads the values and never selects a range
    fingers.slide(
        [(box["x"] + box["width"] * 0.3, y)], [(box["x"] + box["width"] * 0.6, y)]
    )
    expect(chart.locator(".nogat-chart-sr")).to_have_text(
        re.compile(r"^t = \d+:\d{2} · ")
    )
    fingers.lift()
    expect(chart.locator(".nogat-chart-zoom-range")).to_be_hidden()
    # Two fingers apart pinch it larger
    middle = box["x"] + box["width"] * 0.5
    fingers.slide(
        [(middle - 20, y), (middle + 20, y)],
        [(middle - 80, y), (middle + 80, y)],
    )
    fingers.lift()
    expect(chart.locator(".nogat-chart-zoom-range")).to_have_text(TIME_RANGE)
    chart.locator(".nogat-chart-zoom-reset").click()
    expect(chart.locator(".nogat-chart-zoom-range")).to_be_hidden()


def test_a_nodes_chart_in_network_zooms(tab: Tab) -> None:
    page = open_network(tab)
    compute_network(page)
    chart = page.locator('[data-node-res="OUT"] .chart')
    svg = chart.locator("svg.nogat-chart-svg")
    expect(svg).to_be_visible()
    expect(chart).to_have_class(re.compile(r"nogat-chart-zoomable"))
    whole = ticks(svg, "middle")
    drag(page, svg, (0.35, 0.5), (0.7, 0.5))
    expect(chart.locator(".nogat-chart-zoom-range")).to_have_text(TIME_RANGE)
    assert ticks(svg, "middle") != whole


ST = 'section[data-section="statistics"]'


def test_statistics_density_zooms_and_keeps_its_range_its_probability_plot_never(
    tab: Tab,
) -> None:
    page = open_statistics(tab)
    compute_statistics(page)
    plot = page.locator(f"{ST} .view-center .st-chart .chart")
    density = page.locator(f'{ST} .view-center [data-chart="density"] .chart')
    expect(plot.locator("svg.nogat-chart-svg")).to_be_visible()
    # The probability plot: no bar, no range
    expect(plot).not_to_have_class(re.compile(r"nogat-chart-zoomable"))
    expect(plot.locator(".nogat-chart-zoom")).to_be_hidden()
    plot_svg = plot.locator("svg.nogat-chart-svg")
    plot_ticks = ticks(plot_svg, "middle")
    drag(page, plot_svg, (0.3, 0.5), (0.6, 0.5))
    assert ticks(plot_svg, "middle") == plot_ticks

    # The density: a drag shows a range of Q
    svg = density.locator("svg.nogat-chart-svg")
    whole = ticks(svg, "middle")
    drag(page, svg, (0.2, 0.5), (0.5, 0.5))
    shown = density.locator(".nogat-chart-zoom-range")
    expect(shown).to_have_text(re.compile(r"^\S+ – \S+$"))
    zoomed = ticks(svg, "middle")
    assert zoomed != whole
    # Another combination made active (a row of the table) keeps the range shown
    rows = page.locator(f"{ST} .view-panel.right").get_by_role(
        "region", name="Rozkłady"
    )
    rows.locator("tbody tr").nth(1).locator("th").click()
    expect(
        svg.locator('path.ser.active[data-series="log_normal/l_moments"]')
    ).to_have_count(1)
    expect(shown).to_be_visible()
    assert ticks(svg, "middle") == zoomed
    density.locator(".nogat-chart-zoom-reset").click()
    assert ticks(svg, "middle") == whole


def test_calculators_comparison_of_named_bars_never_zooms(tab: Tab) -> None:
    page = open_calculators(tab)
    compute_comparison(page)
    chart = page.locator('section[data-section="calculators"] .view-center .chart')
    expect(chart.locator("rect.hbar")).to_have_count(6)
    expect(chart).not_to_have_class(re.compile(r"nogat-chart-zoomable"))
    expect(chart.locator(".nogat-chart-zoom")).to_be_hidden()


# A result of `stats regime` reduced to one array of its months, as Wszystkie polecenia
# and Kalkulatory draw a result's first group of series.
MONTHS = """
const {analyzeResult, seriesChartSpec} = await import('./src/forms/result-view.js');
const envelope = {status: "ok", command: "stats regime", notices: [], result: {
  schema: "hydrolog-stats-regime/1", months: [11, 12, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
  pardes_coefficients: [0.8, 0.9, 1.0, 1.1, 1.6, 1.5, 1.0, 0.9, 0.8, 0.8, 0.8, 0.8]}};
const spec = seriesChartSpec(analyzeResult(envelope).series[0], {size: "small"});
"""


def test_a_chart_of_the_months_never_zooms_and_reads_the_months(page: Any) -> None:
    draw(page, MONTHS)
    host = page.locator("#host")
    svg = host.locator("svg")
    months = ticks(svg, "middle")
    assert months[:3] == ["lis", "gru", "sty"] and len(months) == 12
    expect(host).not_to_have_class(re.compile(r"nogat-chart-zoomable"))
    expect(host.locator(".nogat-chart-zoom")).to_be_hidden()
    drag(page, svg, (0.3, 0.5), (0.7, 0.5))
    svg.focus()
    page.keyboard.press("+")
    assert ticks(svg, "middle") == months
    live = host.locator(".nogat-chart-sr")
    page.keyboard.press("Home")
    expect(live).to_have_text(re.compile(r"^listopad · "))
    page.keyboard.press("End")
    expect(live).to_have_text(re.compile(r"^październik · "))
