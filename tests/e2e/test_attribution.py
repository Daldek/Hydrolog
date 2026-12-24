"""The providers' lines in the GUI (Nogat DEV-20, ECO-060, ECO-064), browser.

Against the real server of ``gui_server``: Statystyka przepływów opened from
Archiwista's hand-off of a station's series shows IMGW-PIB's lines in the view's one
strip, from the hand-off's own lines and, for an older hand-off without them, from the
provider its provenance names; Hydrogram zlewni opened from a hand-off whose depth came
from an atlas shows the atlas's lines in its strip as they were given, carries them in
full into the CSV (DEV-20.5's two columns), the hand-off, the print view and the PNG
(taller by its footer), and the welcome dialog lists them; a
result without provider data has no strip, a CSV without those columns and a welcome
dialog of its sentences alone. The strip shows the short lines (S, P, PS, PP) and
„Źródła i warunki”, whose dialog lists every line; no full block stands on screen. The
lines of the providers Hydrolog knows come from ``hydrolog._attribution``.
"""

import csv
import io
import json
import struct
from pathlib import Path
from typing import Any

from playwright.sync_api import Page, expect

from hydrolog._attribution import provider_lines
from tests.e2e.conftest import (
    Tab,
    open_part,
    sources_listed,
    sources_shown,
)
from tests.e2e.test_exports import D15, download, handoff_button, load_file
from tests.e2e.test_hydrograph import MOCKUP, open_hydrograph, shows
from tests.e2e.test_statistics import (
    MAXIMA,
    RIGHT,
    SECTION,
    compute,
    highlight,
    open_handoff,
    visit,
)

HG = 'section.section[data-section="hydrograph"]'
SETS = provider_lines()
IMGW = SETS["imgw"]
ATLAS = {
    "attribution": [
        f"{IMGW['attribution'][0]}, dane pochodzą ze strony "
        "https://klimat.imgw.pl/opady-maksymalne",
        "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu "
        "Badawczego pochodzące ze strony https://klimat.imgw.pl/opady-maksymalne "
        "zostały przetworzone",
        "„Modele probabilistyczne opadów maksymalnych”, Warszawa 2022",
    ],
    "terms_notice": [
        "Regulamin danych atlasu: https://klimat.imgw.pl/opady-maksymalne"
    ],
}
"""The lines of a depth read from IMGW-PIB's atlas (DEV-20.4: its source, that it was
processed, its monograph and its terms), as a hand-off brings them: Hydrolog does not
know them and carries them verbatim (DEV-20.6)."""


def maxima_payload() -> dict[str, Any]:
    """Return the guide's annual maxima as Archiwista's hydrolog-series/1."""
    rows = [line.split(",") for line in MAXIMA.read_text("utf-8").splitlines()[1:]]
    return {
        "schema": "hydrolog-series/1",
        "name": "Raba — Q max",
        "variable": "Q",
        "unit": "m3/s",
        "step": "year",
        "statistic": "max",
        "year_type": "hydrological",
        "years": [int(year) for year, _ in rows],
        "values": [float(value) for _, value in rows],
    }


def archiwista(lines: bool) -> dict[str, Any]:
    """Return Archiwista's hand-off of the maxima, with its lines or (older, before
    Nogat ECO-082, naming IMGW-PIB ``imgw-pib``) without."""
    doc: dict[str, Any] = {
        "schema": "nogat-handoff/1",
        "created_at": "2026-11-13T08:00:00Z",
        "producer": {"tool": "archiwista", "version": "0.4.0" if lines else "0.3.2"},
        "subject": "Raba — maksima roczne",
        "provenance": {
            "series": {
                "source": "imgw" if lines else "imgw-pib",
                "station": "149190310",
            }
        },
    }
    if lines:
        doc["attribution"] = IMGW["attribution"]
        doc["terms_notice"] = IMGW["terms_notice"]
    doc["payload"] = maxima_payload()
    return doc


def test_statistics_from_archiwista_shows_imgws_lines_with_the_result(
    new_tab: Any, tmp_path: Path
) -> None:
    expected = [*IMGW["attribution"], *IMGW["terms_notice"]]
    # the hand-off's own lines, then an older one's provider named by its provenance
    for given in (True, False):
        page = visit(new_tab())
        open_handoff(page, archiwista(given), tmp_path)
        highlight(page, "100")
        response = compute(page)
        sent = response.request.post_data_json
        assert sent is not None
        assert sent["attribution"] == expected
        envelope = response.json()
        assert envelope["attribution"] == IMGW["attribution"]
        assert envelope["terms_notice"] == IMGW["terms_notice"]
        # One strip under the centre: IMGW-PIB's S and P, every line in its dialog
        assert sources_shown(page, SECTION) == IMGW["attribution"]
        assert sources_listed(page, SECTION) == expected
        # No full block on screen: not under the results, nor in the hand-off's card
        expect(page.locator(f"{SECTION} footer.attribution:visible")).to_have_count(0)
        card = page.locator(
            f'{SECTION} [data-handoff-source="archiwista"] '
            '[data-attribution="handoff"] p'
        )
        expect(card).to_have_text(expected)
        expect(card.first).to_be_hidden()
        # The quantiles' CSV carries them in its two trailing columns
        open_part_statistics(page)
        _, data = download(
            page, page.locator(f"{RIGHT} .export-row button", has_text="CSV")
        )
        rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
        assert rows[0][-2:] == ["attribution", "terms_notice"]
        assert [row[-2] for row in rows[1:3]] == IMGW["attribution"]
        assert [row[-1] for row in rows[1:3] if row[-1]] == IMGW["terms_notice"]


def test_an_older_chmu_handoff_shows_and_sends_on_one_cp(
    new_tab: Any, tmp_path: Path
) -> None:
    """Nogat ECO-071: a hand-off of before it says in parentheses how ČHMÚ's data were
    processed, twice; the page and the run give the one CP."""
    chmu = SETS["chmu"]["attribution"]
    doc = archiwista(False)
    doc["attribution"] = [
        chmu[0],
        "Dane ČHMÚ zostały przetworzone (normalizacja i zmiana formatu)",
        "Dane ČHMÚ zostały przetworzone (obliczenia hydrologiczne programem Hydrolog)",
    ]
    page = visit(new_tab())
    open_handoff(page, doc, tmp_path)
    card = page.locator(
        f'{SECTION} [data-handoff-source="archiwista"] [data-attribution="handoff"] p'
    )
    expect(card).to_have_text(chmu)
    highlight(page, "100")
    envelope = compute(page).json()
    assert envelope["attribution"] == chmu
    assert sources_listed(page, SECTION) == chmu


def test_a_handoff_without_lines_names_its_provider_by_new_or_older_names(
    tab: Tab,
) -> None:
    """Nogat ECO-082: a hand-off without lines names its provider IMGW, CHMU or a
    dataset key; one written before names it IMGW-PIB, CHMI or ``cz.chmi.…``, still
    recognised."""
    tab.open()
    names = [
        "IMGW",
        "imgw-pib",
        "IMGW-PIB",
        "pl.imgw.hydro_daily",
        "CHMU",
        "ČHMÚ",
        "cz.chmu.hydro_daily",
        "CHMI",
        "cz.chmi.hydro_daily",
        "chmu-x",
    ]
    got = tab.page.evaluate(
        """async ([names, sets]) => {
          const a = await import('./src/attribution.js');
          const session = {attribution: sets};
          return names.map((source) =>
            a.receivedLines({provenance: {series: {source}}}, session).attribution);
        }""",
        [names, SETS],
    )
    chmu = SETS["chmu"]["attribution"]
    assert got == [*[IMGW["attribution"]] * 4, *[chmu] * 5, []]


def open_part_statistics(page: Page) -> None:
    """Open Statystyka's part „Eksport” of the panel Wyniki."""
    part = page.locator(f'{RIGHT} details[data-part="exports"]')
    if part.get_attribute("open") is None:
        part.locator("summary").click()
    expect(part).to_have_attribute("open", "")


def png_height(data: bytes) -> int:
    """Return the height of a PNG from its IHDR."""
    return int(struct.unpack(">I", data[20:24])[0])


def test_hydrograph_of_a_handoff_shows_and_carries_the_lines_of_its_depth(
    tab: Tab, tmp_path: Path
) -> None:
    expected = [*ATLAS["attribution"], *ATLAS["terms_notice"]]
    handed = tmp_path / "atlas.handoff.json"
    handed.write_text(json.dumps({**D15, **ATLAS}), encoding="utf-8")
    page = open_hydrograph(tab)
    with page.expect_request(
        lambda request: (
            "/api/v1/hydrograph/generate" in request.url
            and "attribution" in (request.post_data_json or {})
        )
    ) as sent:
        load_file(page, HG, handed)
    shows(page, *MOCKUP[("scs", "kirpich", "II")])
    assert (sent.value.post_data_json or {})["attribution"] == expected
    right = f"{HG} .view-panel.right"
    # The strip shows the source and that it was processed; every line is in its dialog
    assert sources_shown(page, HG) == ATLAS["attribution"][:2]
    assert sources_listed(page, HG) == expected
    strip = page.locator(f"{HG} .view-center nogat-sources")
    expect(
        strip.locator('a[href="https://klimat.imgw.pl/opady-maksymalne"]').first
    ).to_be_visible()
    expect(page.locator(f"{HG} footer.attribution:visible")).to_have_count(0)

    # CSV: the hydrograph with DEV-20.5's two columns, one line per cell from the top
    open_part(page, HG, "exports")
    _, data = download(
        page, page.locator(f"{right} .export-row button", has_text="CSV")
    )
    rows = list(csv.reader(io.StringIO(data.decode("utf-8"))))
    assert rows[0] == [
        "time_min",
        "discharge_m3s",
        "precipitation_mm",
        "effective_precipitation_mm",
        "attribution",
        "terms_notice",
    ]
    assert [row[4] for row in rows[1:4]] == ATLAS["attribution"]
    assert [row[5] for row in rows[1:3] if row[5]] == ATLAS["terms_notice"]
    assert {row[4] for row in rows[4:]} == {""}

    # PNG: the chart with the lines drawn below, so taller than the chart alone
    svg = page.locator(f'{HG} .view-center [data-chart="main"] svg').first
    drawn = svg.evaluate("(svg) => Math.round(svg.getBoundingClientRect().height)")
    _, image = download(
        page, page.locator(f"{right} .export-row button", has_text="PNG")
    )
    assert png_height(image) > 2 * drawn

    # The hand-off carries both arrays
    _, written = download(page, handoff_button(page, HG, "file"))
    doc = json.loads(written)
    assert doc["attribution"] == ATLAS["attribution"]
    assert doc["terms_notice"] == ATLAS["terms_notice"]

    # On paper: the full lines at the end of the results; no strip
    page.emulate_media(media="print")
    expect(page.locator(f"{right} footer.attribution")).to_be_visible()
    printed = page.locator(f'{right} footer.attribution[data-attribution="result"] p')
    expect(printed).to_have_text(expected)
    expect(strip).to_be_hidden()
    page.emulate_media(media="screen")

    # The welcome dialog, opened from „Instrukcja”, lists the lines of the page's data
    page.get_by_role("link", name="Instrukcja", exact=True).click()
    welcome = page.locator("dialog.welcome")
    expect(welcome).to_be_visible()
    listed = welcome.locator("[data-welcome-sources] li")
    expect(listed).to_have_text(expected)


def test_the_welcome_of_a_first_visit_has_its_sentences_alone(
    new_tab: Any,
) -> None:
    tab = new_tab(welcome=True)
    tab.open()
    welcome = tab.page.get_by_role("dialog", name="Witaj w Hydrologu")
    expect(welcome).to_be_visible()
    expect(welcome.locator("[data-welcome-sources]")).to_have_count(0)
    expect(tab.page.locator("nogat-sources:visible")).to_have_count(0)


def test_a_result_without_provider_data_has_no_footer_and_no_columns(tab: Tab) -> None:
    page = visit(tab)
    page.locator(f"{SECTION} .step").first.get_by_role("radio", name="Wklej").click()
    values = [line.split(",")[1] for line in MAXIMA.read_text("utf-8").splitlines()[1:]]
    page.locator(f"{SECTION} #st-values").fill("; ".join(values))
    highlight(page, "100")
    response = compute(page)
    assert "attribution" not in (response.request.post_data_json or {})
    assert "attribution" not in response.json()
    expect(page.locator(f"{SECTION} footer.attribution")).to_have_count(0)
    expect(page.locator(f"{SECTION} nogat-sources")).to_be_hidden()
    open_part_statistics(page)
    _, data = download(
        page, page.locator(f"{RIGHT} .export-row button", has_text="CSV")
    )
    header = data.decode("utf-8").splitlines()[0]
    assert "attribution" not in header and "terms_notice" not in header
