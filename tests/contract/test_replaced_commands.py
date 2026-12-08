"""The commands that Statystyk and Meteorolog replace (Nogat ECO-108, plan H1).

Hydrolog 0.14.0 keeps, for one minor version, the fifteen commands whose computations
moved to Statystyk and Meteorolog: each keeps its declaration of 0.13.0 with
``replaced_by``, the replacing command as its program's command line names it, and its
operation runs that command. An alias answers in Hydrolog's envelope
(``hydrolog-result/1``, the result schema of 0.13.0) with the notice ``deprecated``
first, no listing names it, and Hydrolog 0.15.0 removes it (``Tool.removed_in``).

The tests hold every alias to its replacement: the replacing command takes the alias's
options alike, and every case of the alias's reference corpus gives on the replacement
the recorded result, notices and error of the alias, without the result's ``schema``
and the leading ``deprecated``. Like the corpus, the cases run on Linux only.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any, Final

import pytest
from meteorolog.tool import TOOL as METEOROLOG
from statystyk.tool import TOOL as STATYSTYK
from szkarpawa import Command, Option, Tool
from szkarpawa.testing import corpus

from hydrolog.catalog import NOTICES
from hydrolog.tool import TOOL
from tests.contract.test_reference_corpus import RECORDING_PLATFORM, REFERENCE

FIXTURES: Final = Path(__file__).resolve().parents[1] / "fixtures"

REPLACED: Final = {
    "stats flood-frequency": "statystyk series frequency",
    "stats mann-kendall": "statystyk series trend",
    "stats homogeneity": "statystyk series homogeneity",
    "stats harmonics": "statystyk series harmonics",
    "stats seasonality": "statystyk series seasonality",
    "stats threshold-events": "statystyk series threshold-events",
    "stats duration-curve": "statystyk series duration-curve",
    "stats daily": "statystyk aggregate daily",
    "stats monthly": "statystyk aggregate monthly",
    "meteo precipitation": "meteorolog climate precipitation",
    "meteo spells": "meteorolog climate spells",
    "meteo spi": "meteorolog climate spi",
    "meteo temperature": "meteorolog climate temperature",
    "meteo snow": "meteorolog climate snow",
    "meteo hydrothermal": "meteorolog climate hydrothermal",
}
"""Every command of Hydrolog that another program's command replaces, and that one."""

PROGRAMS: Final[dict[str, Tool]] = {"statystyk": STATYSTYK, "meteorolog": METEOROLOG}
ALIASES: Final = [command for command in TOOL.commands() if command.replaced_by]


def _replacement(alias: Command) -> tuple[Tool, Command]:
    """The program and the command that replace an alias (its ``replaced_by``)."""
    assert alias.replaced_by is not None
    program, _, name = alias.replaced_by.partition(" ")
    tool = PROGRAMS[program]
    return tool, tool.get_command(name)


def _taken(option: Option) -> tuple[Any, ...]:
    """What decides how an option's value is taken: everything but its texts."""
    return (
        option.type,
        option.required,
        option.default,
        option.choices,
        option.minimum,
        option.maximum,
        option.exclusive_minimum,
        option.exclusive_maximum,
        option.unit,
        option.path_role,
        option.deprecated_names,
    )


def _without_schema(form: dict[str, Any]) -> dict[str, Any]:
    """A canonical form whose result lacks ``schema``, the one key of the program."""
    if "result" not in form:
        return form
    result = {key: value for key, value in form["result"].items() if key != "schema"}
    return {**form, "result": result}


def _as_replacement(alias: Command, recorded: dict[str, Any]) -> dict[str, Any]:
    """The recorded form of an alias's case as its replacement gives it."""
    if "error" in recorded:
        return recorded
    first, *notices = recorded["notices"]
    assert first == {
        "level": "warning",
        "code": "deprecated",
        "details": {
            "name": alias.name,
            "replacement": alias.replaced_by,
            "removed_in": "0.15.0",
        },
    }
    return _without_schema({**recorded, "notices": notices})


def _cases() -> list[Any]:
    cases = []
    for alias in ALIASES:
        path = corpus.corpus_path(REFERENCE, alias.name)
        cases += [
            pytest.param(alias, path, case, id=f"{alias.name}:{case.name}")
            for case in corpus.load(path).cases
        ]
    return cases


def test_the_replaced_commands_are_the_fifteen_moved_ones():
    assert {alias.name: alias.replaced_by for alias in ALIASES} == REPLACED
    assert TOOL.removed_in == "0.15.0"


@pytest.mark.parametrize("alias", ALIASES, ids=lambda alias: alias.name)
def test_the_replacement_takes_the_options_of_the_alias(alias):
    """Each option of the alias is the replacement's (texts aside); an option only the
    replacement has keeps its default when the alias passes its options on."""
    _, replacement = _replacement(alias)
    theirs = {option.name: option for option in replacement.options}

    for option in alias.options:
        assert option.name in theirs, option.name
        assert _taken(option) == _taken(theirs[option.name]), option.name
    for name in theirs.keys() - {option.name for option in alias.options}:
        assert not theirs[name].required, name
        assert theirs[name].default is not None, name
    assert replacement.one_of == alias.one_of
    assert set(replacement.errors) == set(alias.errors)


@pytest.mark.skipif(
    sys.platform != RECORDING_PLATFORM,
    reason="the corpus is recorded and checked on Linux (Nogat ECO-097)",
)
@pytest.mark.parametrize(("alias", "path", "case"), _cases())
def test_every_case_of_an_alias_is_what_its_replacement_gives(alias, path, case):
    tool, replacement = _replacement(alias)

    current = corpus.run_case(
        tool, replacement.name, case.options, files=path.with_suffix("")
    )

    comparison = corpus.compare(
        _as_replacement(alias, case.canonical), _without_schema(current)
    )
    assert comparison.holds(case.bound), comparison.differences[:5]


def test_every_notice_of_an_alias_s_corpus_is_in_hydrologs_registry():
    """An alias answers in Hydrolog's envelope: each notice its corpus records, those
    of the replacing program included, has its code in Hydrolog's registry, though
    Hydrolog's own analyses no longer give some (``short_record``,
    ``outside_support``)."""
    recorded = {
        notice["code"]
        for alias in ALIASES
        for case in corpus.load(corpus.corpus_path(REFERENCE, alias.name)).cases
        for notice in case.canonical.get("notices", [])
    }

    assert "deprecated" in recorded
    assert sorted(recorded - NOTICES.keys()) == []


_EXPORT: Final = {
    "input_file": str(FIXTURES / "obserwator_series_export.csv"),
    "value_column": "Q [m3/s]",
    "date_column": "date",
}
_MAXIMA: Final = {"values": [210.0, 185.0, 320.0, 260.0, 150.0, 410.0, 275.0, 230.0]}


@pytest.mark.parametrize(
    ("called", "name", "options", "carried"),
    [
        ("stats daily", "stats daily", _EXPORT, "attribution"),
        (
            "hydrolog_stats_flood_frequency",
            "stats flood-frequency",
            _MAXIMA,
            "formula_versions",
        ),
    ],
    ids=["by-name", "by-operation-id"],
)
def test_an_alias_answers_in_hydrolog_s_envelope_with_the_replacement_s_result(
    called, name, options, carried
):
    """By its name or its ``operation_id``: the notice ``deprecated`` first, then what
    the replacement gives, with the providers' lines and the formulas of its run."""
    alias = TOOL.get_command(name)
    tool, replacement = _replacement(alias)

    envelope = TOOL.run_command(called, options).to_dict()
    expected = tool.run_command(replacement, options).to_dict()

    assert expected[carried], "the case must carry what the nested run passes on"
    assert (envelope["schema"], envelope["tool"], envelope["command"]) == (
        "hydrolog-result/1",
        "hydrolog",
        name,
    )
    assert envelope["result"]["schema"] == alias.result_schema
    assert envelope["computation_version"] == alias.computation_version
    first, *notices = envelope["notices"]
    assert first["code"] == "deprecated"
    assert first["details"] == {
        "name": name,
        "replacement": REPLACED[name],
        "removed_in": "0.15.0",
    }
    assert notices == expected["notices"]
    assert _without_schema(envelope)["result"] == _without_schema(expected)["result"]
    for field in ("attribution", "terms_notice", "formula_versions"):
        assert envelope.get(field) == expected.get(field), field


def test_no_listing_names_an_alias():
    listed = {entry["name"] for entry in TOOL.list_commands().to_dict()["commands"]}

    assert listed.isdisjoint(REPLACED)
    assert "stats low-flow" in listed
