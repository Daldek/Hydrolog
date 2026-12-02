"""A visit keeps nothing on the server and no cookie (Nogat DEV-15.10, DEV-15.11).

The GUI is a client of ``hydrolog server`` (the Latarnik plan's G4): it has no session,
reads a person's files in the browser, sends their data inline to the catalog's routes
``api/v1/<group>/<verb>`` and builds what it saves. A visit that computes and saves a
result (at the root and under the host's prefix) stores no cookie, sends none, names no
session and sends no path option; every tab also fails on a request to a route of the
retired private API (conftest ``REMOVED_ROUTE``). A saved file sends ``POST
api/stats/download``, once per file.
"""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from playwright.sync_api import Locator, Page, Request, expect

from hydrolog.catalog import get_command
from tests.e2e.conftest import Tab, open_part, seed_hydrograph

HG = 'section[data-section="hydrograph"]'
RIGHT = f"{HG} .view-panel.right"
STATS_DOWNLOAD = "/api/stats/download"


def open_hydrograph(tab: Tab) -> Page:
    """Open Hydrogram zlewni with the guide's worked example; wait for its result."""
    seed_hydrograph(tab)
    tab.open("#hydrograph")
    page = tab.page
    expect(page.locator(f'{RIGHT} [data-kpi="q"] .v')).to_have_text("57,90\u00a0m³/s")
    return page


def download(page: Page, trigger: Locator) -> tuple[str, bytes]:
    """Click ``trigger``; return the name and the bytes of the download it starts."""
    with page.expect_download() as started:
        trigger.click()
    return started.value.suggested_filename, Path(started.value.path()).read_bytes()


def csv_export(page: Page) -> Locator:
    """Return Hydrogram's CSV export, its card open."""
    open_part(page, HG, "exports")
    return page.locator(f"{RIGHT} .export-row button", has_text="CSV")


@pytest.mark.parametrize("prefixed", [False, True], ids=["root", "prefixed"])
def test_a_visit_keeps_nothing_on_the_server_and_no_cookie(
    new_tab: Callable[..., Tab], prefixed: bool
) -> None:
    tab = new_tab(prefixed=prefixed)
    requests: list[Request] = []
    tab.page.on("request", lambda request: requests.append(request))
    page = open_hydrograph(tab)
    name, data = download(page, csv_export(page))
    assert name.endswith(".csv")
    assert data.decode("utf-8-sig").splitlines()[0].startswith("time_min")

    # The computation went to the catalog's route below the page, with its data inline
    runs = [r for r in requests if r.url.startswith(tab.base + "api/v1/hydrograph/")]
    assert runs
    assert {(r.method, r.url) for r in runs} == {
        ("POST", tab.base + "api/v1/hydrograph/generate")
    }
    paths = {
        option.name
        for option in get_command("hydrograph generate").options
        if option.path_role
    }
    for run in runs:
        sent = json.loads(run.post_data or "{}")
        assert sent and not paths & set(sent), sorted(sent)
    # No cookie stored or sent, no session named, none set by an answer
    assert page.context.cookies() == []
    own = [r for r in requests if r.url.startswith(tab.base)]
    assert own
    for request in own:
        headers = request.all_headers()
        assert "cookie" not in headers, request.url
        assert "x-hydrolog-session" not in headers, request.url
        response = request.response()
        if response is not None:
            assert "set-cookie" not in response.all_headers(), request.url


def test_a_saved_file_is_counted_once(tab: Tab) -> None:
    counted: list[Request] = []
    tab.page.on(
        "request",
        lambda request: (
            counted.append(request) if "/api/stats/" in request.url else None
        ),
    )
    page = open_hydrograph(tab)
    assert counted == []  # a computation is no download

    with page.expect_response(lambda answer: STATS_DOWNLOAD in answer.url) as sent:
        download(page, csv_export(page))
    assert sent.value.status == 204
    assert [(request.method, request.post_data) for request in counted] == [
        ("POST", None)
    ]
    assert counted[0].url.endswith(STATS_DOWNLOAD)
