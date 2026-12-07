"""MCP server of Hydrolog: the command catalog for AI agents (extra ``hydrolog[mcp]``).

Szkarpawa serves Hydrolog's catalog (:data:`hydrolog.tool.TOOL`) over MCP
(:mod:`szkarpawa.mcp.server`): every catalog command is one tool named by its
``operation_id`` (``hydrolog_tc_kirpich``). :func:`main` is the console script
``hydrolog-mcp`` (``[--allow-dir DIR]... [--allow-writes] [--tools FAMILIES]``), the
same server as ``hydrolog mcp``. For tests and other transports,
``szkarpawa.mcp.server.create_server(TOOL, ...)`` gives the SDK ``Server``.

Examples
--------
Claude Code::

    claude mcp add hydrolog -- hydrolog-mcp --allow-dir ~/hydrolog-data

Other clients (``mcpServers``)::

    {"command": "hydrolog-mcp", "args": ["--allow-dir", "/path/to/hydrolog-data"]}
"""

from __future__ import annotations

from collections.abc import Sequence

import szkarpawa.mcp.server

from hydrolog.tool import TOOL

__all__ = ["main"]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the console script ``hydrolog-mcp``: serve MCP over stdio.

    Parameters
    ----------
    argv : sequence of str, optional
        The command line without the program name; ``sys.argv[1:]`` by default.

    Returns
    -------
    int
        ``0`` when the client closed the connection, ``2`` for an invalid command line
        or option value (a ``--lang`` too: the server output is always English),
        ``3`` for a missing allowed directory, ``6`` when the ``mcp`` extra is missing
        (the ``hydrolog-error/1`` document goes to stderr), ``130`` after Ctrl-C.
    """
    return szkarpawa.mcp.server.main(TOOL, argv)
