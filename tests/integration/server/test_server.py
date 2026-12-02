"""``hydrolog server`` against the catalog and Nogat's schemas (AGI §6, ADR-0075).

Every command of the catalog has its route (or answers ``not_served``) and its answer
validates against its result schema; the OpenAPI document validates against OpenAPI
3.1 and agrees with the catalog; ``GET /api/v1/server`` is ``nogat-server/1``; the
command list is ``command-list-1``; a sample per group answers the same envelope from
the CLI, Python and REST; the jobs (``nogat-job/1``) end ``cancelled``, expire and
outlast the request's time limit; a command whose ``rest.key`` is true is refused
without the key, and a path option whatever the key.
"""

import io
import json
import shlex
import time
from contextlib import redirect_stdout
from importlib import resources
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

pytest.importorskip("starlette")

from starlette.testclient import TestClient  # noqa: E402

from hydrolog.catalog import data_commands, format_command, run_command  # noqa: E402
from hydrolog.cli.main import main as cli  # noqa: E402
from hydrolog.server._app import build_app  # noqa: E402
from tests.contract._nogat import validator  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
KEY = "test-key"
OAS = ROOT / "tests" / "fixtures" / "openapi" / "oas-3.1-schema-2022-10-07.json"
SLOW = "tests.integration.gui._slow_worker"
PMAXTP = "tests.integration.server._pmaxtp_worker"


def _paths(command):
    return {option.name for option in command.options if option.path_role}


def _inline_example(command):
    paths = _paths(command)
    for example in command.examples:
        if not paths.intersection(example):
            return dict(example)
    return None


def _call(client, command, options, **headers):
    route = command.rest
    if route.method == "GET":
        return client.get(route.path, params=options, headers=headers)
    return client.post(route.path, json=options, headers=headers)


NOGAT_DOCUMENTS = {
    "hydrolog-commands/1": "commands-1",
    "hydrolog-command-list/1": "command-list-1",
}


def _result_validator(schema_id):
    if schema_id in NOGAT_DOCUMENTS:  # the catalog's own documents: Nogat's schemas
        return validator(NOGAT_DOCUMENTS[schema_id])
    name = schema_id.replace("/", "-") + ".schema.json"
    text = (resources.files("hydrolog") / "schemas" / name).read_text("utf-8")
    return Draft202012Validator(json.loads(text))


@pytest.fixture(scope="module")
def client():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("PYTHONPATH", str(ROOT))
        app = build_app(workers=2, key=lambda: KEY, worker_module=PMAXTP)
        with TestClient(app) as made:
            yield made


def _app(monkeypatch, **settings):
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    settings.setdefault("key", lambda: KEY)
    return build_app(**settings)


def _wait(client, location, *, until=("queued", "running"), timeout_s=60.0):
    deadline = time.monotonic() + timeout_s
    while True:
        document = client.get(f"/api/v1/{location}").json()
        if document["state"] not in until or time.monotonic() > deadline:
            return document
        time.sleep(0.05)


# --- the routes against the catalog --------------------------------------------------


def test_every_command_has_its_route_and_its_answer_matches_its_schema(client):
    answered = 0
    for command in data_commands():
        route = command.rest
        if route is None:
            answer = client.get(f"/api/v1/{command.group}/{command.subcommand}")
            assert answer.status_code == 403, command.name
            assert answer.json()["details"]["reason"] == "not_served"
            continue
        assert route.path == f"/api/v1/{command.group}/{command.subcommand}"
        example = _inline_example(command)
        if example is None:
            # every example reads a file: the route exists and names the inline form
            given = dict(command.examples[0])
            answer = _call(client, command, given, **{"X-API-Key": KEY})
            assert answer.status_code == 403, (command.name, answer.text[:300])
            assert answer.json()["details"]["reason"] == "local_option"
            continue
        answer = _call(client, command, example, **{"X-API-Key": KEY})
        assert answer.status_code == 200, (command.name, answer.text[:300])
        envelope = answer.json()
        validator("result-1").validate(envelope)
        assert envelope["command"] == command.name
        _result_validator(command.result_schema).validate(envelope["result"])
        answered += 1
    assert answered >= 40  # the commands with an inline example, all of them


def test_the_openapi_document_is_openapi_3_1_and_agrees_with_the_catalog(client):
    document = client.get("/api/v1/openapi.json").json()
    Draft202012Validator(json.loads(OAS.read_text("utf-8"))).validate(document)
    assert document["servers"] == [
        {"url": "../v1", "description": document["servers"][0]["description"]}
    ]
    operations = {
        operation["operationId"]: (path, method)
        for path, item in document["paths"].items()
        for method, operation in item.items()
    }
    for command in data_commands():
        if command.rest is None:
            assert command.operation_id not in operations
            continue
        path, method = operations[command.operation_id]
        assert "/api/v1" + path == command.rest.path
        assert method == command.rest.method.lower()


def test_the_old_route_of_precip_hyetograph_answers_with_the_notice_unlisted(client):
    """Hydrolog 0.11.1 renamed ``precip hietogram`` (ADR-0077): its old route and option
    answer through the 0.11.x line, and OpenAPI names only the new route."""
    command = next(c for c in data_commands() if c.name == "precip hyetograph")
    storm = {"total_mm": 30.0, "duration_min": 60.0, "timestep_min": 10.0}
    new = _call(client, command, {"hyetograph_type": "beta", **storm})

    (route,) = command.deprecated_routes
    old = client.request(
        route.method,
        route.path,
        **(
            {"params": {"hietogram_type": "beta", **storm}}
            if route.method == "GET"
            else {"json": {"hietogram_type": "beta", **storm}}
        ),
    )

    assert route.path == "/api/v1/precip/hietogram"
    assert (old.status_code, new.status_code) == (200, 200)
    assert old.json()["result"] == new.json()["result"]
    assert [(n["code"], n["details"]["name"]) for n in old.json()["notices"]] == [
        ("deprecated", "precip hietogram"),
        ("deprecated", "hietogram_type"),
    ]
    paths = client.get("/api/v1/openapi.json").json()["paths"]
    assert "/precip/hyetograph" in paths
    assert not [path for path in paths if "hietogram" in path]
    (operation,) = paths["/precip/hyetograph"].values()
    assert "hietogram" not in json.dumps(operation.get("parameters", []))
    assert "hietogram_type" not in json.dumps(operation.get("requestBody", {}))


def test_the_server_document_is_nogat_server_1(client):
    document = client.get("/api/v1/server").json()
    validator("server-1").validate(document)
    (service,) = document["services"]
    assert service["tool"] == "hydrolog"
    assert service["api"] == {"1": "/api/v1"}
    assert "jobs" in service["capabilities"]
    assert "gui" not in service["capabilities"]


def test_the_command_list_gives_each_route_as_served(client):
    answer = client.get("/api/v1/commands/list")
    document = answer.json()["result"]
    validator("command-list-1").validate(document)
    entries = {entry["name"]: entry for entry in document["commands"]}
    assert entries["commands batch"]["rest"]["key"] is True
    assert entries["config show"]["rest"]["key"] is True
    assert entries["gui serve"]["rest"] is None
    assert entries["route lag"]["rest"] == {
        "method": "POST",
        "path": "/api/v1/route/lag",
        "key": False,
    }
    assert entries["view attribution"]["rest"] == {
        "method": "GET",
        "path": "/api/v1/view/attribution",
        "key": False,
    }


def test_route_network_answers_its_schematic_inline_as_the_file_of_the_cli(
    client, tmp_path
):
    (command,) = [c for c in data_commands() if c.name == "route network"]
    example = next(dict(e) for e in command.examples if e.get("include_schematic"))
    target = tmp_path / "net.svg"
    run_command(command, {**example, "include_schematic": False, "schematic": target})

    answer = client.post(command.rest.path, json=example)

    assert answer.status_code == 200, answer.text[:300]
    result = answer.json()["result"]
    _result_validator(command.result_schema).validate(result)
    assert result["schematic_svg"] == target.read_text(encoding="utf-8")


def test_cli_python_and_rest_give_one_envelope_per_group(client):
    seen = set()
    for command in data_commands():
        example = _inline_example(command)
        if command.group in seen or command.rest is None or example is None:
            continue
        if command.rest.key or command.network:
            continue
        seen.add(command.group)
        python = run_command(command, example).to_dict()
        rest = _call(client, command, example).json()
        out = io.StringIO()
        with redirect_stdout(out):
            code = cli([*shlex.split(format_command(command, example))[1:], "--json"])
        assert code == 0, command.name
        line = json.loads(out.getvalue())
        assert python == rest == line, command.name
    assert len(seen) >= 12


# --- access, refusals, caching -------------------------------------------------------


def test_a_keyed_command_is_refused_without_the_key(client):
    missing = client.get("/api/v1/config/show")
    assert missing.status_code == 401
    assert missing.json()["details"]["reason"] == "api_key_missing"
    wrong = client.get("/api/v1/config/show", headers={"X-API-Key": "nope"})
    assert wrong.json()["details"]["reason"] == "api_key_invalid"
    job = client.post(
        "/api/v1/jobs",
        json={"command": "commands batch", "options": {"calls": []}},
    )
    assert job.status_code == 401
    right = client.get("/api/v1/config/show", headers={"X-API-Key": KEY})
    assert right.status_code == 200


def test_a_server_without_a_key_refuses_every_keyed_command(monkeypatch):
    with TestClient(_app(monkeypatch, workers=1, key=lambda: None)) as made:
        answer = made.get("/api/v1/config/show", headers={"X-API-Key": "x"})
    assert answer.status_code == 401
    assert answer.json()["details"]["reason"] == "api_key_not_configured"


def test_a_path_option_is_forbidden_and_the_problem_names_the_inline_form(client):
    read = client.post(
        "/api/v1/stats/daily",
        json={"input_file": "/etc/passwd", "value_column": "Q", "date_column": "d"},
        headers={"X-API-Key": KEY},
    )
    assert read.status_code == 403
    assert read.headers["content-type"] == "application/problem+json"
    problem = read.json()
    validator("error-1").validate(problem)
    assert problem["details"]["reason"] == "local_option"
    assert ["values", "dates"] in problem["details"]["inline"]
    write = client.post(
        "/api/v1/route/lag",
        json={"lag_min": 10, "times_min": [0, 10], "discharge_m3s": [1, 2]}
        | {"output": "/tmp/x.csv"},
    )
    assert write.status_code == 403
    assert write.json()["details"]["option"] == "output"


def test_problems_follow_accept_language_and_routing_errors_are_problems(client):
    invalid = client.get(
        "/api/v1/tc/kirpich",
        params={"length_km": "abc", "slope_m_per_m": 0.02},
        headers={"Accept-Language": "pl"},
    )
    assert invalid.status_code == 400
    assert invalid.headers["content-language"] == "pl"
    assert invalid.json()["title"] == "Nieprawidłowe dane wejściowe"
    assert invalid.json()["errors"][0]["pointer"] == "/query/length_km"
    method = client.post("/api/v1/tc/kirpich", json={})
    assert method.status_code == 405
    assert method.headers["allow"] == "GET, HEAD"
    unknown = client.get("/api/v1/no/route")
    assert unknown.status_code == 404


def test_a_get_answer_is_public_with_an_etag_and_a_post_is_not_stored(client):
    options = {"length_km": 8.2, "slope_m_per_m": 0.023}
    first = client.get("/api/v1/tc/kirpich", params=options)
    assert first.headers["cache-control"] == "public, max-age=3600"
    again = client.get(
        "/api/v1/tc/kirpich",
        params=options,
        headers={"If-None-Match": first.headers["etag"]},
    )
    assert again.status_code == 304
    posted = client.post(
        "/api/v1/cn/weighted", json={"cn_values": [70, 80]} | {"areas": [1, 1]}
    )
    assert posted.headers["cache-control"] == "no-store"


def test_pmaxtp_answers_from_the_cache_of_a_day(client):
    options = {
        "latitude": 52.2297,
        "longitude": 21.0122,
        "duration_min": 60,
        "probability_percent": 1,
    }
    first = client.get("/api/v1/precip/pmaxtp", params=options)
    assert first.status_code == 200, first.text[:300]
    second = client.get("/api/v1/precip/pmaxtp", params=options)
    assert second.json() == first.json()
    assert second.headers["cache-control"].startswith("public, max-age=")
    assert 86_000 < int(second.headers["cache-control"].split("=")[1]) <= 86_400


# --- jobs -----------------------------------------------------------------------------


def _batch(length_km):
    call = {"command": "tc kirpich", "options": {"length_km": length_km}}
    call["options"]["slope_m_per_m"] = 0.02
    return {"command": "commands batch", "options": {"calls": [call]}}


def test_a_long_job_outlasts_the_requests_time_limit(monkeypatch):
    app = _app(monkeypatch, workers=1, run_timeout_s=0.5, worker_module=SLOW)
    with TestClient(app) as made:
        body = _batch(1.5)
        sync = made.post("/api/v1/commands/batch", json=body["options"])
        sync = made.post(
            "/api/v1/commands/batch",
            json=body["options"],
            headers={"X-API-Key": KEY},
        )
        assert sync.json()["status"] == "cancelled"
        assert sync.json()["notices"][0]["code"] == "timeout"
        started = made.post("/api/v1/jobs", json=body, headers={"X-API-Key": KEY})
        assert started.status_code == 202
        location = started.headers["location"]
        assert location == f"jobs/{started.json()['id']}"
        validator("job-1").validate(started.json())
        running = made.get(f"/api/v1/{location}/result")
        assert running.status_code == 409
        assert running.json()["details"]["reason"] == "job_running"
        ended = _wait(made, location)
        validator("job-1").validate(ended)
        assert ended["state"] == "succeeded"
        assert ended["progress"] == {"done": 1, "total": 1}
        result = made.get(f"/api/v1/{location}/result").json()
        assert result["status"] == "ok"
        assert result["result"]["results"][0]["status"] == "ok"


def test_a_cancelled_job_ends_cancelled_running_or_queued(monkeypatch):
    app = _app(monkeypatch, workers=1, job_workers=1, worker_module=SLOW)
    with TestClient(app) as made:
        headers = {"X-API-Key": KEY}
        running = made.post("/api/v1/jobs", json=_batch(30), headers=headers).json()
        queued = made.post("/api/v1/jobs", json=_batch(30), headers=headers).json()
        _wait(made, f"jobs/{running['id']}", until=("queued",))
        for job in (queued, running):
            answer = made.post(f"/api/v1/jobs/{job['id']}/cancel")
            assert answer.status_code == 202
        never = _wait(made, f"jobs/{queued['id']}")
        stopped = _wait(made, f"jobs/{running['id']}")
        for document in (never, stopped):
            validator("job-1").validate(document)
            assert document["state"] == "cancelled"
        assert never["started_at"] is None
        assert stopped["started_at"] is not None
        result = made.get(f"/api/v1/jobs/{running['id']}/result").json()
        assert result["status"] == "cancelled"
        assert result["notices"][0]["code"] == "job_cancelled"


def test_an_ended_job_expires_after_its_hour(monkeypatch):
    now = [1000.0]
    app = _app(monkeypatch, workers=1, job_keep_s=3600, clock=lambda: now[0])
    with TestClient(app) as made:
        started = made.post(
            "/api/v1/jobs", json=_batch(0.1), headers={"X-API-Key": KEY}
        ).json()
        ended = _wait(made, f"jobs/{started['id']}")
        assert ended["state"] == "succeeded"
        now[0] += 3601
        expired = made.get(f"/api/v1/jobs/{started['id']}")
        assert expired.status_code == 404
        assert expired.json()["details"]["reason"] == "job_expired"
        unknown = made.get("/api/v1/jobs/" + "0" * 32)
        assert unknown.json()["details"]["reason"] == "no_job"


def test_two_active_jobs_per_client_counted_behind_a_trusted_proxy(monkeypatch):
    app = _app(monkeypatch, workers=1, worker_module=SLOW, trusted_proxies="testclient")
    with TestClient(app) as made:

        def start(address):
            return made.post(
                "/api/v1/jobs",
                json=_batch(30),
                headers={"X-API-Key": KEY, "X-Forwarded-For": address},
            )

        assert start("203.0.113.5").status_code == 202
        assert start("203.0.113.5").status_code == 202
        third = start("203.0.113.5")
        assert third.status_code == 429
        assert third.json()["details"]["reason"] == "job_limit"
        assert third.headers["retry-after"] == "10"
        assert start("203.0.113.6").status_code == 202
        for job in made.app.state.server.jobs.active():
            made.app.state.server.job_runner.cancel(job.future)


def test_a_command_that_is_not_long_is_no_job(client):
    answer = client.post("/api/v1/jobs", json={"command": "tc kirpich", "options": {}})
    assert answer.status_code == 400
    assert answer.json()["details"]["reason"] == "not_a_job"
