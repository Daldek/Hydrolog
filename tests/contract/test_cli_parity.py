"""Hydrolog's commands on its command line: the layouts of every example, the plans.

The tests are parametrized over Hydrolog's catalog (``TOOL.commands()``), so a command
added to it is covered without touching this file. Conventions for examples (shared
by every group): paths are relative to the repository root and point
to files that exist there (``tests/fixtures``); options that write a file
(``path_role="output"``) are redirected to a scratch directory; an example that needs
an optional extra that is not installed is skipped.

Every example prints its human summary in both languages: the generic layout of
Szkarpawa's command line, or Hydrolog's own (``Tool.renderers``: the providers of
``view attribution`` and the text of a report); a planning command plans its examples
as ``check_command`` does, and a route command without ``output`` computes
(ADR-0008); no option or group takes a word of the framework. That ``--json``,
``--schema``, ``--help`` and the errors of the command line match Python is tested in
Szkarpawa (``tests/contract/test_cli_parity.py``).
"""

import json
import os
import shlex
from pathlib import Path

import pytest
from szkarpawa import Command
from szkarpawa.cli.args import MCP_WORD, SERVER_WORD
from szkarpawa.cli.parser import GLOBAL_FLAGS, build_command_parser

from hydrolog.cli import main
from hydrolog.exceptions import MissingDependencyError
from hydrolog.tool import TOOL

REPO_ROOT = Path(__file__).resolve().parents[2]
COMMANDS = TOOL.commands()
EXAMPLES = [
    pytest.param(command, index, id=f"{command.name}#{index}")
    for command in COMMANDS
    for index in range(len(command.examples))
]
CHECKED_EXAMPLES = [
    pytest.param(command, index, id=f"{command.name}#{index}")
    for command in COMMANDS
    if command.check is not None
    for index in range(len(command.examples))
]


@pytest.fixture(autouse=True)
def _repository_root(monkeypatch, tmp_path):
    """Examples use paths relative to the repository root; no ambient settings."""
    monkeypatch.chdir(REPO_ROOT)
    for name in (
        "HYDROLOG_LANG",
        "NOGAT_LANG",
        "HYDROLOG_LOG_LEVEL",
        "NOGAT_LOG_LEVEL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NOGAT_CONFIG", str(tmp_path / "no-nogat.toml"))
    monkeypatch.setenv("COLUMNS", "100")


def _scratch_outputs(command: Command, example, directory: Path) -> dict:
    """The example with every output path moved into ``directory``."""
    adjusted = dict(example)
    for option in command.options:
        if option.writes and option.name in adjusted:
            suffix = Path(str(adjusted[option.name])).suffix
            adjusted[option.name] = str(directory / f"{option.name}{suffix}")
    return adjusted


def _arguments(command: Command, example) -> list[str]:
    """The words of the call after the program's name, as Hydrolog writes them."""
    return shlex.split(TOOL.format_command(command, example))[1:]


def _api_envelope(command: Command, example) -> dict:
    """The envelope of ``run_command``, with the files it wrote removed again.

    The CLI refuses to replace a file without ``--force``, so it has to start from
    the state ``run_command`` started from.
    """
    try:
        envelope = TOOL.run_command(command, example).to_dict()
    except MissingDependencyError as exc:
        pytest.skip(f"optional extra not installed: {exc}")
    result = envelope["result"]
    for record in result.get("files", []) if isinstance(result, dict) else []:
        os.remove(record["path"])
    return envelope


def test_the_catalog_is_not_empty():
    assert COMMANDS and EXAMPLES and CHECKED_EXAMPLES


@pytest.mark.parametrize("lang", ["pl", "en"])
@pytest.mark.parametrize(("command", "index"), EXAMPLES)
def test_human_summary_of_every_example(command, index, lang, capsys, tmp_path):
    example = _scratch_outputs(command, command.examples[index], tmp_path)
    envelope = _api_envelope(command, example)
    result = envelope["result"]

    code = main([*_arguments(command, example), "--lang", lang])
    out, err = capsys.readouterr()

    assert code == 0
    # stderr has the notices (AGI-1.4) and a batch's progress, nothing else
    if command.name != "commands batch":
        assert bool(err) == bool(envelope["notices"])
    assert out.endswith("\n") and not out.endswith("\n\n")
    lines = out.splitlines()
    schema = result.get("schema") if isinstance(result, dict) else None
    if schema == TOOL.schema("commands"):
        # The description of commands has no title line: it starts with a command.
        assert lines[0].startswith(f"{result['commands'][0]['name']} (hydrolog_")
    elif schema == TOOL.schema("guide") and "text" in result:
        # The guide is the text itself, ready to be redirected into a file.
        assert out == result["text"].rstrip("\n") + "\n"
    elif schema == "hydrolog-report-generate/1" and result.get("markdown"):
        # A report without a file is the text itself.
        assert out == result["markdown"].rstrip("\n") + "\n"
    else:
        assert lines[0] == f"{command.name}: {command.summarize(lang)}"
    if schema == "hydrolog-view-attribution/1":
        own = TOOL.renderers[schema](result, lang)
        assert isinstance(own, list)
        assert lines[1 : 1 + len(own)] == own
    if schema == TOOL.schema("command-list"):
        assert all(entry["name"] in out for entry in result["commands"])


@pytest.mark.parametrize(("command", "index"), CHECKED_EXAMPLES)
def test_check_flag_prints_the_plan_of_check_command(command, index, capsys, tmp_path):
    example = _scratch_outputs(command, command.examples[index], tmp_path)
    expected = TOOL.check_command(command, example).to_dict()

    argv = _arguments(command, example)
    code = main([*argv, "--check", "--json"])
    out, err = capsys.readouterr()

    assert (code, err) == (0, "")
    assert json.loads(out) == expected
    # a route command without `output` has no file to plan and computes (ADR-0008)
    plans = command.group != "route" or any(command.option(n).writes for n in example)
    assert expected["check"] is plans
    assert list(tmp_path.iterdir()) == [], "a plan writes nothing"


@pytest.mark.parametrize("command", COMMANDS, ids=lambda command: command.name)
def test_no_option_collides_with_the_general_flags(command):
    taken = set(GLOBAL_FLAGS)
    for option in command.options:
        flags = {option.flag, *option.deprecated_flags}
        if option.type == "boolean":
            flags |= {"--no-" + flag[2:] for flag in tuple(flags)}
        assert not flags & taken, f"{command.name}: {option.name} collides"
        taken |= flags
    build_command_parser(command)  # raises ValueError on a collision


def test_no_group_is_called_like_a_server_word():
    assert not {command.group for command in COMMANDS} & {MCP_WORD, SERVER_WORD}
