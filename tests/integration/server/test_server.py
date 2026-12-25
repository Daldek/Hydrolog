"""``hydrolog server`` serves Hydrolog's catalog (AGI §6, ADR-0075).

Every command of the catalog has its route (or answers ``not_served``) and its answer
validates against Nogat's ``result-1`` and Hydrolog's schema of its result, and ``route
network`` answers its schematic inline as the CLI writes it to a file. The server itself
(OpenAPI, ``nogat-server/1``, the command list, the key, the refusals, caching, jobs) is
Szkarpawa's and tested there (``tests/integration/server``).
"""

import json
from importlib import resources
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

pytest.importorskip("starlette")

from starlette.applications import Starlette  # noqa: E402
from starlette.routing import Mount  # noqa: E402
from szkarpawa.schemas import validator  # noqa: E402
from szkarpawa.server import create_app  # noqa: E402

from hydrolog.tool import TOOL  # noqa: E402
from tests.integration._client import local_client  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
KEY = "test-key"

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
def client(tmp_path_factory):
    """A client of a server with a run key, which it reads once, at its start."""
    config = tmp_path_factory.mktemp("config")
    key = config / "api.key"
    key.write_text(KEY, encoding="utf-8")
    key.chmod(0o600)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("PYTHONPATH", str(ROOT))
        for name in ("XDG_CONFIG_HOME", "LOCALAPPDATA"):  # the other key files
            patch.setenv(name, str(config))
        patch.setenv("HYDROLOG_API_KEY_FILE", str(key))
        app = create_app(TOOL, workers=2, request_limit=10_000)
        with local_client(app) as made:
            yield made


def test_server_health_and_api_page_survive_a_mount(client):
    mounted = local_client(Starlette(routes=[Mount("/hydrolog", app=client.app)]))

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
    assert answered >= 37  # the commands with an inline example, all of them


def test_route_network_answers_its_schematic_inline_as_the_file_of_the_cli(
    client, tmp_path
):
    command = TOOL.get_command("route network")
    example = next(dict(e) for e in command.examples if e.get("include_schematic"))
    target = tmp_path / "net.svg"
    TOOL.run_command(
        command,
        {**example, "include_schematic": False, "schematic_output": str(target)},
    )

    answer = client.post(command.rest.path, json=example)

    assert answer.status_code == 200, answer.text[:300]
    result = answer.json()["result"]
    _result_validator(command.result_schema).validate(result)
    assert result["schematic_svg"] == target.read_text(encoding="utf-8")
