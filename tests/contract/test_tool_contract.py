"""Szkarpawa's contract suite on Hydrolog (AGI-7.1, AGI-7.3, AGI-7.5).

The suite runs Hydrolog's command line, MCP server and OpenAPI document on every
command of the catalog, imports every public name (``hydrolog`` and
``hydrolog.testing``) and type-checks the consumer below, a program that computes with
the library, under ``mypy --strict``.
"""

from __future__ import annotations

from szkarpawa.testing.contract import ToolContract

from hydrolog.tool import TOOL


class TestHydrolog(ToolContract):
    tool = TOOL
    consumer = """
import hydrolog
from hydrolog import AMC, SCSCN, BlockHyetograph, HydrographGenerator, testing

rain = BlockHyetograph().generate(total_mm=30.0, duration_min=60.0, timestep_min=10.0)
result = HydrographGenerator(area_km2=10.0, cn=80, tc_min=60.0).generate(rain)
peak: float = result.peak_discharge_m3_per_s
effective: float = (
    SCSCN(80).effective_precipitation(30.0, amc=AMC.III).total_effective_mm
)
cn: int = hydrolog.get_cn(
    "B", hydrolog.LandCover.FOREST, hydrolog.HydrologicCondition.GOOD
)
version: int = hydrolog.scs_cn.RUNOFF.formula_version
network = hydrolog.read_network(testing.example_network_document())
nash = hydrolog.uh_nash(n=3.0, k_min=20.0, area_km2=10.0, timestep_min=10.0)
"""
