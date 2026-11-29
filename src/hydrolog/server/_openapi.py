"""The OpenAPI 3.1 document and ``nogat-server/1`` of ``hydrolog server`` (ADR-0075).

``GET /api/v1/openapi.json`` answers the OpenAPI document (AGI-6.2), built from the
catalog: every served command is an operation whose ``operationId`` is the command's
``operation_id``, with its summary, its description and rules (when to use it and when
not), its options (the query of a ``GET``, the JSON body of a ``POST``; the options with
a ``path_role``, which the server refuses, are left out), its examples and the problems
it answers; ``/server``, ``/openapi.json`` and the jobs are the server's own. The paths
are relative to the base of the API and ``servers`` is the relative URL ``../v1``, so
the document reads right at ``/api/v1/openapi.json`` and behind a proxy that routes
``/hydrolog/v1/`` to it (Latarnik, AGI-6.9). The texts are English (AGI-9.2).

``GET /api/v1/server`` answers ``nogat-server/1`` (AGI-6.7): one service, Hydrolog,
its version, its API major 1 at ``/api/v1``, its capabilities (each command group it
serves, and ``jobs``), the providers' lines of the data it fetches itself (PMAXTP's)
and, served with the GUI, the GUI's address and regulamin.
"""

from __future__ import annotations

import copy
import functools
from collections.abc import Iterable, Mapping
from typing import Any, Final

from hydrolog._attribution import provider_lines
from hydrolog._errors import BY_CODE
from hydrolog.catalog.document import input_schema
from hydrolog.catalog.envelope import RESULT_SCHEMA
from hydrolog.catalog.lines import format_command
from hydrolog.catalog.spec import API_BASE, TOOL, Command
from hydrolog.server._jobs import JOB_SCHEMA
from hydrolog.server._problems import PROBLEM_MEDIA_TYPE, REGISTRY_PAGE, http_status
from hydrolog.server._routes import Served, served_commands

__all__ = [
    "JOBS_PATH",
    "OPENAPI_PATH",
    "SERVER_PATH",
    "SERVER_SCHEMA",
    "capabilities",
    "openapi_document",
    "server_document",
]

SERVER_PATH: Final = f"{API_BASE}/server"
OPENAPI_PATH: Final = f"{API_BASE}/openapi.json"
JOBS_PATH: Final = f"{API_BASE}/jobs"
SERVER_SCHEMA: Final = "nogat-server/1"
API_KEY_HEADER: Final = "X-API-Key"
"""The header of the server's key (AGI-6.5, AGI-6.8)."""

_OPENAPI: Final = "3.1.0"
_SERVERS_URL: Final = "../v1"
_JSON: Final = "application/json"
_COMMON_ERRORS: Final = (
    "validation_error",
    "forbidden",
    "rate_limited",
    "internal_error",
)
_DESCRIPTION: Final = (
    "The REST interface of Hydrolog's command catalog: every command with a route is "
    "served at /api/v1/<group>/<verb> (GET for options a URL carries, POST with a JSON "
    "object of the options otherwise) and answers the hydrolog-result/1 envelope, as "
    "`hydrolog <group> <verb> --json` prints it; an error is application/problem+json "
    "with the fields of hydrolog-error/1. The server takes no file path: an option "
    "with a path_role is refused (forbidden, reason local_option) and its inline form "
    "is used instead. A long command (`long` in the catalog) also runs as a job, "
    "nogat-job/1, at POST /api/v1/jobs. A command whose rest.key is true needs the "
    "server's key in X-API-Key."
)


def capabilities() -> list[str]:
    """Return what the server serves: each served command group, then ``jobs``."""
    groups = list(dict.fromkeys(served.command.group for served in served_commands()))
    return [*groups, "jobs"]


def server_document(
    version: str,
    *,
    gui: str | None = None,
    terms: Mapping[str, str] | None = None,
) -> dict[str, Any]:
    """Return ``nogat-server/1`` of this server (AGI-6.7).

    Parameters
    ----------
    version : str
        The version of Hydrolog.
    gui : str, optional
        The address of the GUI served with the API (``hydrolog gui serve``).
    terms : Mapping, optional
        ``{url, version}`` of the regulamin of a public GUI (DEV-15.7).
    """
    lines = provider_lines().get("pmaxtp", {})
    service: dict[str, Any] = {
        "tool": TOOL,
        "version": version,
        "api": {"1": API_BASE},
        "capabilities": capabilities(),
    }
    if gui is not None:
        service["gui"] = gui
    if terms is not None:
        service["terms"] = dict(terms)
    if lines.get("attribution"):
        service["attribution"] = list(lines["attribution"])
    if lines.get("terms_notice"):
        service["terms_notice"] = list(lines["terms_notice"])
    return {"schema": SERVER_SCHEMA, "services": [service]}


# --- OpenAPI ----------------------------------------------------------------------


def _problem_response(code: str) -> dict[str, Any]:
    entry = BY_CODE[code]
    return {
        "description": f"{entry.title}: {entry.meaning}",
        "content": {
            PROBLEM_MEDIA_TYPE: {"schema": {"$ref": "#/components/schemas/Problem"}}
        },
    }


def _responses(codes: Iterable[str], ok: dict[str, Any]) -> dict[str, Any]:
    responses: dict[str, Any] = {"200": ok}
    for code in codes:
        status = str(http_status(code))
        responses.setdefault(status, _problem_response(code))
    return dict(sorted(responses.items()))


def _without_paths(schema: dict[str, Any], served: Served) -> dict[str, Any]:
    """Return the input schema of a command without the options it refuses."""
    body = copy.deepcopy(schema)
    for name in served.paths:
        body["properties"].pop(name, None)
    if "oneOf" in body:
        kept = [
            group
            for group in body["oneOf"]
            if not served.paths.intersection(group["required"])
        ]
        if len(kept) >= 2:
            body["oneOf"] = kept
        elif kept:
            body.pop("oneOf")
            body["required"] = [*body.get("required", []), *kept[0]["required"]]
        else:
            body.pop("oneOf")
    examples = [
        {key: value for key, value in example.items() if key not in served.paths}
        for example in body.pop("examples", [])
    ]
    body.pop("$schema", None)
    if examples:
        body["examples"] = examples
    return body


def _errors_of(command: Command) -> list[str]:
    codes = [*command.errors, *_COMMON_ERRORS]
    if command.rest is not None and command.rest.key:
        codes.append("unauthorized")
    if command.network:
        codes.append("source_unavailable")
    return list(dict.fromkeys(codes))


def _description(command: Command) -> str:
    parts = [command.description]
    if command.rules:
        parts.append("Rules: " + " ".join(command.rules))
    examples = [format_command(command, example) for example in command.examples]
    parts.append("Example: " + examples[0])
    if command.long:
        parts.append(
            "Long: also served as a job (POST /api/v1/jobs with "
            f'{{"command": "{command.name}", "options": {{...}}}}).'
        )
    if command.network:
        parts.append(
            "Uses the network: the server keeps each answer a day per options, so a "
            "provider is asked once per key."
        )
    return "\n\n".join(parts)


def _operation(served: Served) -> dict[str, Any]:
    command = served.command
    schema = _without_paths(input_schema(command), served)
    operation: dict[str, Any] = {
        "operationId": command.operation_id,
        "summary": command.summary,
        "description": _description(command),
        "tags": [command.group],
    }
    if served.rest.method == "GET":
        required = set(schema.get("required", []))
        examples = schema.get("examples", [{}])
        parameters = []
        for name, prop in schema["properties"].items():
            parameter_schema = {k: v for k, v in prop.items() if k != "description"}
            parameter: dict[str, Any] = {
                "name": name,
                "in": "query",
                "required": name in required,
                "description": prop.get("description", name),
                "schema": parameter_schema,
            }
            for example in examples:
                if name in example:
                    parameter["example"] = example[name]
                    break
            parameters.append(parameter)
        if parameters:
            operation["parameters"] = parameters
    else:
        operation["requestBody"] = {
            "required": True,
            "content": {_JSON: {"schema": schema}},
        }
        if command.check is not None:
            operation["parameters"] = [
                {
                    "name": "check",
                    "in": "query",
                    "required": False,
                    "description": "true: plan the command without effects "
                    "(hydrolog-plan/1)",
                    "schema": {"type": "boolean", "default": False},
                }
            ]
    ok = {
        "description": f"The {RESULT_SCHEMA} envelope; its result is "
        f"{command.result_schema}.",
        "content": {_JSON: {"schema": {"$ref": "#/components/schemas/Envelope"}}},
    }
    operation["responses"] = _responses(_errors_of(command), ok)
    if served.rest.key:
        operation["security"] = [{"ApiKey": []}]
    return operation


def _own_paths() -> dict[str, Any]:
    job_id = {
        "name": "job_id",
        "in": "path",
        "required": True,
        "description": "The id of the job (32 hexadecimal digits).",
        "schema": {"type": "string", "pattern": "^[A-Za-z0-9_-]{22,64}$"},
    }
    job_ok = {
        "description": f"The job, {JOB_SCHEMA}.",
        "content": {_JSON: {"schema": {"$ref": "#/components/schemas/Job"}}},
    }
    return {
        SERVER_PATH.removeprefix(API_BASE): {
            "get": {
                "operationId": "hydrolog_server",
                "summary": "What this server serves: nogat-server/1.",
                "description": "The service, its version, the base of each API "
                "major, its capabilities, the providers' lines and, with the GUI, "
                "its address and regulamin (AGI-6.7).",
                "tags": ["server"],
                "responses": {
                    "200": {
                        "description": f"The {SERVER_SCHEMA} document.",
                        "content": {_JSON: {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        OPENAPI_PATH.removeprefix(API_BASE): {
            "get": {
                "operationId": "hydrolog_openapi",
                "summary": "This OpenAPI document.",
                "description": "The OpenAPI 3.1 document of the server (AGI-6.2).",
                "tags": ["server"],
                "responses": {
                    "200": {
                        "description": "The document.",
                        "content": {_JSON: {"schema": {"type": "object"}}},
                    }
                },
            }
        },
        JOBS_PATH.removeprefix(API_BASE): {
            "post": {
                "operationId": "hydrolog_jobs_start",
                "summary": "Start a job: the run of a long command.",
                "description": "Starts the command as a job (AGI-6.10): the body is "
                '{"command": "<group> <verb>", "options": {...}}, the options as the '
                "command's route takes them; access as for the command (its key "
                "when rest.key is true). Answers 202, Location: jobs/<id> and the "
                "job. A command that is not long is refused (validation_error, "
                "reason not_a_job); each client has at most 2 active jobs "
                "(rate_limited, reason job_limit).",
                "tags": ["server"],
                "requestBody": {
                    "required": True,
                    "content": {
                        _JSON: {"schema": {"$ref": "#/components/schemas/JobStart"}}
                    },
                },
                "responses": {
                    "202": {
                        "description": "The job was started.",
                        "headers": {
                            "Location": {
                                "description": "jobs/<id>, relative",
                                "schema": {"type": "string"},
                            }
                        },
                        "content": {
                            _JSON: {"schema": {"$ref": "#/components/schemas/Job"}}
                        },
                    },
                    **{
                        str(http_status(code)): _problem_response(code)
                        for code in (
                            "validation_error",
                            "unauthorized",
                            "forbidden",
                            "rate_limited",
                        )
                    },
                },
            }
        },
        f"{JOBS_PATH.removeprefix(API_BASE)}/{{job_id}}": {
            "get": {
                "operationId": "hydrolog_jobs_read",
                "summary": "The state of a job.",
                "description": f"The job's {JOB_SCHEMA} document until it expires an "
                "hour after it ended (then not_found, reason job_expired).",
                "tags": ["server"],
                "parameters": [job_id],
                "responses": {"200": job_ok, "404": _problem_response("not_found")},
            }
        },
        f"{JOBS_PATH.removeprefix(API_BASE)}/{{job_id}}/result": {
            "get": {
                "operationId": "hydrolog_jobs_result",
                "summary": "The result of an ended job.",
                "description": "What the command's synchronous route answers: the "
                "envelope or the problem of its error; before the job ends 409 "
                "conflict, reason job_running.",
                "tags": ["server"],
                "parameters": [job_id],
                "responses": {
                    "200": {
                        "description": f"The {RESULT_SCHEMA} envelope.",
                        "content": {
                            _JSON: {"schema": {"$ref": "#/components/schemas/Envelope"}}
                        },
                    },
                    "404": _problem_response("not_found"),
                    "409": _problem_response("conflict"),
                },
            }
        },
        f"{JOBS_PATH.removeprefix(API_BASE)}/{{job_id}}/cancel": {
            "post": {
                "operationId": "hydrolog_jobs_cancel",
                "summary": "Cancel a job.",
                "description": "A queued job ends at once, a running one when its "
                "worker is stopped; the job ends cancelled. Answers 202 and the job.",
                "tags": ["server"],
                "parameters": [job_id],
                "responses": {
                    "202": {
                        "description": "The cancellation was accepted.",
                        "content": {
                            _JSON: {"schema": {"$ref": "#/components/schemas/Job"}}
                        },
                    },
                    "404": _problem_response("not_found"),
                },
            }
        },
    }


def _components() -> dict[str, Any]:
    return {
        "schemas": {
            "Envelope": {
                "type": "object",
                "description": f"{RESULT_SCHEMA}: Nogat's result-1 envelope.",
                "required": ["schema", "tool", "version", "command", "status"],
                "properties": {
                    "schema": {"const": RESULT_SCHEMA},
                    "tool": {"const": TOOL},
                    "version": {"type": "string"},
                    "command": {"type": "string"},
                    "check": {"type": "boolean"},
                    "status": {"enum": ["ok", "partial", "failed", "cancelled"]},
                    "result": {},
                    "notices": {"type": "array", "items": {"type": "object"}},
                    "attribution": {"type": "array", "items": {"type": "string"}},
                    "terms_notice": {"type": "array", "items": {"type": "string"}},
                },
            },
            "Problem": {
                "type": "object",
                "description": "RFC 9457 problem with the fields of hydrolog-error/1 "
                f"(AGI-6.3); type is the code's entry of {REGISTRY_PAGE}.",
                "required": ["type", "title", "status", "code", "message"],
                "properties": {
                    "type": {"type": "string", "format": "uri"},
                    "title": {"type": "string"},
                    "status": {"type": "integer"},
                    "detail": {"type": "string"},
                    "instance": {"type": "string"},
                    "schema": {"const": "hydrolog-error/1"},
                    "code": {"type": "string"},
                    "message": {"type": "string"},
                    "hint": {"type": "string"},
                    "details": {"type": "object"},
                    "exit_code": {"type": ["integer", "null"]},
                    "command": {"type": "string"},
                    "errors": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "pointer": {"type": "string"},
                                "type": {"type": "string"},
                                "message": {"type": "string"},
                            },
                        },
                    },
                },
            },
            "Job": {
                "type": "object",
                "description": f"{JOB_SCHEMA} (Nogat schemas/exchange/job-1).",
                "required": ["schema", "id", "tool", "command", "state", "created_at"],
                "properties": {
                    "schema": {"const": JOB_SCHEMA},
                    "id": {"type": "string"},
                    "tool": {"const": TOOL},
                    "command": {"type": "string"},
                    "state": {
                        "enum": [
                            "queued",
                            "running",
                            "succeeded",
                            "partial",
                            "failed",
                            "interrupted",
                            "cancelled",
                        ]
                    },
                    "progress": {
                        "type": "object",
                        "properties": {
                            "done": {"type": "integer"},
                            "total": {"type": "integer"},
                        },
                    },
                    "created_at": {"type": "string", "format": "date-time"},
                    "started_at": {"type": ["string", "null"], "format": "date-time"},
                    "finished_at": {"type": ["string", "null"], "format": "date-time"},
                },
            },
            "JobStart": {
                "type": "object",
                "required": ["command"],
                "properties": {
                    "command": {
                        "type": "string",
                        "description": "A long catalog command, <group> <verb>.",
                    },
                    "options": {"type": "object", "default": {}},
                },
                "additionalProperties": False,
            },
        },
        "securitySchemes": {
            "ApiKey": {
                "type": "apiKey",
                "in": "header",
                "name": API_KEY_HEADER,
                "description": "The server's key (HYDROLOG_API_KEY or "
                "HYDROLOG_API_KEY_FILE), for the commands whose rest.key is true.",
            }
        },
    }


@functools.cache
def openapi_document(version: str) -> Mapping[str, Any]:
    """Return the OpenAPI 3.1 document of the server (the same object every time).

    Parameters
    ----------
    version : str
        The version of Hydrolog (``info.version``).
    """
    paths = _own_paths()
    tags: dict[str, str] = {}
    for served in served_commands():
        path = served.rest.path.removeprefix(API_BASE)
        paths[path] = {served.rest.method.lower(): _operation(served)}
        tags.setdefault(served.command.group, served.command.group)
    return {
        "openapi": _OPENAPI,
        "info": {
            "title": "Hydrolog",
            "version": version,
            "summary": "Hydrological calculations of Hydrolog's command catalog",
            "description": _DESCRIPTION,
            "license": {"name": "MIT", "identifier": "MIT"},
        },
        "servers": [
            {
                "url": _SERVERS_URL,
                "description": "The base of the API, relative to this document.",
            }
        ],
        "tags": [
            {"name": "server", "description": "The server's own routes."},
            *(
                {"name": name, "description": f"The commands of the group {name}."}
                for name in tags
            ),
        ],
        "paths": paths,
        "components": _components(),
    }
