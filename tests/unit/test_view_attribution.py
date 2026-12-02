"""``view attribution``: the providers' lines that a client shows without a run.

The view says what a run writes: the lines it gives for a provider are those that a
product of that provider's data carries, and a retired line maps to what a run reads it
as. The command line shows each line whole, and a retired line that goes as dropped.
"""

import pytest

from hydrolog._attribution import (
    CHMU_SOURCE,
    IMGW_SOURCE,
    PMAXTP_SOURCE,
    PROVIDERS,
    SOILGRIDS_SOURCE,
)
from hydrolog.catalog import run_command
from hydrolog.cli.main import main

RETIRED_HYDRO = "Dane pochodzą z serwisu hydrologicznego IMGW-PIB https://hydro.imgw.pl"
"""H, the retired line of hydro.imgw.pl: it names its provider, ``imgw_hydro``."""
A_LINE_OF = {
    "imgw": IMGW_SOURCE,
    "imgw_hydro": RETIRED_HYDRO,
    "pmaxtp": PMAXTP_SOURCE,
    "chmu": CHMU_SOURCE,
    "soilgrids": SOILGRIDS_SOURCE,
}
"""One line of each provider, as an input of a run would carry it."""


def _view() -> dict:
    envelope = run_command("view attribution").to_dict()
    assert envelope["status"] == "ok"
    return envelope["result"]


def _lines_of_a_run(lines: list[str]) -> dict[str, list[str]]:
    """The providers' lines of a run whose input carries ``lines``."""
    envelope = run_command(
        "precip hyetograph",
        {
            "hyetograph_type": "block",
            "total_mm": 30,
            "duration_min": 60,
            "attribution": lines,
        },
    ).to_dict()
    return {
        "attribution": envelope.get("attribution", []),
        "terms_notice": envelope.get("terms_notice", []),
    }


def test_every_provider_is_given_in_the_order_of_the_lines():
    assert list(_view()["providers"]) == list(PROVIDERS)


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_providers_lines_are_those_a_run_with_its_data_writes(provider):
    given = _view()["providers"][provider]

    assert given == _lines_of_a_run([A_LINE_OF[provider]])
    assert given["attribution"]


def test_a_retired_line_maps_to_what_a_run_reads_it_as():
    retired = _view()["retired_lines"]

    assert retired
    for line, current in retired.items():
        written = _lines_of_a_run([line])
        shown = written["attribution"] + written["terms_notice"]
        assert line not in shown, line
        if current is not None:
            assert current in written["terms_notice"], line


def test_the_command_line_shows_each_line_whole_and_a_dropped_one_as_dropped(capsys):
    code = main(["view", "attribution", "--lang", "en"])

    out = capsys.readouterr()
    assert (code, out.err) == (0, "")
    lines = out.out.splitlines()
    view = _view()
    for provider, given in view["providers"].items():
        start = lines.index(f"  {provider}:")
        shown = given["attribution"] + given["terms_notice"]
        assert lines[start + 1 : start + 1 + len(shown)] == [
            f"    {line}" for line in shown
        ]
    start = lines.index("Retired lines:")
    expected = []
    for line, current in view["retired_lines"].items():
        replaced = "    dropped" if current is None else f"    now: {current}"
        expected += [f"  {line}", replaced]
    assert lines[start + 1 :] == expected
    assert "n/a" not in out.out
