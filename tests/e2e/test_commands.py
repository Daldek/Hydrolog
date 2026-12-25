"""„Wszystkie polecenia” in Chromium.

Against the real server of ``gui_server`` (its catalog and workers, the routes
``api/v1/<group>/<verb>`` of ``hydrolog server`` and ``statystyk/api/v1/<group>/<verb>``
of Statystyk's server beside it, Nogat ECO-108): a first visit chooses no command and
sends no run, a hint says what to do and links the guide's worked example; the list
offers every command the server serves less those the GUI leaves out (``config show``,
``commands guide``, ``commands batch`` and the group ``view``), with Statystyk's
analyses (``statystyk series …``, ``statystyk aggregate …``) after Hydrolog's ``stats``
and none of the commands Statystyk and Meteorolog took over, by group under Polish
titles, with the catalogs' Polish summaries; its search folds case and diacritics, and
a command is chosen in the list or by the hash. A form opens empty. The forms of ``uh
nash`` and ``scs effective`` check the catalog's bounds and the members of the chosen
``one_of`` group before a run and send only that group (``uh nash`` in the query of a
``GET``, ``scs effective`` as the JSON of a ``POST``), and show the meanings of the
allowed values; the line shown is the CLI's line of the options sent; a library error of
a relation, a problem document of the server, stands on the field it names in Polish.
No form offers an option naming a file, nor ``force`` and ``check`` of the files a
command writes: a series read from a CSV file in the browser feeds ``route lag`` as
Hydrolog reading the file does, and the guide's station file read for ``stats regime``
(„Z pliku CSV…” of its values) fills the values and the dates and gives the result of
``hydrolog stats regime`` on the file. A result exports CSV, JSON, a PNG twice the
chart's size and its call (CLI, Python, MCP); the inputs, not the results, survive a
reload until „Wyczyść”, which returns to the first visit (no command, the bare hash, the
hint); a phone in the dark theme runs a command through the sheets without scrolling
sideways. ``statystyk series trend`` runs pasted values on Statystyk's route, its call
(CLI, Python, MCP) naming Statystyk; ``statystyk aggregate monthly`` and Hydrolog's
``stats characteristic`` give, of the guide's station file read in the browser, what
each program gives reading the file; an old address of a meteorological statistic opens
no command and says that Meteorolog computes it now.
"""

import contextlib
import csv
import io
import json
import math
import re
import struct
import urllib.parse
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from playwright.sync_api import Locator, Page, Request, Response, expect
from statystyk import TOOL as STATYSTYK
from szkarpawa.server._problems import from_document
from szkarpawa.server._routes import query_options, served_commands

from hydrolog.cli import main
from hydrolog.tool import TOOL
from tests.e2e.conftest import NASH_TYPED, Tab, type_nash

NASH = "uh nash"
"""The command of the guide's worked example (guide/#example-commands)."""
LEFT_OUT = frozenset(
    {
        "gui serve",
        "soil hsg",
        "soil hsg-stats",
        "config show",
        "commands guide",
        "commands batch",
        "view attribution",
    }
)
"""The catalog's commands the list leaves out: those the server does not serve (no
``rest``: ``gui serve``, and ``soil hsg`` and ``soil hsg-stats``, whose rasters have no
inline form), those the GUI does not offer (``config show``, ``commands
guide``, ``commands batch``) and the views it reads for itself (the group ``view``)."""
FRAMEWORK = frozenset({"commands", "config", "view"})
"""Statystyk's groups the list leaves out: its framework's (catalog, settings, batch)
and the views; of Statystyk the GUI offers the analyses only."""
TREND = "statystyk series trend"
MONTHLY = "statystyk aggregate monthly"
RUN = re.compile(r"/api/v1/(?!commands/|view/)[a-z]+/[a-z-]+$")
"""The path of a run: a command's route (Hydrolog's or, under ``statystyk/``,
Statystyk's), not the page's reads of the catalogs (``commands list``, ``commands
schema``) or of the providers' lines (``view``)."""
FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
FLOOD_INFLOW = FIXTURES / "flood_inflow.csv"
STATION = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "hydrolog"
    / "gui"
    / "web"
    / "guide"
    / "examples"
    / "hydrolog_station-series_example.csv"
)
"""The guide's station file (Obserwator's export of daily H, Q and T, five years)."""
POL = 'section[data-section="commands"]'
"""The section: other sections use the same classes (lists, forms, panels)."""
HEAD = f"{POL} .cmd-form .cmd-head code"
BADGE = ".topbar .badge.status"
RIGHT = f"{POL} .view-panel.right"
HYETOGRAPH = "2,5; 5; 12,5; 15; 8; 4; 3"
"""The third example of ``scs effective``, typed with decimal commas."""
# The list as rendered: each group's heading and the commands under it.
GROUPED = """list => [...list.children].reduce((groups, li) => {
  if (li.classList.contains('cmd-group')) groups.push([li.textContent, []]);
  else if (li.dataset.command) groups.at(-1)[1].push(li.dataset.command);
  return groups;
}, [])"""
OPTION_OF = (
    "fields => fields.map((field) => field.closest('[data-option]').dataset.option)"
)
# What scrolls sideways: the page, or the body of an open sheet.
SIDEWAYS = """() => [document.documentElement,
  ...document.querySelectorAll('.view-panel.open .view-panel-body')]
  .filter((element) => element.scrollWidth > element.clientWidth)
  .map((element) => element.className || element.tagName)"""


def tool_of(command: str) -> tuple[Any, str]:
    """Return the program's tool and the catalog's name of ``command`` as the page names
    it: Statystyk's ``series trend`` of ``statystyk series trend``, else Hydrolog's."""
    program, _, name = command.partition(" ")
    return (STATYSTYK, name) if program == "statystyk" else (TOOL, command)


def entry(command: str) -> dict[str, Any]:
    """Return the catalog entry (commands-1) of ``command`` (the page's name)."""
    tool, name = tool_of(command)
    document: dict[str, Any] = tool.command_schema(name).to_dict()
    return dict(document["commands"][0])


def group_of(command: str) -> str:
    """Return the group of ``command`` (the page's name), without the program."""
    return tool_of(command)[1].split(" ")[0]


def offered(tab: Tab) -> list[str]:
    """Return the page's names of the commands the list offers: those ``GET
    api/v1/commands/list`` gives a route (``rest``), less ``LEFT_OUT``, with the
    analyses of ``GET statystyk/api/v1/commands/list`` (not ``FRAMEWORK``) after
    Hydrolog's group ``stats``, each named ``statystyk <group> <verb>``."""

    def listed(path: str) -> list[dict[str, Any]]:
        commands: list[dict[str, Any]] = tab.page.request.get(tab.base + path).json()[
            "result"
        ]["commands"]
        return [item for item in commands if item["rest"]]

    own = [
        item["name"]
        for item in listed("api/v1/commands/list")
        if item["name"] not in LEFT_OUT
    ]
    analyses = [
        f"statystyk {item['name']}"
        for item in listed("statystyk/api/v1/commands/list")
        if group_of(item["name"]) not in FRAMEWORK
    ]
    after = max(index for index, name in enumerate(own) if group_of(name) == "stats")
    return [*own[: after + 1], *analyses, *own[after + 1 :]]


def is_run(url: str) -> bool:
    """Return whether ``url`` is a run of a command (``RUN``)."""
    return RUN.search(urllib.parse.urlsplit(url).path) is not None


def options_sent(request: Request) -> dict[str, Any]:
    """Return the options a call of a command's route sent: the JSON body of a
    ``POST``, or the query of a ``GET`` read as the server reads it."""
    if request.method == "POST":
        options = request.post_data_json
        assert isinstance(options, dict)
        return options
    parts = urllib.parse.urlsplit(request.url)
    name = " ".join(parts.path.split("/")[-2:])
    served = next(item for item in served_commands(TOOL) if item.command.name == name)
    return query_options(served, urllib.parse.parse_qsl(parts.query))


def open_section(tab: Tab, command: str | None = None) -> Page:
    """Open the section at ``command``'s hash (its group and verb, without the
    program: ``#commands/series/trend``), or bare; wait for its form or hint."""
    path = tool_of(command)[1].replace(" ", "/") if command else ""
    tab.open(f"#commands/{path}" if command else "#commands")
    if command:
        expect(tab.page.locator(HEAD)).to_have_text(command)
    else:
        expect(tab.page.locator(f'{POL} [data-empty="commands"]')).to_be_attached()
    return tab.page


def option(page: Page, name: str) -> Locator:
    """Return the field of the option ``name`` in the form."""
    return page.locator(f'{POL} .cmd-form [data-option="{name}"]')


def number(page: Page, name: str) -> Locator:
    """Return the text box of the option ``name``."""
    return option(page, name).locator("input")


def panes(page: Page) -> Locator:
    """Return the choices of the form's ``one_of`` panes, in catalog order."""
    return page.locator(f'{POL} .cmd-form .one-of [role="radio"]')


def pane_options(page: Page) -> list[str]:
    """Return the options shown in the chosen ``one_of`` pane."""
    shown: list[str] = page.locator(
        f"{POL} .cmd-form .one-of .pane [data-option]"
    ).evaluate_all("fields => fields.map((field) => field.dataset.option)")
    return shown


def run(page: Page) -> Response:
    """Press „Uruchom” and return the server's answer to the run it sends."""
    with page.expect_response(lambda response: is_run(response.url)) as answer:
        page.get_by_role("button", name="Uruchom").click()
    return answer.value


def sent(response: Response) -> dict[str, Any]:
    """Return the options a run sent (``options_sent``)."""
    return options_sent(response.request)


def call(panel: Locator, view: str) -> str:
    """Show the call of a result in ``view`` (``cli``, ``py``, ``mcp``); return it."""
    shown = panel.locator(".cli pre")
    if view != "cli":
        names = {"py": "Python", "mcp": "MCP"}
        panel.locator(".cli-head").get_by_role("radio", name=names[view]).click()
    expect(shown).to_have_attribute("data-view", view)
    program = r"^(?:hydrolog|statystyk) "
    expect(shown).to_have_text(re.compile(program if view == "cli" else r"\S"))
    return shown.text_content() or ""


def one_line(shown: str) -> str:
    """Join a command line the panel wraps at `` --`` with ``\\``."""
    return shown.replace(" \\\n  ", " ")


def shown_options(page: Page) -> set[str]:
    """Return the options the form shows, „Opcje dodatkowe” opened."""
    more = page.locator(f"{POL} .cmd-form details.more")
    if more.count() and more.get_attribute("open") is None:
        more.locator("summary").click()
        expect(more).to_have_attribute("open", "")
        # The fields come with the toggle event, a task after `open` (macOS CI)
        expect(more.locator("[data-option]")).to_have_count(
            int(more.locator("summary .meta").inner_text())
        )
    shown: list[str] = page.locator(f"{POL} .cmd-form [data-option]").evaluate_all(
        "fields => fields.map((field) => field.dataset.option)"
    )
    return set(shown)


def download(page: Page, trigger: Locator) -> tuple[str, bytes]:
    """Click ``trigger``; return the name and the bytes of the download it starts."""
    with page.expect_download() as started:
        trigger.click()
    return started.value.suggested_filename, Path(started.value.path()).read_bytes()


# --- the list ------------------------------------------------------------------


def test_a_first_visit_chooses_no_command_and_runs_nothing(tab: Tab) -> None:
    runs: list[str] = []
    tab.page.on(
        "request",
        lambda request: runs.append(request.url) if is_run(request.url) else None,
    )
    page = open_section(tab)
    hint = page.locator(f'{POL} [data-empty="commands"]')
    expect(hint).to_contain_text("Wybierz polecenie z listy")
    expect(hint.get_by_role("link")).to_have_attribute(
        "href", "guide/#example-commands"
    )
    expect(page.locator(f"{POL} .cmd-form")).to_have_count(0)
    expect(page.locator(f"{POL} .cmd-item button[aria-current]")).to_have_count(0)
    expect(page.get_by_role("button", name="Uruchom")).to_be_disabled()
    expect(page.locator(".crumb-context")).to_have_text(
        re.compile(r"^\d+ polece(?:nie|nia|ń) w \d+ grupach$")
    )
    assert runs == []


def test_the_list_offers_the_servers_commands_under_polish_titles(tab: Tab) -> None:
    page = open_section(tab)
    names = offered(tab)
    catalog = [
        item["name"]
        for item in TOOL.list_commands().to_dict()["commands"]
        if item["name"] not in LEFT_OUT
    ]
    analyses = [
        f"statystyk {item['name']}"
        for item in STATYSTYK.list_commands().to_dict()["commands"]
        if group_of(item["name"]) not in FRAMEWORK
    ]
    after = catalog.index("stats runoff-volume") + 1  # the last of Hydrolog's stats
    assert names == [*catalog[:after], *analyses, *catalog[after:]]
    # Hydrolog's 47 commands less the seven left out, and Statystyk's 12 analyses; no
    # meteorology (Meteorolog's)
    assert len(names) == 52
    assert not [name for name in names if group_of(name) == "meteo"]

    items = page.locator(f"{POL} .cmd-list .cmd-item")
    expect(items).to_have_count(len(names))
    # Each command under its group, the groups in the list's order, each with a title
    groups: dict[str, list[str]] = {}
    for name in names:
        groups.setdefault(group_of(name), []).append(name)
    shown = page.locator(f"{POL} .cmd-list").evaluate(GROUPED)
    assert [(heading.split(" · ")[0], under) for heading, under in shown] == list(
        groups.items()
    )
    assert all(heading.partition(" · ")[2] for heading, _ in shown), shown
    expect(page.locator(f"{POL} .cmd-tools select option")).to_have_count(
        len(groups) + 1
    )
    # The summaries are the catalog's Polish ones, once each command's entry is in
    summaries = [entry(name)["i18n"]["pl"]["summary"] for name in names]
    expect(items.locator("button > span")).to_have_text(summaries)


def test_the_search_folds_case_and_diacritics_and_clearing_restores_the_list(
    tab: Tab,
) -> None:
    page = open_section(tab)
    total = len(offered(tab))
    items = page.locator(f"{POL} .cmd-list .cmd-item")
    expect(items).to_have_count(total)
    search = page.get_by_role("searchbox")

    # A word of one Polish summary in capitals, an English name with a space for its
    # hyphen, the Polish word without its diacritics: each change shows another hit
    for query, hit in (
        ("NIŻÓWEK", "stats low-flow"),
        ("level pool", "route level-pool"),
        ("nizowek", "stats low-flow"),
    ):
        search.fill(query)
        expect(items).to_have_count(1)
        expect(items).to_have_attribute("data-command", hit)
        expect(page.locator(f"{POL} .cmd-list .cmd-group")).to_have_text(
            re.compile(f"^{hit.split(' ')[0]} · ")
        )
    search.fill("zzz-nic-takiego")
    expect(items).to_have_count(0)
    expect(page.locator(f"{POL} .cmd-list .cmd-empty")).to_be_visible()
    search.fill("")
    expect(items).to_have_count(total)

    # A group narrows the list to its commands, and back
    routes = [name for name in offered(tab) if name.startswith("route ")]
    groups = page.locator(f"{POL} .cmd-tools select")
    groups.select_option("route")
    expect(items).to_have_count(len(routes))
    expect(page.locator(f"{POL} .cmd-list .cmd-group")).to_have_count(1)
    groups.select_option("")
    expect(items).to_have_count(total)


def test_a_command_chosen_in_the_list_is_in_the_hash_and_a_hash_opens_it(
    tab: Tab,
) -> None:
    page = open_section(tab)
    lag = page.locator(f'{POL} .cmd-item[data-command="route lag"] button')
    lag.click()
    expect(page.locator(HEAD)).to_have_text("route lag")
    assert page.evaluate("location.hash") == "#commands/route/lag"
    expect(lag).to_have_attribute("aria-current", "true")
    expect(page.locator(".crumb-context")).to_contain_text("route lag")

    page.evaluate("location.hash = '#commands/scs/effective'")
    expect(page.locator(HEAD)).to_have_text("scs effective")
    expect(
        page.locator(f'{POL} .cmd-item[data-command="scs effective"] button')
    ).to_have_attribute("aria-current", "true")
    expect(lag).not_to_have_attribute("aria-current", "true")

    # A command the server does not offer: its hash opens the last one chosen, once
    # stored (an effect after the next frame, later on a slower runner)
    page.wait_for_function(
        "() => JSON.parse(localStorage.getItem('hydrolog-gui/commands/1'))"
        "?.command === 'scs effective'"
    )
    page.evaluate("location.hash = '#commands/gui/serve'")
    page.reload()
    expect(page.locator(HEAD)).to_have_text("scs effective")
    expect(page.locator(f'{POL} .cmd-item[data-command="gui serve"]')).to_have_count(0)


def test_a_command_whose_entry_fails_to_load_says_so_until_a_reload(tab: Tab) -> None:
    def lag_entry(url: str) -> bool:
        # The entry of `route lag`: GET api/v1/commands/schema?command=route+lag
        parts = urllib.parse.urlsplit(url)
        return parts.path.endswith("/api/v1/commands/schema") and (
            urllib.parse.parse_qs(parts.query) == {"command": ["route lag"]}
        )

    failure = from_document(
        {"code": "internal_error", "message": "boom"},
        tool=TOOL.name,
        instance="/api/v1/commands/schema",
        lang="pl",
    )
    tab.page.route(
        lag_entry,
        lambda route: route.fulfill(
            status=failure["status"],
            content_type="application/problem+json",
            body=json.dumps(failure),
        ),
    )
    tab.open("#commands/route/lag")
    page = tab.page
    # The form's place says why it is empty, not „Wczytywanie opisu polecenia…”
    expect(page.locator(f'{POL} .view-panel.left [role="alert"]')).to_have_text(
        "Nie udało się wczytać opisu polecenia: boom (EN)"
    )
    expect(page.locator(f"{POL} .cmd-form")).to_have_count(0)
    expect(page.get_by_text("Wczytywanie opisu polecenia…")).to_have_count(0)
    expect(page.get_by_role("button", name="Uruchom")).to_be_disabled()

    # A reload asks the server again
    page.unroute(lag_entry)
    page.reload()
    expect(page.locator(HEAD)).to_have_text("route lag")
    expect(page.locator(f'{POL} .view-panel.left [role="alert"]')).to_have_count(0)


# --- uh nash -------------------------------------------------------------------


def test_uh_nash_checks_its_bounds_and_runs_through_the_server(tab: Tab) -> None:
    page = open_section(tab, NASH)
    # The form opens empty: no example of the catalog in it
    fields = page.locator(
        f'{POL} .cmd-form input[type="text"], {POL} .cmd-form textarea'
    )
    assert fields.evaluate_all("items => items.map((item) => item.value)") == [""] * (
        fields.count()
    )
    for name in NASH_TYPED:
        # numbers are not words: no spell-check underlines
        expect(number(page, name)).to_have_attribute("spellcheck", "false")
    expect(panes(page).first).to_have_attribute("aria-checked", "true")
    assert set(pane_options(page)) == {"n", "k_min"}
    # Empty required fields: not „formularz poprawny” before a run shows them
    state = page.locator(f"{POL} .form-state")
    expect(state).to_have_text("uzupełnij pola wymagane")
    type_nash(page)
    expect(state).to_have_text("formularz poprawny")

    badge = page.locator(BADGE)
    start = page.get_by_role("button", name="Uruchom")
    area = option(page, "area_km2")
    number(page, "area_km2").fill("0")
    expect(area.locator(".err")).to_have_text(
        "Musi być większa od 0 (podano 0) · exclusive_minimum"
    )
    expect(number(page, "area_km2")).to_have_attribute("aria-invalid", "true")
    expect(start).to_be_disabled()
    expect(badge).to_have_attribute("data-state", "invalid")
    number(page, "area_km2").fill("45,3")
    expect(area.locator(".err")).to_have_count(0)
    expect(start).to_be_enabled()

    response = run(page)
    assert response.ok
    # Its options are scalars: a GET of its route with them in the query
    assert response.request.method == "GET"
    assert urllib.parse.urlsplit(response.url).path == "/api/v1/uh/nash"
    assert sent(response) == {"area_km2": 45.3, "n": 3, "k_min": 30}
    result = response.json()["result"]
    expect(badge).to_have_attribute("data-state", "ok")
    expect(badge).to_have_text("Wynik aktualny")
    right = page.locator(RIGHT)
    # The tiles of the mockup, n, K, t_lag = n·K and q_p, in Polish numbers
    expect(right.locator(".summary .kpi .v")).to_have_text(
        ["3", "30 min", "90 min", "6,797 m³/s na 1 mm"]
    )
    expect(page.locator(f"{POL} .view-center .dtable tbody tr")).to_have_count(
        len(result["times_min"])
    )
    expect(right.locator(".chart svg")).to_be_visible()
    assert one_line(call(right, "cli")) == TOOL.format_command(NASH, sent(response))

    # A change makes the result stale; the inputs of the result make it current again
    number(page, "timestep_min").fill("10")
    expect(badge).to_have_attribute("data-state", "stale")
    number(page, "timestep_min").fill("")
    expect(badge).to_have_attribute("data-state", "ok")


def test_a_library_relation_error_stands_on_the_field_it_names(tab: Tab) -> None:
    page = open_section(tab, NASH)
    lutz_group = entry(NASH)["one_of"][1]
    type_nash(page)  # n and K typed in their group, then another group chosen
    start = page.get_by_role("button", name="Uruchom")
    panes(page).nth(1).click()  # Lutz
    # Every member of the chosen group is required, checked when a run is asked for
    start.click()
    invalid = page.locator(f'{POL} .cmd-form [aria-invalid="true"]')
    expect(invalid).to_have_count(len(lutz_group))
    assert set(invalid.evaluate_all(OPTION_OF)) == set(lutz_group)
    expect(invalid.first).to_be_focused()
    expect(start).to_be_disabled()
    lutz = {
        "lutz_length_km": "4",
        "lutz_centroid_length_km": "8,2",  # Lc > L, which only the library checks
        "lutz_slope_m_per_m": "0,023",
        "lutz_manning_n": "0,035",
    }
    for name, text in lutz.items():
        number(page, name).fill(text)

    response = run(page)
    error = response.json()
    # A problem document that is also hydrolog-error/1, its title in Polish
    assert response.status == 400
    assert response.headers["content-type"] == "application/problem+json"
    assert (error["code"], error["title"]) == (
        "validation_error",
        "Nieprawidłowe dane wejściowe",
    )
    # The library names the field of the relation (Lc of Lutz) and the relation
    assert error["details"]["option"] == "lutz_centroid_length_km"
    assert error["details"]["constraint"] == "centroid_within_length"
    # Only the chosen group is sent: neither n nor k_min typed in the other one
    assert set(sent(response)) == {"area_km2", *lutz}

    centroid = option(page, "lutz_centroid_length_km")
    expect(number(page, "lutz_centroid_length_km")).to_have_attribute(
        "aria-invalid", "true"
    )
    # The relation in Polish, the reason of the library beside it
    expect(centroid.locator(".err")).to_have_text(
        "Długość do środka ciężkości Lc nie może być większa od długości cieku L: "
        "obie biegną wzdłuż cieku głównego od przekroju zamykającego, Lc do punktu "
        "najbliższego środka ciężkości zlewni, L do działu wodnego"
        " · outside_physical_range"
    )
    box = page.locator(f"{POL} .cmd-form .form-errors")
    expect(box).to_have_count(0)  # nothing left for the box above the form
    badge = page.locator(BADGE)
    expect(badge).to_have_attribute("data-state", "error")
    expect(badge).to_have_text("Błąd danych")
    expect(start).to_be_disabled()  # the same data would fail again

    # A change takes the error away; corrected data run
    number(page, "lutz_centroid_length_km").fill("2")
    expect(centroid.locator(".err")).to_have_count(0)
    expect(start).to_be_enabled()
    assert run(page).ok
    expect(badge).to_have_attribute("data-state", "ok")


# --- scs effective -------------------------------------------------------------


def test_scs_effective_under_a_prefix_sends_only_the_chosen_pane(
    new_tab: Callable[..., Tab],
) -> None:
    tab = new_tab(prefixed=True)
    page = open_section(tab, "scs effective")
    scs = entry("scs effective")
    paths = {item["name"] for item in scs["options"] if item.get("path_role")}
    # The pane of the file is not offered, the panes of its total and its hyetograph
    # are, each by its index in the catalog
    groups = [
        (index, group)
        for index, group in enumerate(scs["one_of"])
        if not paths.intersection(group)
    ]
    assert groups == [(0, ["precipitation_mm"]), (1, ["values"])]
    members = {name for _, group in groups for name in group}
    expect(panes(page)).to_have_count(len(groups))
    for shown, (index, group) in enumerate(groups):
        panes(page).nth(shown).click()
        expect(page.locator(f"{POL} .cmd-form .one-of .pane")).to_have_attribute(
            "data-pane", str(index)
        )
        assert set(group) <= set(pane_options(page))
        for name in members - set(group) | paths | {"value_column"}:
            expect(option(page, name)).to_have_count(0)

    # AMC: its allowed values with their meanings, the chosen one's below (the default)
    amc = next(item for item in scs["options"] if item["name"] == "amc")
    meanings = amc["i18n"]["pl"]["enum"]
    values = [item["value"] for item in amc["enum"]]
    field = option(page, "amc")
    choices = field.get_by_role("radio")
    expect(choices).to_have_text(values)
    assert choices.evaluate_all("items => items.map((item) => item.title)") == [
        meanings[value] for value in values
    ]
    default = field.get_by_role("radio", name=amc["default"], exact=True)
    expect(default).to_have_attribute("aria-checked", "true")
    expect(field.locator(".meaning")).to_have_text(
        f"{amc['default']} {meanings[amc['default']]}"
    )
    field.get_by_role("radio", name="III", exact=True).click()
    expect(field.locator(".meaning")).to_have_text(f"III {meanings['III']}")

    # CN above its maximum
    start = page.get_by_role("button", name="Uruchom")
    number(page, "cn").fill("150")
    expect(option(page, "cn").locator(".err")).to_have_text(
        "Najwyżej 100 (podano 150) · maximum"
    )
    expect(start).to_be_disabled()
    number(page, "cn").fill("72")

    # The hyetograph pane: values with decimal commas; a total typed in another pane is
    # not sent
    panes(page).nth(0).click()
    number(page, "precipitation_mm").fill("50")
    panes(page).nth(1).click()
    option(page, "values").locator("textarea").fill(HYETOGRAPH)
    response = run(page)
    # Under the prefix: the page's route, the options as the JSON of a POST
    assert (response.request.method, response.url) == (
        "POST",
        tab.base + "api/v1/scs/effective",
    )
    assert sent(response) == {
        "cn": 72,
        "values": [2.5, 5, 12.5, 15, 8, 4, 3],
        "amc": "III",
    }
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    expect(page.locator(f'{RIGHT} .kpi[data-key="cn_adjusted"] .v')).to_have_text(
        str(response.json()["result"]["cn_adjusted"])
    )


# --- files ---------------------------------------------------------------------


def test_no_file_is_offered_and_a_series_read_in_the_browser_runs_inline(
    tab: Tab,
) -> None:
    page = open_section(tab, "route lag")
    lag = entry("route lag")
    files = {item["name"] for item in lag["options"] if item.get("path_role")}
    assert files == {"input_file", "output"}
    # `route lag` reads a table and writes one: neither file is offered, nor the
    # columns of the table read, nor `force` and `check` of the file written
    assert shown_options(page) == {
        item["name"]
        for item in lag["options"]
        if item["name"] not in files | {"force", "check"}
        and not item["name"].endswith("_column")
    }
    # Of its two groups the inline one is left: no choice, its series required
    expect(panes(page)).to_have_count(0)
    for name in ("times_min", "discharge_m3s"):
        expect(option(page, name).locator("textarea")).to_have_attribute(
            "aria-required", "true"
        )

    # The inflow read from its CSV file in the browser, a column for each series
    for name, column in (("times_min", "time_min"), ("discharge_m3s", "discharge_m3s")):
        series = option(page, name)
        series.locator('input[type="file"]').set_input_files(FLOOD_INFLOW)
        series.get_by_label("Kolumna pliku").select_option(label=column)
    number(page, "lag_min").fill("30")
    with FLOOD_INFLOW.open(encoding="utf-8", newline="") as file:
        table = list(csv.DictReader(file))
    response = run(page)
    assert response.ok
    assert sent(response) == {
        "lag_min": 30,
        "times_min": [float(row["time_min"]) for row in table],
        "discharge_m3s": [float(row["discharge_m3s"]) for row in table],
    }
    # The result of Hydrolog reading the file itself
    read = TOOL.run_command(
        "route lag", {"input_file": str(FLOOD_INFLOW), "lag_min": 30}
    )
    assert response.json()["result"] == read.to_dict()["result"]
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    right = page.locator(RIGHT)
    assert one_line(call(right, "cli")) == TOOL.format_command(
        "route lag", sent(response)
    )


def test_a_station_file_read_in_the_browser_gives_the_regime_of_the_cli(
    tab: Tab,
) -> None:
    page = open_section(tab, "stats regime")
    # The group of the file (input_file, value_column, date_column) is not offered:
    # the values and their dates are, required, without a choice
    expect(panes(page)).to_have_count(0)
    shown = shown_options(page)
    assert {"values", "dates"} <= shown
    assert not shown & {"input_file", "value_column", "date_column"}

    # „Z pliku CSV…” of the values reads the file; its discharge chosen, the dates come
    # from its date column and the days without a discharge are left out with theirs
    values = option(page, "values")
    values.locator('input[type="file"]').set_input_files(STATION)
    values.get_by_label("Kolumna pliku").select_option("Q [m3/s]")
    expect(values.locator(".file-state")).to_have_text(
        "1811 dat z kolumny date pliku hydrolog_station-series_example.csv · "
        "pominięto 10 wierszy bez wartości"
    )
    with STATION.open(encoding="utf-8", newline="") as file:
        days = [row for row in csv.DictReader(file) if row["Q [m3/s]"]]
    response = run(page)
    assert response.ok
    assert sent(response) == {
        "values": [float(row["Q [m3/s]"]) for row in days],
        "dates": [row["date"] for row in days],
    }
    # `hydrolog stats regime` reading the file gives the same result
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(
            [
                "stats",
                "regime",
                "--input-file",
                str(STATION),
                "--value-column",
                "Q [m3/s]",
                "--date-column",
                "date",
                "--json",
            ]
        )
    assert code == 0
    assert response.json()["result"] == json.loads(out.getvalue())["result"]
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")


def test_the_tiles_of_series_homogeneity_are_the_series_not_its_parts(tab: Tab) -> None:
    page = open_section(tab, "statystyk series homogeneity")
    option(page, "values").locator("textarea").fill(
        "52; 48; 55; 50; 47; 81; 86; 79; 90; 84"
    )
    response = run(page)
    assert response.ok
    assert response.json()["result"]["before"]["n"] == 5
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    # The generic choice without the parts (before, after): their n is not the
    # series' count, so the fourth tile stays Mann-Whitney's U, as before 0.12.0
    tiles = page.locator(f"{RIGHT} .summary .kpi")
    expect(tiles).to_have_count(4)
    assert tiles.evaluate_all("items => items.map((item) => item.dataset.key)") == [
        "n_years",
        "split_index",
        "significance_level",
        "mann_whitney.statistic",
    ]
    # The parts are still in the table of the result
    for part in ("before", "after"):
        expect(page.locator(f'{RIGHT} table[data-object="{part}"]')).to_be_visible()


# --- Statystyk's analyses beside Hydrolog's statistics -------------------------


def test_statystyk_series_trend_runs_on_statystyks_route_and_names_it(
    tab: Tab,
) -> None:
    page = open_section(tab, TREND)
    expect(
        page.locator(f'{POL} .cmd-item[data-command="{TREND}"] button')
    ).to_have_attribute("aria-current", "true")
    assert page.evaluate("location.hash") == "#commands/series/trend"
    option(page, "values").locator("textarea").fill(
        "312; 287,5; 401,2; 355,9; 298,4; 420,7; 389,1; 450,3; 433,8; 470,2"
    )
    response = run(page)
    assert response.ok
    assert (response.request.method, urllib.parse.urlsplit(response.url).path) == (
        "POST",
        "/statystyk/api/v1/series/trend",
    )
    options = sent(response)
    assert options == {
        "values": [312, 287.5, 401.2, 355.9, 298.4, 420.7, 389.1, 450.3, 433.8, 470.2]
    }
    envelope = response.json()
    assert (envelope["schema"], envelope["tool"], envelope["command"]) == (
        "statystyk-result/1",
        "statystyk",
        "series trend",
    )
    expected = STATYSTYK.run_command("series trend", options).to_dict()
    assert envelope["result"] == expected["result"]
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    right = page.locator(RIGHT)
    tiles = right.locator(".summary .kpi")
    expect(tiles).to_have_count(4)
    assert tiles.evaluate_all("items => items.map((item) => item.dataset.key)") == [
        "s_statistic",
        "z_score",
        "sen_slope",
        "p_value",
    ]
    # The call is Statystyk's: its command line, its Python call giving the same
    # result, its MCP tool
    shown = call(right, "cli")
    assert one_line(shown) == STATYSTYK.format_command("series trend", options)
    assert STATYSTYK.parse_command(one_line(shown)).options == options
    namespace: dict[str, Any] = {}
    exec(call(right, "py"), namespace)
    assert (
        json.loads(json.dumps(namespace["result"].to_dict()["result"]))
        == envelope["result"]
    )
    tool, arguments = call(right, "mcp").split("\n", 1)
    assert tool.endswith(entry(TREND)["operation_id"])
    assert entry(TREND)["operation_id"] == "statystyk_series_trend"
    assert json.loads(arguments) == options


@pytest.mark.parametrize(
    ("command", "route", "tiles"),
    [
        # Its monthly statistics: no figure of its own to tile, a table of the months
        (MONTHLY, "/statystyk/api/v1/aggregate/monthly", []),
        (
            "stats characteristic",
            "/api/v1/stats/characteristic",
            ["wwx", "swx", "snx", "ssx"],
        ),
    ],
)
def test_a_station_file_read_in_the_browser_gives_what_its_program_reads(
    tab: Tab, command: str, route: str, tiles: list[str]
) -> None:
    page = open_section(tab, command)
    values = option(page, "values")
    values.locator('input[type="file"]').set_input_files(STATION)
    values.get_by_label("Kolumna pliku").select_option("Q [m3/s]")
    expect(values.locator(".file-state")).to_have_text(
        "1811 dat z kolumny date pliku hydrolog_station-series_example.csv · "
        "pominięto 10 wierszy bez wartości"
    )
    with STATION.open(encoding="utf-8", newline="") as file:
        days = [row for row in csv.DictReader(file) if row["Q [m3/s]"]]
    response = run(page)
    assert response.ok
    assert urllib.parse.urlsplit(response.url).path == route
    options = sent(response)
    assert options == {
        "values": [float(row["Q [m3/s]"]) for row in days],
        "dates": [row["date"] for row in days],
    }
    # Its program reading the file itself gives the same result, but for the unit of
    # the column (`Q [m3/s]`), which the values sent inline do not carry
    tool, name = tool_of(command)
    read = tool.run_command(
        name,
        {"input_file": str(STATION), "value_column": "Q [m3/s]", "date_column": "date"},
    ).to_dict()
    envelope = response.json()
    assert (envelope["tool"], envelope["command"]) == (read["tool"], name)
    if "unit" in read["result"]:
        assert (read["result"]["unit"], envelope["result"]["unit"]) == ("m3/s", None)
        read["result"]["unit"] = None
    assert envelope["result"] == read["result"]
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    right = page.locator(RIGHT)
    shown = right.locator(".summary .kpi")
    expect(shown).to_have_count(len(tiles))
    assert shown.evaluate_all("items => items.map((item) => item.dataset.key)") == tiles
    if not tiles:
        rows = page.locator(f"{POL} .view-center .dtable tbody tr")
        expect(rows).to_have_count(12)
        expect(rows.first.locator("th")).to_have_text("styczeń")
    assert one_line(call(right, "cli")) == tool.format_command(name, options)


LITRES = "date,H [cm],Q [l/s]\n" + "".join(
    f"2020-{month:02d}-{day:02d},{level},{level * level // 4}\n"
    for month in range(1, 13)
    for day in range(1, 29)
    for level in [40 + 5 * month + 3 * day]
)
"""A year of a stream: levels in cm and discharges in l/s."""


@pytest.mark.parametrize(
    ("command", "taken", "columns"),
    [
        (
            "hydrometrics rating-curve",
            {"discharges": "Q [l/s]", "water_levels": "H [cm]"},
            {"discharge_column": "Q [l/s]", "level_column": "H [cm]"},
        ),
        ("stats runoff-volume", {"values": "Q [l/s]"}, {"value_column": "Q [l/s]"}),
    ],
)
def test_a_station_file_in_litres_gives_what_the_command_reads(
    tab: Tab,
    tmp_path: Path,
    command: str,
    taken: dict[str, str],
    columns: dict[str, str],
) -> None:
    file = tmp_path / "stream.csv"
    file.write_text(LITRES, encoding="utf-8")
    page = open_section(tab, command)
    first, *others = taken
    option(page, first).locator('input[type="file"]').set_input_files(file)
    for name in taken:
        option(page, name).get_by_label("Kolumna pliku").select_option(taken[name])

    response = run(page)

    assert response.ok
    read = TOOL.run_command(
        command, {"input_file": str(file), "date_column": "date", **columns}
    ).to_dict()["result"]
    found = response.json()["result"]
    if command == "hydrometrics rating-curve":
        assert (read.pop("level_unit"), found.pop("level_unit")) == ("cm", None)
    assert found == read
    expect(option(page, first).locator(".file-state")).to_contain_text(
        "kolumna Q [l/s] przeliczona na m³/s"
    )


def test_the_unit_of_a_station_series_document_is_heeded(
    tab: Tab, tmp_path: Path
) -> None:
    file = tmp_path / "series.json"
    file.write_text(
        json.dumps(
            {
                "schema": "hydrolog-series/1",
                "name": "Potok",
                "variable": "Q",
                "unit": "l/s",
                "step": "day",
                "dates": ["2021-01-01", "2021-01-02"],
                "values": [1500, 2500],
            }
        ),
        encoding="utf-8",
    )
    page = open_section(tab, "stats runoff-volume")
    values = option(page, "values")

    values.locator('input[type="file"]').set_input_files(file)

    expect(values.locator("textarea")).to_have_value("1,5; 2,5")


@pytest.mark.parametrize(
    ("command", "name", "column", "values"),
    [
        ("route lag", "discharge_m3s", "A [l/s]", "1; 9; 2,5"),
        ("scs effective", "values", "P [m]", "1000000; 9000000; 2500000"),
        ("route level-pool", "stage_m", "H [m n.p.m.]", "1000; 9000; 2500"),
    ],
)
def test_a_column_of_a_file_is_taken_in_the_unit_of_the_option(
    tab: Tab, tmp_path: Path, command: str, name: str, column: str, values: str
) -> None:
    file = tmp_path / "column.csv"
    file.write_text(f"no,{column}\n1,1000\n2,9000\n3,2500\n", encoding="utf-8")
    page = open_section(tab, command)
    shown_options(page)
    field = option(page, name)
    pane = 0
    while not field.is_visible():
        pane += 1
        panes(page).nth(pane).click()

    field.locator('input[type="file"]').set_input_files(file)

    expect(field.locator("textarea")).to_have_value(values)


def test_a_column_in_a_unit_that_does_not_convert_is_refused(
    tab: Tab, tmp_path: Path
) -> None:
    file = tmp_path / "column.csv"
    file.write_text("A,Q [m3/h]\n1,1000\n2,9000\n", encoding="utf-8")
    page = open_section(tab, "route lag")
    field = option(page, "discharge_m3s")

    field.locator('input[type="file"]').set_input_files(file)

    expect(field.get_by_role("alert")).to_contain_text(
        "kolumna „Q [m3/h]” jest w m3/h, a potrzebna jest jednostka przeliczalna na "
        "m³/s"
    )
    expect(field.locator("textarea")).to_have_value("")
    # another column of the file can be taken still
    field.get_by_label("Kolumna pliku").select_option("A")
    expect(field.locator("textarea")).to_have_value("1; 2")
    expect(field.get_by_role("alert")).to_have_count(0)


def test_an_old_address_of_a_meteo_command_says_meteorolog_computes_it(
    tab: Tab,
) -> None:
    tab.open("#commands/meteo/spi")
    page = tab.page
    moved = page.locator(f'{POL} [data-moved="meteo"]')
    expect(moved).to_have_text(
        "Statystyki meteorologiczne liczy teraz Meteorolog, osobny program ekosystemu "
        "Nogat: meteorolog climate spi. Hydrolog już ich nie oferuje."
    )
    expect(moved.locator("code")).to_have_text("meteorolog climate spi")
    # No command opens, and the list has no group meteo
    expect(page.locator(f"{POL} .cmd-form")).to_have_count(0)
    expect(page.locator(f"{POL} .cmd-item button[aria-current]")).to_have_count(0)
    expect(page.get_by_role("button", name="Uruchom")).to_be_disabled()
    expect(page.locator(f"{POL} .cmd-list .cmd-item").first).to_be_attached()
    shown = page.locator(f"{POL} .cmd-list").evaluate(GROUPED)
    assert [heading for heading, _ in shown if heading.startswith("meteo ")] == []


# --- exports -------------------------------------------------------------------


def test_a_result_exports_csv_json_png_and_its_call(tab: Tab) -> None:
    tab.page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = open_section(tab, NASH)
    type_nash(page)
    response = run(page)
    envelope = response.json()
    options = sent(response)
    result = envelope["result"]
    right = page.locator(RIGHT)
    chart = right.locator(".chart svg")
    expect(chart).to_be_visible()
    buttons = right.locator(".export-row button")

    name, data = download(page, buttons.filter(has_text="CSV"))
    assert name == "hydrolog_uh-nash.csv"
    header, *rows = [line.split(",") for line in data.decode().splitlines()]
    assert header == ["times_min", "ordinates_m3s_per_mm"]
    assert [float(row[0]) for row in rows] == result["times_min"]
    assert [float(row[1]) for row in rows] == result["ordinates_m3s_per_mm"]

    name, data = download(page, buttons.filter(has_text="JSON"))
    assert name == "hydrolog_uh-nash-result.json"
    assert json.loads(data) == envelope

    name, data = download(page, buttons.filter(has_text="PNG"))
    assert name == "hydrolog_uh-nash.png"
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    box = chart.bounding_box()
    assert box is not None
    drawn = (math.floor(box["width"] + 0.5), math.floor(box["height"] + 0.5))
    assert struct.unpack(">II", data[16:24]) == (2 * drawn[0], 2 * drawn[1])

    # The command line as shown is copied; it is the options sent, formatted
    shown = call(right, "cli")
    assert one_line(shown) == TOOL.format_command(NASH, options)
    assert TOOL.parse_command(one_line(shown)).options == options
    right.get_by_role("button", name="Kopiuj wywołanie").click()
    expect(page.locator(".toast")).to_have_text("Skopiowano do schowka")
    assert page.evaluate("() => navigator.clipboard.readText()") == shown
    # Python runs as shown and gives the same result; MCP names the tool and options
    namespace: dict[str, Any] = {}
    exec(call(right, "py"), namespace)
    assert json.loads(json.dumps(namespace["result"].to_dict()["result"])) == result
    tool, arguments = call(right, "mcp").split("\n", 1)
    assert tool.endswith(entry(NASH)["operation_id"])
    assert json.loads(arguments) == options


# --- persistence ---------------------------------------------------------------


def test_the_inputs_survive_a_reload_until_cleared(tab: Tab) -> None:
    page = open_section(tab, NASH)
    urban = {"area_km2": "1,3", "urban_effective_precip_mm": "1,305"}
    panes(page).nth(2).click()  # the urban regression
    for name, text in urban.items():
        number(page, name).fill(text)
    number(page, "urban_duration_h").fill("0,167")
    assert run(page).ok
    expect(page.locator(f"{RIGHT} .summary")).to_be_visible()

    page.reload()
    expect(page.locator(HEAD)).to_have_text(NASH)
    expect(panes(page).nth(2)).to_have_attribute("aria-checked", "true")
    for name, text in urban.items():
        expect(number(page, name)).to_have_value(text)
    expect(page.locator(f"{RIGHT} .summary")).to_have_count(0)  # inputs, no results

    assert run(page).ok
    badge = page.locator(BADGE)
    expect(badge).to_have_attribute("data-state", "ok")
    # „Wyczyść”: the first visit again, the command unchosen in the hash too
    page.get_by_role("button", name="Wyczyść").click()
    hint = page.locator(f'{POL} [data-empty="commands"]')
    expect(hint).to_be_visible()
    expect(page.locator(f"{POL} .cmd-form")).to_have_count(0)
    expect(page.locator(f"{POL} .cmd-item button[aria-current]")).to_have_count(0)
    assert page.evaluate("location.hash") == "#commands"
    expect(page.locator(f"{RIGHT} .summary")).to_have_count(0)  # its result is gone
    expect(badge).to_be_hidden()
    expect(page.get_by_role("button", name="Uruchom")).to_be_disabled()
    page.reload()
    expect(hint).to_be_visible()
    # Chosen again, its form starts empty
    page.locator(f'{POL} .cmd-item[data-command="{NASH}"] button').click()
    expect(panes(page).first).to_have_attribute("aria-checked", "true")
    expect(number(page, "area_km2")).to_have_value("")


# --- a phone -------------------------------------------------------------------


def test_a_phone_in_the_dark_runs_a_command_through_the_sheets(
    new_tab: Callable[..., Tab],
) -> None:
    tab = new_tab(width=390, height=844, theme="dark")
    page = open_section(tab)
    surface = page.evaluate(
        "() => getComputedStyle(document.documentElement)"
        ".getPropertyValue('--surface').trim()"
    )
    assert surface == "#161b22"  # Nogat's dark surface (tokens.css)
    assert page.evaluate(SIDEWAYS) == []
    left = page.locator(f"{POL} .view-panel.left")
    right = page.locator(RIGHT)

    page.get_by_role("button", name="Dane", exact=True).click()
    expect(left).to_be_visible()
    left.locator('.cmd-item[data-command="scs effective"] button').click()
    expect(page.locator(HEAD)).to_have_text("scs effective")
    expect(left).to_be_visible()  # choosing a command keeps the sheet
    number(page, "cn").fill("72")  # the form opens empty
    panes(page).nth(1).click()
    option(page, "values").locator("textarea").fill(HYETOGRAPH)
    option(page, "amc").get_by_role("radio", name="III", exact=True).click()
    assert page.evaluate(SIDEWAYS) == []

    left.get_by_role("button", name="Uruchom").click()
    expect(right).to_be_visible()
    expect(left).to_be_hidden()
    expect(right.locator(".summary .kpi").first).to_be_visible()
    expect(right.locator(".chart svg")).to_be_visible()
    expect(right.locator(".cli pre")).to_have_text(re.compile(r"^hydrolog scs"))
    expect(page.locator(BADGE)).to_have_attribute("data-state", "ok")
    assert page.evaluate(SIDEWAYS) == []
