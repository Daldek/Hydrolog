"""The reference corpus of Hydrolog's commands (Nogat CMP-2.9).

``tests/reference/<group>/<verb>.json`` holds, for each command, the options of its
cases and the canonical result or error each gave when it was recorded: the catalog
examples (``example-<n>``) and cases that reach the command's other branches (every
value of its choice options, inline and file inputs, its errors). The files a case
reads are in ``tests/reference/<group>/<verb>/``, the working directory of its run
(:mod:`szkarpawa.testing.corpus`). :func:`test_reference_corpus` runs every case and
fails, naming the command, when a result changed while the command's
``computation_version`` stayed: a value that is not a float differs, or a float
differs by more than its case's bound times ``max(1, |a|, |b|)``.

The bound is 1e-12, and 1e-6 for a case whose code path runs an iterative optimizer
of SciPy: its record carries ``"iterative": "<the optimizer and what it solves>"``,
set by the author of the case and reviewed with it (Szkarpawa 0.3). Flag a case only
when its own run enters the optimizer; a case of the same command that takes a closed
form stays unflagged. A flagged case writes no file: the bytes of a file, its
``sha256`` and ``size_bytes``, would carry the optimizer's last digits, so the writing
of each command is covered by a case without an optimizer.

The cases run as they were recorded (:func:`recorded_conditions`, and :mod:`tests` for
the first):

* on x86-64, OpenBLAS runs its Haswell kernels on one thread, whatever the processor;
* ``precip pmaxtp``, the only command that uses the network, gets the PMAXTP answer
  recorded in ``tests/fixtures`` (:func:`tests.conftest.recorded_fetch`);
* the header of ``report generate``, which names the day and the version of Hydrolog,
  says :data:`REPORT_DATE` and :data:`REPORT_VERSION`.

``gui serve`` has no corpus (:data:`EXCLUDED`): serving blocks until it is stopped, and
its plan (``check``) says whether the port is free on the machine that runs it.

The check runs on Linux only (:data:`RECORDING_PLATFORM`), where the corpus is recorded
(the priority platform, Nogat ECO-097): elsewhere values that are not floats differ
without any change of a computation, the separators of the paths and the bytes of the
written files (their ``sha256`` and ``size_bytes``), which other builds of GDAL, zlib
and the mathematical library change.

Record a new command, the cases of a raised ``computation_version``, or a dependency
update whose results all pass the check, with::

    uv run python -m tests.contract.test_reference_corpus ["<group> <verb>" ...]

(every command when none is named), which records under the same conditions and keeps
the names, options and ``iterative`` flags of the recorded cases; a new command starts
from its catalog examples. To add a case, append ``{"name": ..., "options": {...},
"canonical": {}, "sha256": ""}`` (and its ``iterative``) to the command's file, its
files under ``<group>/<verb>/``, and record the command.
"""

from __future__ import annotations

import contextlib
import datetime
import sys
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Final

import pytest
from szkarpawa.testing import corpus

import hydrolog
from hydrolog.reports import generator
from hydrolog.tool import TOOL
from tests.conftest import recorded_fetch

REFERENCE: Final = Path(__file__).parents[1] / "reference"
"""The corpus: ``tests/reference``."""
EXCLUDED: Final = (*corpus.DEFAULT_EXCLUDED, "gui serve")
"""The commands without a corpus: the framework's and ``gui serve``."""
REPORT_DATE: Final = datetime.date(2026, 12, 7)
"""The day the header of ``report generate`` names in the corpus."""
REPORT_VERSION: Final = "0.13.0"
"""The version of Hydrolog the header of ``report generate`` names in the corpus."""
RECORDING_PLATFORM: Final = "linux"
"""The ``sys.platform`` the corpus is recorded and checked on."""


class _ReportDate(datetime.date):
    """``datetime.date`` whose ``today`` is :data:`REPORT_DATE`."""

    @classmethod
    def today(cls) -> _ReportDate:
        return cls(REPORT_DATE.year, REPORT_DATE.month, REPORT_DATE.day)


@contextlib.contextmanager
def recorded_conditions() -> Iterator[None]:
    """Answer PMAXTP from the recording and fix the header of the report."""
    import obserwator

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(obserwator, "fetch_pmaxtp", recorded_fetch())
        patch.setattr(generator, "date", _ReportDate)
        patch.setattr(hydrolog, "__version__", REPORT_VERSION)
        yield


@pytest.mark.skipif(
    sys.platform != RECORDING_PLATFORM,
    reason=(
        "the corpus is recorded and checked on Linux (Nogat ECO-097): elsewhere path "
        "separators and the bytes of written files (other GDAL, zlib and libm builds) "
        "differ, which are no change of a computation"
    ),
)
def test_reference_corpus() -> None:
    with recorded_conditions():
        corpus.assert_corpus(TOOL, REFERENCE, exclude=EXCLUDED, include_network=True)


def record(commands: Sequence[str] = ()) -> list[Path]:
    """Record the cases of ``commands`` (every command when empty) as the test runs.

    Parameters
    ----------
    commands : sequence of str, optional
        Catalog names, e.g. ``"tc kirpich"``.

    Returns
    -------
    list of pathlib.Path
        The corpus files written.

    Raises
    ------
    RuntimeError
        Outside Linux, where the corpus is checked.
    """
    if sys.platform != RECORDING_PLATFORM:
        raise RuntimeError("Record the corpus on Linux, where the gate checks it")
    with recorded_conditions():
        return corpus.record(
            TOOL,
            REFERENCE,
            commands=list(commands) or None,
            exclude=EXCLUDED,
            include_network=True,
        )


if __name__ == "__main__":
    for written in record(sys.argv[1:]):
        print(written)
