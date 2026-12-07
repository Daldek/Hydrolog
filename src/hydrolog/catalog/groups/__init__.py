"""The command groups of Hydrolog's catalog, in presentation order.

A *group* is a module of this package that exports ``COMMANDS``, a tuple of
:class:`~szkarpawa.Command` whose names share the first word (the group: ``tc kirpich``
and ``tc nrcs`` belong to ``tc``). :data:`GROUP_MODULES` names them, with the
framework's groups ``config`` (``config show``) and ``commands`` (``commands
list|schema|guide|batch``) of Szkarpawa in their places; they are the ``groups`` of
Hydrolog's :class:`~szkarpawa.Tool` (:mod:`hydrolog.tool`), and their order is the
order of groups in ``hydrolog --help``, in the agent guide and in the catalog
(commands inside a group are sorted by name). Modules are imported when the catalog is
first read.

To add a group: create ``src/hydrolog/catalog/groups/<module>.py`` with ``COMMANDS`` and
add its module to :data:`GROUP_MODULES` (design order: ``tc``, ``cn``, ``scs``,
``precip``, ``uh``, ``hydrograph``, ``route``, ``morphometry``, ``network``,
``stats``, ``hydrometrics``, ``meteo``, ``soil``, ``report``, ``view``, ``config``,
``gui``, then the group ``commands`` last).
"""

from __future__ import annotations

from typing import Final

from szkarpawa.tool import CONFIG_GROUP, META_GROUP

__all__ = ["GROUP_MODULES"]

GROUP_MODULES: Final[tuple[str, ...]] = (
    *(
        f"{__name__}.{name}"
        for name in (
            "tc",
            "cn",
            "scs",
            "precip",
            "uh",
            "hydrograph",
            "route",
            "morphometry",
            "network",
            "stats",
            "hydrometrics",
            "meteo",
            "soil",
            "report",
            "view",
        )
    ),
    CONFIG_GROUP,
    f"{__name__}.gui",
    META_GROUP,
)
"""Import names of the group modules of the catalog, in presentation order."""
