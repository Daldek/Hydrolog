"""Threads that run one writing command on one output at once, as MCP calls do.

The MCP server runs the calls in worker threads of one process, so two calls may write
the same file: the temporary name of ``report generate`` and ``soil hsg`` used to hold
only the process id, and the second call then failed with ``[Errno 2] No such file or
directory: '.<name>.<pid>.tmp'`` after the first one had renamed the shared file (the
reviewers saw 16 failures in 40 pairs of calls for the report and 10 in 30 for the
raster).
"""

import threading
from collections.abc import Callable, Mapping
from pathlib import Path

from hydrolog.exceptions import HydrologError
from hydrolog.tool import TOOL


def race(
    command: str,
    options_of: Callable[[Path], Mapping[str, object]],
    tmp_path: Path,
    *,
    workers: int = 4,
    rounds: int = 12,
) -> tuple[list[str], list[Path]]:
    """Errors of ``workers`` threads that run ``command`` on one output at once.

    Each round uses a new directory, so the calls of a round race for one target and
    the rounds do not influence each other.
    """
    errors: list[str] = []
    outputs: list[Path] = []
    for number in range(rounds):
        output = tmp_path / f"round{number}" / "output"
        outputs.append(output)
        start = threading.Barrier(workers, timeout=30)

        def call(target: Path = output, barrier: threading.Barrier = start) -> None:
            barrier.wait()
            try:
                TOOL.run_command(command, options_of(target))
            except HydrologError as exc:
                errors.append(f"{type(exc).__name__}: {exc}")

        threads = [threading.Thread(target=call) for _ in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
    return errors, outputs
