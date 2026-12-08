"""Hydrolog's declaration as a tool of Szkarpawa: :data:`TOOL` (Nogat ECO-106).

Szkarpawa, the framework of the Nogat computation tools, turns this declaration into
every interface of Hydrolog (AGI-1.1): the Python functions of :mod:`hydrolog`
(AGI-2.1), the command line ``hydrolog``, the MCP server ``hydrolog mcp``, the REST
server ``hydrolog server`` (``nogat-server/1``, ``nogat-job/1``) and the agent guides
(``commands guide``). Hydrolog declares its catalog (:mod:`hydrolog.catalog.groups`,
with the framework's groups ``config`` and ``commands`` in their places), its notices
(:data:`hydrolog.catalog.NOTICES`), its typical ranges, its formula modules, its
providers' lines, its texts, its guides (:mod:`hydrolog._guide`) and its own layouts
on the command line (:mod:`hydrolog._render`); it keeps its own prefix in every name it
publishes (``hydrolog-result/1``, ``hydrolog_`` MCP tools, ``HYDROLOG_*`` variables).
"""

from __future__ import annotations

from typing import Final

from szkarpawa import Tool

from hydrolog import __version__
from hydrolog._attribution import Attribution
from hydrolog._guide import GUIDE
from hydrolog._ranges import TYPICAL_RANGES
from hydrolog._render import RENDERERS, result_view
from hydrolog.catalog.groups import GROUP_MODULES
from hydrolog.catalog.notices import NOTICES

__all__ = ["ADMIN_API_KEY", "ADMIN_API_KEY_FILE", "TOOL"]

ADMIN_API_KEY: Final = "HYDROLOG_ADMIN_API_KEY"
"""The variable of the key of the GUI's admin panel (Nogat DEV-15.13)."""
ADMIN_API_KEY_FILE: Final = "HYDROLOG_ADMIN_API_KEY_FILE"
"""The variable that names a file holding that key (a service's secret file)."""

_PROVENANCE: Final = (
    "Input data come from files you are given, usually produced by Kartograf "
    "(terrain, land cover, soil rasters) or Obserwator (IMGW series and stations). "
    "A result with data of IMGW-PIB or ČHMÚ has `attribution` and `terms_notice`: "
    "show those lines verbatim with the result, and give them as `attribution` to "
    "the next command that takes its values (e.g. a PMAXTP depth as `total_mm`)."
)
"""What only Hydrolog can say in the MCP instructions: where its inputs come from."""

FORMULA_MODULES: Final[tuple[str, ...]] = (
    "hydrolog.precipitation.hyetograph",
    "hydrolog.precipitation.interpolation",
    "hydrolog.runoff.scs_cn",
    "hydrolog.runoff.cn_lookup",
    "hydrolog.time.concentration",
    "hydrolog.morphometry.profile",
    "hydrolog.runoff.nash_iuh",
    "hydrolog.runoff.unit_hydrograph",
    "hydrolog.runoff.snyder_uh",
    "hydrolog.runoff.clark_iuh",
    "hydrolog.runoff.convolution",
    "hydrolog.routing.hydrograph",
    "hydrolog.routing.reach",
    "hydrolog.routing.formulas.muskingum",
    "hydrolog.routing.muskingum",
    "hydrolog.routing.formulas.cascade",
    "hydrolog.routing.cascade",
    "hydrolog.routing.formulas.lag",
    "hydrolog.routing.formulas.manning",
    "hydrolog.routing.formulas.cunge",
    "hydrolog.routing.cunge",
    "hydrolog.routing.formulas.level_pool",
    "hydrolog.routing.level_pool",
    "hydrolog.routing.network",
    "hydrolog.morphometry.geometric",
    "hydrolog.morphometry.terrain",
    "hydrolog.morphometry.hypsometry",
    "hydrolog.network.stream_order",
    "hydrolog.soil.texture",
    "hydrolog.soil.hsg",
    "hydrolog.statistics.meteo_spi",
    "hydrolog.statistics.meteo_temperature",
    "hydrolog.statistics.meteo_spells",
    "hydrolog.statistics.meteo_precipitation",
    "hydrolog.statistics.meteo_hydrothermal",
    "hydrolog.statistics.meteo_snow",
    "hydrolog.statistics._climate",
    "hydrolog.statistics.frequency",
    "hydrolog.statistics.intervals",
    "hydrolog.statistics._types",
    "hydrolog.statistics.low_flows",
    "hydrolog.statistics.stationarity",
    "hydrolog.statistics.homogeneity",
    "hydrolog.statistics.duration",
    "hydrolog.statistics.events",
    "hydrolog.statistics.volumes",
    "hydrolog.statistics.baseflow",
    "hydrolog.statistics.signatures",
    "hydrolog.statistics.regime",
    "hydrolog.statistics.seasonality",
    "hydrolog.statistics.harmonics",
    "hydrolog.statistics.characteristic",
    "hydrolog.statistics._hydrological_year",
    "hydrolog.hydrometrics.rating_curve",
)
"""The modules whose ``SPECS`` (and ``TIER_B``) declare Hydrolog's formulas, in the
order of ``docs/FORMULAS.md``."""


TOOL: Final = Tool(
    name="hydrolog",
    title="Hydrolog",
    version=__version__,
    package="hydrolog",
    ref="hydrolog.tool:TOOL",
    summary=(
        "Hydrological calculations (time of concentration, SCS-CN, unit hydrographs "
        "and runoff hydrographs, flow statistics, HSG)."
    ),
    summary_pl=(
        "Obliczenia hydrologiczne (czas koncentracji, SCS-CN, hydrogramy jednostkowe "
        "i odpływu, statystyki przepływów, HSG)."
    ),
    groups=GROUP_MODULES,
    notices=NOTICES,
    ranges=TYPICAL_RANGES,
    formula_modules=FORMULA_MODULES,
    attribution=Attribution.from_lines,
    served_lines=Attribution.of("pmaxtp"),
    credentials=(ADMIN_API_KEY, ADMIN_API_KEY_FILE),
    guide=GUIDE,
    renderers=RENDERERS,
    interval_estimates=("quantiles", "annual_median_values"),
    result_view=result_view,
    mcp_instructions=_PROVENANCE,
    batch_refused=("gui serve",),
    # The aliases of the commands Statystyk and Meteorolog replace (Nogat ECO-108).
    removed_in="0.15.0",
)
"""Hydrolog as a tool of Szkarpawa."""
