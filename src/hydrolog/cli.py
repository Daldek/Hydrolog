"""Command line of Hydrolog: ``hydrolog <group> <command> --option VALUE ...``.

Szkarpawa generates the command line from Hydrolog's catalog
(:data:`hydrolog.tool.TOOL`, :mod:`szkarpawa.cli`): every catalog command with its
help, ``--json``, ``--schema``, ``--check`` and ``--lang``, the MCP server (``hydrolog
mcp``) and the REST server (``hydrolog server``). :func:`main` is the console script
``hydrolog``; ``python -m hydrolog.cli`` runs it too.
"""

from __future__ import annotations

import sys
from collections.abc import Sequence

import szkarpawa.cli

from hydrolog.tool import TOOL

__all__ = ["main"]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the ``hydrolog`` command line.

    While it runs, ``SIGTERM`` is turned into the ``terminated`` error and the loggers
    of Hydrolog and Szkarpawa write to stderr; both are put back when it returns.

    Parameters
    ----------
    argv : sequence of str, optional
        Command-line words without the program name; defaults to ``sys.argv[1:]``.

    Returns
    -------
    int
        Exit status: ``0`` on success (also after ``--help``, ``--version`` and a closed
        output pipe), the ``exit_code`` of the error otherwise, ``130`` after Ctrl-C.
    """
    return szkarpawa.cli.main(TOOL, argv)


if __name__ == "__main__":
    sys.exit(main())
