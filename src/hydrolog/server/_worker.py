"""A warm worker process of ``hydrolog server``: catalog commands over a pipe (plan D6).

:class:`hydrolog.server._runner.Runner` starts ``python -m hydrolog.server._worker``
with ``OPENBLAS_NUM_THREADS``, ``OMP_NUM_THREADS`` and ``MKL_NUM_THREADS`` at 1. The
worker caps its address space at :data:`MEMORY_LIMIT_BYTES` (POSIX), imports NumPy,
SciPy and :mod:`hydrolog.operations` once, writes the line ``{"ready": true, "pid":
...}`` and then answers each request line with one response line (UTF-8 JSON):

* request ``{"command": "tc kirpich", "options": {...}, "root": "<directory>",
  "check": false}`` -- :func:`~hydrolog.catalog.run_command` (or
  :func:`~hydrolog.catalog.check_command`) with ``allowed_dirs=[root]``;
* response ``{"document": {...}, "error": false}`` with the ``hydrolog-result/1``
  envelope, or ``"error": true`` with the ``hydrolog-error/1`` document (Polish
  ``title``); every path inside ``root`` is relative to it in both
  (:func:`relative_paths`), so no path of the server reaches a client;
* before the response, a run that reports its progress (``commands batch``,
  :mod:`hydrolog._progress`) writes lines ``{"progress": {"done": 3, "total": 40}}``.

The protocol uses the process's original standard output; anything a library prints
goes to standard error instead. The worker ends at the end of its input; Ctrl+C in
the terminal is the server's, not the worker's.
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import sys
from collections.abc import Callable, Mapping
from typing import Any, BinaryIO, Final

MEMORY_LIMIT_BYTES: Final = 2 << 30
"""Address space of a worker on POSIX [B] (``RLIMIT_AS``, 2 GiB)."""


def relative_paths(value: Any, directory: str) -> Any:
    """Rewrite the paths inside ``directory`` relative to it.

    Parameters
    ----------
    value : object
        A JSON-compatible document (an envelope, an error document).
    directory : str
        The directory, absolute and resolved.

    Returns
    -------
    object
        A copy in which a text that is a path inside ``directory`` becomes relative
        with ``/`` (``in/x.csv``), the directory itself becomes ``.``, and paths
        inside longer texts (messages) lose the directory, so no server path reaches
        a client.
    """
    base = directory.rstrip(os.sep)
    prefix = base + os.sep

    def rewrite(item: Any) -> Any:
        if isinstance(item, str):
            if base not in item:
                return item
            if item == base:
                return "."
            if item.startswith(prefix):
                return item[len(prefix) :].replace(os.sep, "/").replace(base, ".")
            return item.replace(prefix, "").replace(base, ".")
        if isinstance(item, dict):
            return {key: rewrite(child) for key, child in item.items()}
        if isinstance(item, list):
            return [rewrite(child) for child in item]
        return item

    return rewrite(value)


def handle(
    request: Mapping[str, Any],
    progress: Callable[[int, int | None], None] | None = None,
) -> dict[str, Any]:
    """Run one request of the protocol.

    Parameters
    ----------
    request : Mapping
        ``command``, ``options``, ``root`` (the one allowed directory) and ``check``.
    progress : callable, optional
        Receives the progress the run reports (:mod:`hydrolog._progress`).

    Returns
    -------
    dict
        ``{"document": <envelope or error document>, "error": <bool>}``, with the
        paths inside ``root`` relative to it.
    """
    from hydrolog._progress import reporting
    from hydrolog.catalog import check_command, run_command
    from hydrolog.exceptions import error_document

    command = str(request["command"])
    root = str(request["root"])
    run = check_command if request.get("check") else run_command
    context = reporting(progress) if progress is not None else contextlib.nullcontext()
    try:
        with context:
            envelope = run(command, request["options"], allowed_dirs=[root]).to_dict()
    except Exception as exc:  # every failure of a run is an error document
        document = error_document(exc, command, "pl")
        return {"document": relative_paths(document, root), "error": True}
    return {"document": relative_paths(envelope, root), "error": False}


def _send(stream: BinaryIO, message: Mapping[str, Any]) -> None:
    text = json.dumps(message, ensure_ascii=False, allow_nan=False)
    stream.write(text.encode("utf-8") + b"\n")
    stream.flush()


def _limit_memory() -> None:
    """Cap the address space at :data:`MEMORY_LIMIT_BYTES` (POSIX only)."""
    if sys.platform == "win32":
        return
    import resource

    _, hard = resource.getrlimit(resource.RLIMIT_AS)
    limit = MEMORY_LIMIT_BYTES
    if hard != resource.RLIM_INFINITY:
        limit = min(limit, hard)
    # macOS refuses some values: there the cap is best effort.
    with contextlib.suppress(ValueError, OSError):
        resource.setrlimit(resource.RLIMIT_AS, (limit, hard))


def main() -> None:
    """Serve requests from standard input until it ends."""
    protocol = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    _limit_memory()
    import numpy  # noqa: F401 -- warm: imported once, before the first run
    import scipy  # noqa: F401

    import hydrolog.operations  # noqa: F401

    def progress(done: int, total: int | None) -> None:
        _send(protocol, {"progress": {"done": done, "total": total}})

    _send(protocol, {"ready": True, "pid": os.getpid()})
    for line in sys.stdin.buffer:
        _send(protocol, handle(json.loads(line), progress))


if __name__ == "__main__":
    main()
