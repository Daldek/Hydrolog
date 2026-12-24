"""The GUI's app, ``hydrolog server`` with the page, through Starlette's TestClient.

The page's routes beside the API (ADR-0075): ``api/terms``,
the package's schemas as files of the page, ``nogat-server/1`` naming the page, the
security headers and ``Cache-Control`` of every answer, the refusal of cross-site
writes, the end of the private API, the app mounted under a prefix of a host and its
lifespan. The runs use the real worker and catalog.
"""

import json
import urllib.parse
from datetime import UTC, datetime
from importlib import resources

import pytest

pytest.importorskip("starlette")

from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, Route
from szkarpawa.schemas import validator

from hydrolog.exceptions import InvalidParameterError
from hydrolog.gui import create_app
from tests.integration._client import assert_layer_refuses, local_client

KIRPICH = {"length_km": 8.2, "slope_m_per_m": 0.023}
SCS = {"cn": 72, "precipitation_mm": 50.0}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self'; "
    "img-src 'self' data: blob:; connect-src 'self'; font-src 'self'; "
    "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)
SECURITY_HEADERS = {
    "content-security-policy": CSP,
    "x-frame-options": "DENY",
    "x-content-type-options": "nosniff",
    "referrer-policy": "no-referrer",
    "cross-origin-opener-policy": "same-origin",
    "cross-origin-resource-policy": "same-origin",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
}
SCHEMA = "hydrolog-network-1.schema.json"
RESULT = validator("result-1")
ERROR = validator("error-1")
PROBLEM = "application/problem+json"


def error(response, status, code, reason=None):
    """Check a problem document of the server; return it."""
    document = response.json()
    assert response.status_code == status, document
    assert response.headers["content-type"] == PROBLEM
    ERROR.validate(document)
    assert (document["code"], document["status"]) == (code, status)
    if reason is not None:
        assert document["details"]["reason"] == reason, document
    return document


def ok(response):
    """Check a successful run; return its envelope."""
    document = response.json()
    assert response.status_code == 200, document
    RESULT.validate(document)
    assert document["status"] == "ok"
    return document


def assert_secure(response):
    for name, value in SECURITY_HEADERS.items():
        assert response.headers[name] == value, (name, response.url)


# --- the page's own routes ------------------------------------------------------------


def test_no_response_sets_a_cookie_or_names_a_session(client):
    responses = [
        client.get("/"),
        client.get("/src/main.js"),
        client.get("/api/terms"),
        client.get("/api/v1/server"),
        client.get("/api/v1/tc/kirpich", params=KIRPICH),
        client.post("/api/v1/scs/effective", json=SCS),
        client.get(f"/schemas/{SCHEMA}"),
        client.get("/api/session"),
    ]

    assert [r.status_code for r in responses] == [200] * 7 + [404]
    for response in responses:
        assert "set-cookie" not in response.headers, response.url
        assert "x-hydrolog-session" not in response.headers, response.url
    assert not client.cookies


def test_the_terms_give_the_gui_addresses_of_nogat_toml_at_every_request(
    client, tmp_path, monkeypatch
):
    """``[nogat] gui`` for Nogat's app menu (DEV-15.4), formerly in the session."""
    settings = tmp_path / "nogat.toml"
    settings.write_text(
        "[nogat]\n"
        'gui = { hydrograf = " https://hydrograf.example/ ", archiwista = "/a/",'
        ' kartograf = 8060, obserwator = "" }\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))

    first = client.get("/api/terms")
    settings.write_text('[nogat]\nlang = "pl"\n', encoding="utf-8")
    second = client.get("/api/terms")

    assert first.json() == {
        "terms": None,
        "operator_email": None,
        "gui": {"hydrograf": "https://hydrograf.example/", "archiwista": "/a/"},
    }
    assert second.json() == {"terms": None, "operator_email": None, "gui": None}
    assert first.headers["cache-control"] == "no-store"


def test_the_terms_give_the_gui_addresses_of_the_apps_own_settings(
    make_app, tmp_path, monkeypatch
):
    """``config`` wins over the file of ``NOGAT_CONFIG``, at every request too."""
    settings = tmp_path / "nogat.toml"
    settings.write_text('[nogat]\ngui = { hydrograf = "/h/" }\n', encoding="utf-8")
    monkeypatch.setenv("NOGAT_CONFIG", str(settings))
    client = local_client(make_app(config={"nogat": {"gui": {"obserwator": "/o/"}}}))

    assert client.get("/api/terms").json()["gui"] == {"obserwator": "/o/"}
    settings.unlink()
    assert client.get("/api/terms").json()["gui"] == {"obserwator": "/o/"}


def test_the_schemas_of_the_package_are_files_of_the_page(client):
    response = client.get(f"/schemas/{SCHEMA}")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert (
        response.content
        == (resources.files("hydrolog") / "schemas" / SCHEMA).read_bytes()
    )
    assert response.headers["cache-control"] == "no-cache"
    assert_secure(response)
    again = client.get(
        f"/schemas/{SCHEMA}", headers={"if-none-match": response.headers["etag"]}
    )
    assert again.status_code == 304


@pytest.mark.parametrize(
    "name", ["hydrolog-nope-1.schema.json", "__init__.py", "commands-1.schema.json", ""]
)
def test_other_schemas_are_a_plain_not_found(client, name):
    response = client.get(f"/schemas/{name}")

    assert (response.status_code, response.text) == (404, "Not Found")
    assert response.headers["content-type"].startswith("text/plain")


# --- the server's document and the API in the page's app ------------------------------


def test_the_server_document_names_the_page_relative_to_itself(client):
    document = client.get("/api/v1/server").json()

    validator("server-1").validate(document)
    (service,) = document["services"]
    assert service["tool"] == "hydrolog"
    assert service["gui"] == "../../"
    assert "terms" not in service  # the GUI is not public: no regulamin


def test_a_catalog_get_has_the_pages_headers_and_the_apis_cache_control(client):
    response = client.get("/api/v1/tc/kirpich", params=KIRPICH)

    assert ok(response)["command"] == "tc kirpich"
    assert_secure(response)
    assert response.headers["cache-control"] == "public, max-age=3600"
    again = client.get(
        "/api/v1/tc/kirpich",
        params=KIRPICH,
        headers={"if-none-match": response.headers["etag"]},
    )
    assert again.status_code == 304
    assert again.headers["cache-control"] == "public, max-age=3600"
    assert_secure(again)


@pytest.mark.parametrize(
    ("method", "path", "cache"),
    [
        ("GET", "/", "no-cache"),
        ("GET", "/index.html", "no-cache"),
        ("GET", "/src/main.js", "no-cache"),
        ("GET", "/missing.js", "no-cache"),
        ("GET", f"/schemas/{SCHEMA}", "no-cache"),
        ("GET", "/api/terms", "no-store"),
        ("POST", "/api/terms", "no-store"),
        ("GET", "/api/nope", "no-store"),
        ("GET", "/api/v1/commands/list", "public, max-age=3600"),
        ("POST", "/api/v1/scs/effective", "no-store"),
        ("POST", "/api/v1/route/lag", "no-store"),
        ("GET", "/api/v1/nope", "no-store"),
    ],
)
def test_every_response_has_the_security_headers(client, method, path, cache):
    response = client.request(method, path, json=SCS)

    assert_secure(response)
    assert response.headers["cache-control"] == cache


def test_the_page_is_served_and_revalidated(client, web):
    page = client.get("/")

    assert page.status_code == 200
    assert page.text == (web / "index.html").read_text(encoding="utf-8")
    script = client.get("/src/main.js")
    assert script.headers["content-type"].startswith("text/javascript")
    again = client.get("/", headers={"if-none-match": page.headers["etag"]})
    assert again.status_code == 304
    assert again.headers["content-security-policy"] == CSP


# --- the end of the private API -------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/session"),
        ("DELETE", "/api/session"),
        ("GET", "/api/commands"),
        ("GET", "/api/commands/uh/nash"),
        ("GET", f"/api/schemas/{SCHEMA}"),
        ("POST", "/api/run/tc/kirpich"),
        ("POST", "/api/format/tc/kirpich"),
        ("PUT", "/api/files/in/x.csv"),
        ("GET", "/api/files/out/x.csv"),
        ("DELETE", "/api/files/in/x.csv"),
        ("GET", "/api/nope"),
    ],
)
def test_the_routes_of_the_private_api_are_gone(client, method, path):
    response = client.request(method, path, json=KIRPICH)

    document = error(response, 404, "not_found", "unknown_route")
    assert document["details"]["route"] == path


@pytest.mark.parametrize(
    ("method", "path", "allowed"),
    [
        ("POST", "/api/terms", "GET, HEAD"),
        ("GET", "/api/feedback", "POST"),
        ("GET", "/api/stats/station", "POST"),
    ],
)
def test_another_method_of_a_route_of_the_page_is_not_allowed(
    client, method, path, allowed
):
    response = client.request(method, path)

    document = error(response, 405, "method_not_allowed", "method")
    assert response.headers["allow"] == allowed
    assert document["details"]["allowed"] == allowed


def test_problems_of_the_page_follow_accept_language(client):
    english = client.post("/api/stats/visit")
    polish = client.post("/api/stats/visit", headers={"accept-language": "pl"})

    assert error(english, 404, "not_found", "no_total")["title"] == "Not found"
    assert error(polish, 404, "not_found", "no_total")["title"] == "Nie znaleziono"
    assert polish.headers["content-language"] == "pl"


# --- cross-site requests --------------------------------------------------------------


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("POST", "/api/v1/scs/effective"),
        ("POST", "/api/stats/station"),
        ("POST", "/api/feedback"),
        ("PATCH", "/api/admin/feedback/1"),
        ("DELETE", "/api/admin/feedback/1"),
    ],
)
def test_writes_from_other_sites_are_refused(client, method, path, site):
    response = client.request(method, path, json=SCS, headers={"sec-fetch-site": site})

    assert_layer_refuses(response, 403, "forbidden", "cross_site")


def test_a_write_from_another_port_of_this_computer_is_refused(client):
    """The layer lets a page of an answered host write; the GUI only its own page."""
    headers = {"sec-fetch-site": "same-site", "origin": "http://localhost:3000"}

    response = client.post("/api/feedback", json=SCS, headers=headers)

    document = error(response, 403, "forbidden", "cross_site")
    assert document["details"]["sec_fetch_site"] == "same-site"
    assert response.headers["cache-control"] == "no-store"
    assert_secure(response)


@pytest.mark.parametrize("site", ["same-origin", "none"])
def test_writes_from_the_page_itself_are_allowed(client, site):
    response = client.post(
        "/api/v1/scs/effective", json=SCS, headers={"sec-fetch-site": site}
    )

    assert ok(response)["command"] == "scs effective"


def test_reads_from_other_sites_are_answered(client):
    response = client.get(
        "/api/v1/commands/list", headers={"sec-fetch-site": "cross-site"}
    )

    assert response.status_code == 200


# --- the hosts the app answers for ----------------------------------------------------


def test_both_apis_and_the_page_answer_for_the_hosts_of_the_deployment(make_app):
    shared = {"gui": {"hydrolog": "https://hydrolog.example/", "hydrograf": "/h/"}}
    config = {"nogat": shared, "hydrolog": {"hosts": ["hydrolog-gui"]}}
    client = local_client(make_app(config=config, hosts=["platform.example"]))
    paths = ("/", "/api/v1/server", "/statystyk/api/v1/server")

    def statuses(host):
        return [client.get(path, headers={"host": host}).status_code for path in paths]

    for host in ("hydrolog.example", "hydrolog-gui:8070", "platform.example"):
        assert statuses(host) == [200] * 3, host
    assert statuses("evil.example") == [403] * 3
    refused = client.get("/", headers={"host": "evil.example"})
    assert_layer_refuses(refused, 403, "forbidden", "invalid_host")


# --- the app in a host, its lifespan --------------------------------------------------


def test_a_host_serves_the_page_and_the_api_under_its_prefix(make_app, web):
    gui = make_app()
    host = Starlette(
        routes=[
            Route("/", lambda request: PlainTextResponse("host")),
            Mount("/m/hydrolog", app=gui),
        ]
    )
    client = local_client(host)

    page = client.get("/m/hydrolog/")
    script = client.get("/m/hydrolog/src/main.js")
    terms = client.get("/m/hydrolog/api/terms")
    computed = client.get("/m/hydrolog/api/v1/tc/kirpich", params=KIRPICH)
    described = client.get("/m/hydrolog/api/v1/server")
    schema = client.get(f"/m/hydrolog/schemas/{SCHEMA}")
    missing = client.get("/m/hydrolog/api/session")
    own = client.get("/")

    assert page.text == (web / "index.html").read_text(encoding="utf-8")
    assert page.headers["content-security-policy"] == CSP
    assert (script.status_code, terms.status_code, schema.status_code) == (200,) * 3
    assert ok(computed)["command"] == "tc kirpich"
    (service,) = described.json()["services"]
    address = urllib.parse.urljoin(str(described.url), service["gui"])
    assert address == "http://localhost/m/hydrolog/"
    assert client.get(address).text == page.text
    error(missing, 404, "not_found", "unknown_route")
    assert own.text == "host"
    assert "content-security-policy" not in own.headers


@pytest.mark.parametrize(
    ("old", "location", "new"),
    [
        ("instrukcja", "guide/", "guide/"),
        ("instrukcja/", "../guide/", "guide/"),
        ("instrukcja/index.html", "../guide/index.html", "guide/index.html"),
        (
            "instrukcja/przyklady/siec.json",
            "../../guide/examples/hydrolog_network_example.json",
            "guide/examples/hydrolog_network_example.json",
        ),
        (
            "instrukcja/przyklady/stacja.csv",
            "../../guide/examples/hydrolog_station-series_example.csv",
            "guide/examples/hydrolog_station-series_example.csv",
        ),
        (
            "instrukcja/img/ekran.png",
            "../../guide/img/ekran.png",
            "guide/img/ekran.png",
        ),
        ("regulamin.html", "terms.html", "terms.html"),
        ("regulamin.html?v=1", "terms.html?v=1", "terms.html?v=1"),
    ],
)
def test_the_paths_before_0_11_1_answer_308_to_the_new_ones_under_any_prefix(
    make_app, old, location, new
):
    """The paths before 0.11.1 answer 308: the ``Location`` is relative,
    so it leads to the new path at the root and under a host's prefix alike."""
    gui = make_app()
    host = Starlette(routes=[Mount("/m/hydrolog", app=gui)])
    for base, client in (
        ("/", local_client(gui)),
        ("/m/hydrolog/", local_client(host)),
    ):
        answer = client.get(base + old, follow_redirects=False)

        assert answer.status_code == 308
        assert answer.headers["location"] == location
        address = urllib.parse.urljoin(f"http://localhost{base}{old}", location)
        assert address == f"http://localhost{base}{new}"


def test_the_lifespan_writes_a_public_guis_totals_at_its_end(make_app, tmp_path):
    operator = {"email": "operator@hydrolog.example"}  # public, without a regulamin
    app = make_app(config={"nogat": {"operator": operator}})
    stats = tmp_path / "data" / "hydrolog" / "stats.jsonl"

    with local_client(app) as client:
        assert client.get("/").status_code == 200
        assert ok(client.get("/api/v1/tc/kirpich", params=KIRPICH))
        assert not stats.exists()  # written every five minutes and at the end

    [line] = stats.read_text(encoding="utf-8").splitlines()
    assert json.loads(line) == {
        "date": datetime.now(UTC).date().isoformat(),
        "visitors": 1,
        "page_views": 1,
        "stations_opened": 0,
        "analyses_run": 1,
        "downloads": 0,
    }


@pytest.mark.parametrize(
    "arguments", [{"workers": 0}, {"workers": 1.5}, {"run_timeout_s": 0}]
)
def test_the_app_needs_a_worker_and_a_positive_timeout(arguments):
    with pytest.raises(InvalidParameterError):
        create_app(**arguments)
