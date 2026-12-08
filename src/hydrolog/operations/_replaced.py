"""The run of a command that another program's command replaces (Nogat ECO-108).

Hydrolog 0.14.0 keeps, for one minor version, the commands whose computations moved to
Statystyk (``stats flood-frequency``, ``stats daily``...) and Meteorolog (``meteo
spi``...): each keeps its declaration with ``replaced_by``, the replacing command as its
program's command line names it, and its operation calls :func:`run_replacement`, which
runs that command with the options of the call. Hydrolog 0.15.0 removes them.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from szkarpawa import OperationOutput, call_allowed_dirs, load_tool

__all__ = ["run_replacement"]


def run_replacement(replacement: str, options: Mapping[str, Any]) -> OperationOutput:
    """Run the command of another program that replaces a command of Hydrolog.

    The replacing command runs inside the operation of Hydrolog's command, with the
    ``allowed_dirs`` of its call (:func:`szkarpawa.call_allowed_dirs`). Its run nests
    in Hydrolog's: the providers' lines it collects and the versions of the formulas
    that give its result reach the envelope of Hydrolog's command, and its errors
    propagate unchanged.

    Parameters
    ----------
    replacement : str
        The replacing command, the ``replaced_by`` of Hydrolog's command
        (``"statystyk series frequency"``): its program's package declares the
        program's tool as ``<program>.tool:TOOL``.
    options : Mapping of str to object
        The normalized options of the call, which the replacing command declares alike.

    Returns
    -------
    OperationOutput
        The result and the notices of the replacing command.
    """
    program, _, command = replacement.partition(" ")
    tool = load_tool(f"{program}.tool:TOOL")
    nested = tool.run_command(command, options, allowed_dirs=call_allowed_dirs())
    return OperationOutput(nested.result, nested.notices)
