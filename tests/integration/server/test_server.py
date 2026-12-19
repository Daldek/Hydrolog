"""``hydrolog server`` serves Hydrolog's catalog (AGI §6, ADR-0075).

Every command of the catalog has its route (or answers ``not_served``) and its answer
validates against Nogat's ``result-1`` and Hydrolog's schema of its result; ``route
network`` answers its schematic inline as the CLI writes it to a file, and ``precip
pmaxtp``, the one command that uses the network, answers from the cache of a day. The
server itself (OpenAPI, ``nogat-server/1``, the command list, the key, the refusals,
caching, jobs) is Szkarpawa's and tested there (``tests/integration/server``).
"""

import json
from importlib import resources
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

pytest.importorskip("starlette")

from starlette.applications import Starlette  # noqa: E402
from starlette.routing import Mount  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402
from szkarpawa.schemas import validator  # noqa: E402
from szkarpawa.server._app import build_app  # noqa: E402

from hydrolog.tool import TOOL  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
KEY = "test-key"
PMAXTP = "tests.integration.server._pmaxtp_worker"

NOGAT_DOCUMENTS = {
    "hydrolog-commands/1": "commands-1",
    "hydrolog-command-list/1": "command-list-1",
}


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
        app = build_app(TOOL, workers=2, key=lambda: KEY, worker_module=PMAXTP)
        with TestClient(app) as made:
            yield made


def test_server_health_and_api_page_survive_a_mount(client):
    mounted = TestClient(Starlette(routes=[Mount("/hydrolog", app=client.app)]))

    response = mounted.get("/hydrolog/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "app": "hydrolog",
        "version": TOOL.version,
    }
    assert response.headers["cache-control"] == "no-store"
    head = mounted.head("/hydrolog/health")
    assert head.status_code == 200
    assert head.content == b""
    assert head.headers["cache-control"] == "no-store"

    page = mounted.get("/hydrolog/api/v1/docs/")
    assert page.status_code == 200
    assert "../openapi.json" in page.text
    assert mounted.get("/hydrolog/api/v1/docs/nogat-api-docs.js").status_code == 200
    assert mounted.get("/hydrolog/api/v1/docs/nogat-api-docs.css").status_code == 200
    assert (
        mounted.get("/hydrolog/api/v1/openapi.json").json()["info"]["title"]
        == "Hydrolog"
    )


def test_every_command_has_its_route_and_its_answer_matches_its_schema(client):
    answered = 0
    for command in TOOL.commands():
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
    assert answered >= 38  # the commands with an inline example, all of them


def test_route_network_answers_its_schematic_inline_as_the_file_of_the_cli(
    client, tmp_path
):
    command = TOOL.get_command("route network")
    example = next(dict(e) for e in command.examples if e.get("include_schematic"))
    target = tmp_path / "net.svg"
    TOOL.run_command(
        command, {**example, "include_schematic": False, "schematic": str(target)}
    )

    answer = client.post(command.rest.path, json=example)

    assert answer.status_code == 200, answer.text[:300]
    result = answer.json()["result"]
    _result_validator(command.result_schema).validate(result)
    assert result["schematic_svg"] == target.read_text(encoding="utf-8")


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
