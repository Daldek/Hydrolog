"""Every line of another tool that Hydrolog shows is a line that tool reads.

The guides for agents, the catalog and the documents name commands of the producers and
of the tools that took commands over. Each tool's own ``parse_command`` reads them, so a
name a producer drops fails here and not at a reader (Nogat AGI-2.1). Kartograf and
Obserwator are no dependency of Hydrolog: where they are not installed their lines are
skipped, and an environment that has the whole release set checks them.
"""

import importlib
import re
from pathlib import Path

import pytest

from hydrolog._guide import GUIDE
from hydrolog.tool import TOOL

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ("kartograf", "meteorolog", "obserwator", "statystyk")
DOCUMENTS = ("README.md", "docs/USAGE.md", "docs/INTEGRATION.md")
_CALL = rf"(?:{'|'.join(TOOLS)}) [a-z][a-z0-9-]* [a-z][a-z0-9-]*"
_SPAN = re.compile(rf"`({_CALL}(?: [^`…]*)?)`")
_LINE = re.compile(rf"^({_CALL}(?: .*)?)$", re.MULTILINE)


def _catalog_texts() -> list[str]:
    texts = []
    for command in TOOL.commands():
        texts += [command.description, command.description_pl]
        texts += [*command.rules, *command.rules_pl]
        for option in command.options:
            texts += [option.description, option.description_pl]
    return texts


def _lines() -> dict[str, str]:
    """Return each line once, with the first place that shows it."""
    found: dict[str, str] = {}
    for flow in GUIDE.flows:
        for step in flow.steps:
            if step.external is not None:
                found.setdefault(step.external, "the guide")
        for text in (flow.intro, *(step.note for step in flow.steps)):
            for line in _SPAN.findall(text):
                found.setdefault(line, "the guide")
    for text in _catalog_texts():
        for line in _SPAN.findall(text):
            found.setdefault(line, "the catalog")
    for name in DOCUMENTS:
        text = (ROOT / name).read_text(encoding="utf-8").replace("\\\n", " ")
        for line in [*_SPAN.findall(text), *_LINE.findall(text)]:
            found.setdefault(line, name)
    return found


LINES = _lines()


def test_the_lines_are_found():
    assert {line.split()[0] for line in LINES} == set(TOOLS)


@pytest.mark.parametrize("line", LINES)
def test_the_tool_reads_the_line(line):
    tool = line.split()[0]
    producer = pytest.importorskip(tool, reason=f"{tool} is not installed")
    parse = getattr(producer, "parse_command", None)
    if parse is None:
        parse = importlib.import_module(f"{tool}.tool").TOOL.parse_command

    call = parse(line.replace(" ...", ""))

    assert call.command == " ".join(line.split()[1:3]), LINES[line]
