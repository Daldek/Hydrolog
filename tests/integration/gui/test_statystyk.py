"""Statystyk's API in the GUI's app, through Starlette's TestClient (Nogat ECO-108).

The page's statistics are Statystyk's: the GUI's app serves Statystyk's server at
``statystyk/api/v1/`` relative to the page, beside Hydrolog's ``api/v1/``. Its answers
are Statystyk's own (``statystyk-result/1``, ``statystyk-error/1``) with the page's
security headers and the API's ``Cache-Control``; its workers run with the page's
lifespan, as many as Hydrolog's requests have, and no idle one for jobs; a public GUI
limits, counts and logs its requests as those of ``api/v1/``, and its runs count in
``analyses_run``. ``hydrolog server`` serves no Statystyk. The runs use the real
workers and catalogs.
"""

import os
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("starlette")

from statystyk import TOOL as STATYSTYK
from szkarpawa.nogat_logging import ServerLog
from szkarpawa.schemas import validator
from szkarpawa.server import create_app as create_server

from hydrolog.tool import TOOL
from tests.integration._client import assert_layer_refuses, local_client
from tests.integration.gui.test_public import ADDRESS, TERMS, log_records, settings

MAXIMA = [52.0, 48.0, 55.0, 50.0, 47.0, 81.0, 86.0, 79.0, 90.0, 84.0]
"""Annual maxima with a step after the fifth [m³/s]."""
FREQUENCY = {"values": MAXIMA, "distribution": "gev", "return_periods": [10.0, 100.0]}
RESULT = validator("result-1")
ERROR = validator("error-1")
SERVER = validator("server-1")
PROBLEM = "application/problem+json"
WORKER = "statystyk.tool:TOOL"
"""The argument of Statystyk's worker processes (``python -m <module> <tool.ref>``)."""
START_TIMEOUT_S = 60.0


def assert_secure(response):
    """The page's security headers."""
    assert response.headers["content-security-policy"].startswith("default-src 'self'")
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["referrer-policy"] == "no-referrer"


def problem(response, status, code, reason=None):
    """Check Statystyk's problem document; return it."""
    document = response.json()
    assert response.status_code == status, document
    assert response.headers["content-type"] == PROBLEM
    ERROR.validate(document)
    assert (document["schema"], document["code"]) == ("statystyk-error/1", code)
    if reason is not None:
        assert document["details"]["reason"] == reason, document
    return document


def statystyk_service(client):
    """Return the one service of Statystyk's ``nogat-server/1`` in the app."""
    response = client.get("/statystyk/api/v1/server")
    assert response.status_code == 200
    document = response.json()
    SERVER.validate(document)
    (service,) = document["services"]
    return service


def worker_processes():
    """Return the ids of Statystyk's worker processes this process started (Linux)."""
    found = []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdigit():
            continue
        try:
            stat = (entry / "stat").read_text(encoding="utf-8")
            argv = (entry / "cmdline").read_bytes().split(b"\0")
        except OSError:  # ended meanwhile
            continue
        parent = int(stat.rsplit(")", 1)[1].split()[1])
        if parent == os.getpid() and WORKER.encode() in argv:
            found.append(int(entry.name))
    return found


def wait_for(condition, what):
    deadline = time.monotonic() + START_TIMEOUT_S
    while not condition():
        assert time.monotonic() < deadline, what
        time.sleep(0.1)


# --- the API beside Hydrolog's --------------------------------------------------------


def test_statystyks_server_document_names_the_page_relative_to_itself(client):
    service = statystyk_service(client)

    assert service["tool"] == "statystyk"
    assert service["version"] == STATYSTYK.version
    assert service["api"] == {"1": "../v1"}
    assert {"series", "aggregate"} <= set(service["capabilities"])
    assert service["gui"] == "../../../"  # the page, from statystyk/api/v1/server
    assert "terms" not in service  # the GUI is not public: no regulamin


def test_statystyks_catalog_lists_its_routes_below_its_prefix(client):
    response = client.get("/statystyk/api/v1/commands/list")

    envelope = response.json()
    RESULT.validate(envelope)
    assert (envelope["schema"], envelope["tool"]) == ("statystyk-result/1", "statystyk")
    routes = {item["name"]: item["rest"] for item in envelope["result"]["commands"]}
    assert routes["series frequency"] == {
        "method": "POST",
        "path": "/api/v1/series/frequency",
        "key": False,
    }
    assert response.headers["cache-control"] == "public, max-age=3600"
    assert_secure(response)


@pytest.mark.parametrize(
    ("command", "options"),
    [
        ("series frequency", FREQUENCY),
        ("series homogeneity", {"values": MAXIMA}),
        ("series trend", {"values": MAXIMA}),
    ],
)
def test_a_run_is_statystyks_envelope_of_the_command(client, command, options):
    response = client.post(
        f"/statystyk/api/v1/{command.replace(' ', '/')}", json=options
    )

    envelope = response.json()
    assert response.status_code == 200, envelope
    RESULT.validate(envelope)
    assert envelope["schema"] == "statystyk-result/1"
    assert (envelope["tool"], envelope["command"], envelope["status"]) == (
        "statystyk",
        command,
        "ok",
    )
    expected = STATYSTYK.run_command(command, options).to_dict()
    assert envelope["result"] == expected["result"]
    assert envelope["notices"] == expected["notices"]
    assert response.headers["cache-control"] == "no-store"
    assert_secure(response)


def test_statystyks_errors_are_its_problem_documents_in_polish(client):
    response = client.post(
        "/statystyk/api/v1/series/frequency",
        json={**FREQUENCY, "distribution": "cauchy"},
        headers={"accept-language": "pl"},
    )

    document = problem(response, 400, "validation_error")
    assert document["title"] == "Nieprawidłowe dane wejściowe"
    assert document["details"]["option"] == "distribution"
    assert response.headers["cache-control"] == "no-store"
    assert_secure(response)


def test_an_unknown_route_of_statystyk_is_its_not_found(client):
    response = client.get("/statystyk/api/v1/stats/flood-frequency")

    document = problem(response, 404, "not_found", "unknown_route")
    assert document["details"]["route"] == "/statystyk/api/v1/stats/flood-frequency"
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_writes_from_other_sites_to_statystyk_are_refused(client, site):
    response = client.post(
        "/statystyk/api/v1/series/frequency",
        json=FREQUENCY,
        headers={"sec-fetch-site": site},
    )

    assert_layer_refuses(response, 403, "forbidden", "cross_site")


def test_hydrolog_server_serves_no_statystyk():
    app = create_server(TOOL, workers=1)
    try:
        response = local_client(app).get("/statystyk/api/v1/server")
    finally:
        app.state.server.close()

    assert response.status_code == 404


# --- the workers ----------------------------------------------------------------------


@pytest.mark.skipif(sys.platform != "linux", reason="reads the processes of /proc")
def test_statystyks_workers_run_with_the_lifespan_and_none_for_jobs(make_app):
    """The page's lifespan starts as many workers of Statystyk's requests as the app
    has (``workers``) and none of its jobs, and stops them at its end."""
    others = set(worker_processes())  # those of the other tests' apps
    app = make_app(workers=1)

    def own():
        return set(worker_processes()) - others

    with local_client(app) as client:
        wait_for(own, "Statystyk's worker did not start")
        time.sleep(1.0)  # a worker of jobs would have started with it
        assert len(own()) == 1
        run = client.post("/statystyk/api/v1/series/trend", json={"values": MAXIMA})
        assert run.json()["status"] == "ok"
        assert len(own()) == 1

    wait_for(lambda: not own(), "Statystyk's worker did not stop")
    after = local_client(app).post(
        "/statystyk/api/v1/series/trend", json={"values": MAXIMA}
    )
    problem(after, 503, "terminated")  # its workers ended with the lifespan


# --- a public GUI (DEV-15.7 to DEV-15.11) ---------------------------------------------


def visit(app):
    return local_client(app, client=(ADDRESS, 50000), headers={"user-agent": "Browser"})


def test_a_public_guis_regulamin_is_named_by_statystyks_server_too(make_app):
    client = visit(make_app(config=settings()))

    service = statystyk_service(client)

    assert service["terms"] == {**TERMS, "url": "../../../terms.html"}
    assert client.get("/terms.html").status_code == 200


def test_statystyks_runs_count_and_its_catalog_reads_do_not(make_app):
    app = make_app(config=settings(limit=3, window=60))
    client = visit(app)

    for _ in range(3):  # reads of the catalog: neither limited nor analyses
        for path in (
            "/statystyk/api/v1/commands/list",
            "/statystyk/api/v1/commands/schema?command=series%20frequency",
            "/statystyk/api/v1/server",
            "/statystyk/api/v1/openapi.json",
        ):
            assert client.get(path).status_code == 200, path
    answers = [
        client.post("/statystyk/api/v1/series/frequency", json=FREQUENCY),
        client.post("/statystyk/api/v1/series/trend", json={"values": MAXIMA}),
        client.get(
            "/api/v1/tc/kirpich", params={"length_km": 8.2, "slope_m_per_m": 0.023}
        ),
    ]
    over = client.post(
        "/statystyk/api/v1/series/trend",
        json={"values": MAXIMA},
        headers={"accept-language": "pl"},
    )

    assert [answer.json()["status"] for answer in answers] == ["ok"] * 3
    document = problem(over, 429, "rate_limited", "rate_limited")
    assert document["title"] == "Zbyt wiele żądań"
    assert 1 <= int(over.headers["retry-after"]) <= 60
    assert over.headers["cache-control"] == "no-store"
    assert_secure(over)
    totals = app.state.gui.stats.snapshot()
    assert (totals["visitors"], totals["page_views"], totals["analyses_run"]) == (
        1,
        0,
        3,
    )


def test_statystyks_requests_are_logged_once_and_its_catalog_reads_not(
    make_app, tmp_path
):
    logs = tmp_path / "logs"
    client = visit(make_app(log=ServerLog("hydrolog", "1", logs)))

    read = client.get("/statystyk/api/v1/commands/list")
    run = client.post("/statystyk/api/v1/series/trend", json={"values": MAXIMA})
    missing = client.get("/statystyk/api/v1/nope")

    assert (read.status_code, run.status_code, missing.status_code) == (200, 200, 404)
    records = [
        (record["method"], record["path"], record["status"])
        for record in log_records(logs)
        if record["kind"] == "access"
    ]
    assert records == [
        ("POST", "/statystyk/api/v1/series/trend", 200),
        ("GET", "/statystyk/api/v1/nope", 404),
    ]
