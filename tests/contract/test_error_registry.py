"""Hydrolog's error codes and documents are those of Nogat's registry (ERR-3).

Hydrolog's errors are Szkarpawa's (:mod:`hydrolog.exceptions`); Hydrolog's own are the
registry codes it can end a call with (:data:`hydrolog.ERROR_CODES`, ERR-1: none of
its own) and its ``hydrolog-error/1`` documents, which validate against Nogat's
``error-1`` (the copy that Szkarpawa ships) for every error class, in both languages.
The registry, its copies and the error module generated from it are tested in
Szkarpawa.
"""

import pytest
from szkarpawa.schemas import validator

from hydrolog.exceptions import (
    ERROR_CODES,
    ERROR_SCHEMA,
    CalculationError,
    ConflictError,
    ErrorSpec,
    ForbiddenPathError,
    InputDataError,
    InvalidParameterError,
    MissingDependencyError,
    NotFoundError,
    OutputError,
    error_document,
)

EXIT_CODES = {
    "internal_error": 1,
    "validation_error": 2,
    "not_found": 3,
    "conflict": 4,
    "source_unavailable": 5,
    "missing_dependency": 6,
    "data_error": 7,
    "io_error": 9,
    "forbidden": 12,
    "calculation_error": 13,
    "cancelled": 130,
    "terminated": 143,
}
"""The codes Hydrolog ends a call with and their exit codes (ERR-3)."""


def test_the_codes_are_those_hydrolog_uses_with_their_exit_codes():
    assert {code: spec.exit_code for code, spec in ERROR_CODES.items()} == EXIT_CODES


def test_the_codes_are_read_only():
    with pytest.raises(TypeError):
        ERROR_CODES["new"] = ErrorSpec("internal_error", "a", "b", 1)  # type: ignore[index]


def test_the_document_carries_every_key_of_the_exception():
    exc = InvalidParameterError(
        "Option 'cn': must be <= 100, got 120",
        details={"option": "cn", "reason": "maximum", "maximum": 100, "value": 120},
        hint="Use 0-100.",
    )

    document = error_document(exc, command="cn lookup", lang="en")

    assert list(document) == [
        "schema",
        "code",
        "title",
        "message",
        "hint",
        "details",
        "exit_code",
        "command",
    ]
    assert document == {
        "schema": ERROR_SCHEMA,
        "code": "validation_error",
        "title": "Invalid input",
        "message": "Option 'cn': must be <= 100, got 120",
        "hint": "Use 0-100.",
        "details": {"option": "cn", "reason": "maximum", "maximum": 100, "value": 120},
        "exit_code": 2,
        "command": "cn lookup",
    }
    assert ERROR_SCHEMA == "hydrolog-error/1"


@pytest.mark.parametrize(
    "exc",
    [
        InvalidParameterError("bad", details={"option": "cn", "reason": "maximum"}),
        InvalidParameterError("bad", hint="Use 0-100."),
        NotFoundError("missing", details={"path": "x.csv"}),
        ConflictError("exists", details={"reason": "output_exists", "paths": ["a"]}),
        MissingDependencyError("extra", hint="uv add 'hydrolog[raster]'"),
        InputDataError("malformed"),
        OutputError("not writable", details={"reason": "output_unwritable"}),
        ForbiddenPathError("outside"),
        CalculationError("no convergence"),
        RuntimeError("bug"),
        FileNotFoundError(2, "No such file", "x"),
    ],
)
@pytest.mark.parametrize("lang", ["en", "pl"])
def test_error_documents_validate_against_the_error_schema(exc, lang):
    document = error_document(exc, command="tc kirpich", lang=lang)

    validator("error-1").validate(document)
    assert document["schema"] == "hydrolog-error/1"
    assert document["exit_code"] == ERROR_CODES[document["code"]].exit_code
