"""Hydrolog's command catalog: the single source of truth for every interface.

The catalog declares each command once (:class:`szkarpawa.Command`,
:class:`szkarpawa.Option`) in the group modules of :mod:`hydrolog.catalog.groups`; the
framework Hydrolog is built on, Szkarpawa (Nogat ECO-106), turns that declaration,
Hydrolog's :class:`~szkarpawa.Tool` (:data:`hydrolog.tool.TOOL`), into the Python
functions of :mod:`hydrolog`, the CLI, the MCP server, the REST server and the agent
guides.

Public API
----------
* :data:`NOTICES` -- the registry of every notice code Hydrolog emits
  (:class:`~szkarpawa.NoticeSpec`: level, English template, ``details`` keys), the
  framework's codes and Hydrolog's own, and :func:`notice`, which builds a notice from
  it (:mod:`~hydrolog.catalog.notices`).

Submodules: :mod:`~hydrolog.catalog.notices` (notice codes),
:mod:`~hydrolog.catalog.inputs` (series, watershed, stations from inline JSON or
files) and :mod:`~hydrolog.catalog.groups` (one module per command group).

How to add a command
--------------------
1. **Operation.** Add a public, documented (NumPy docstring), fully type-hinted,
   keyword-only function to the module of its group,
   ``src/hydrolog/operations/<group>.py`` (``operations`` is a package with one
   module per group; a new group gets a new module), and re-export it in
   ``src/hydrolog/operations/__init__.py`` (``import`` and ``__all__``), where
   ``function="hydrolog.operations.<name>"`` resolves.
   Its parameters are named exactly like the options, take JSON-friendly values
   (numbers, strings, lists, paths as ``str``) and have a Python default wherever the
   option has no ``required=True``. It composes existing classes (no new
   hydrology) and returns a ``JsonResultMixin`` result, or an
   :class:`~szkarpawa.OperationOutput` when it has notices (for the library's
   ``UserWarning`` use :func:`~szkarpawa.capture_warnings`) or writes files. Load
   series, stations and watershed parameters with :mod:`hydrolog.catalog.inputs`;
   raise the errors of :mod:`hydrolog.exceptions` (``InvalidParameterError``,
   ``InputDataError``, ``CalculationError``, ``OutputError``...).
2. **Declaration.** Create ``src/hydrolog/catalog/groups/<group>.py`` (or extend the
   module of an existing group) exporting ``COMMANDS``, a tuple of
   :class:`~szkarpawa.Command`::

       COMMANDS = (
           Command(
               name="tc kirpich",
               operation_id="hydrolog_tc_kirpich",
               summary="...",               # English, <= 100 characters
               summary_pl="...",            # its Polish translation
               description="...",           # English: method, literature, limits
               description_pl="...",
               function="hydrolog.operations.tc_kirpich",
               options=(
                   Option("length_km", "number", "Channel length [km]",
                          "Długość cieku [km]", required=True,
                          exclusive_minimum=0, unit="km"),
               ),
               examples=({"length_km": 8.2, "slope_m_per_m": 0.023},),
               computation_version=1,
           ),
       )

   Declarations are checked when the module is imported (unique names, choices only
   for ``choice``, ``operation_id`` = snake_case of ``name``, function path
   format...). ``computation_version`` starts at 1 and is raised whenever the
   command's result or error for the same input and options can change (Nogat
   CMP-2.9).
3. **Registration.** Add the module to ``GROUP_MODULES`` in
   ``src/hydrolog/catalog/groups/__init__.py`` (its position is the group order in the
   CLI help and the agent guide; the framework's group ``commands`` stays last).
4. **Tests.** Every command needs at least one ``examples`` entry; the catalog tests
   run each example and check that every option is a parameter of the operation.
   Record its reference corpus (``tests/reference/``, Nogat CMP-2.9) with
   ``uv run python -m tests.contract.test_reference_corpus "<group> <verb>"`` (it
   records with the recorded PMAXTP answer and a fixed report date).
"""

from hydrolog.catalog.notices import NOTICES, notice

__all__ = ["NOTICES", "notice"]
