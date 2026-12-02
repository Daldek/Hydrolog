"""Report generation module for Hydrolog.

This module provides comprehensive hydrological calculation reports
in Markdown format with LaTeX formulas, tables, and Polish text.

Example
-------
>>> from hydrolog.reports import HydrologyReportGenerator
>>> from hydrolog.runoff import HydrographGenerator
>>> from hydrolog.precipitation import BetaHyetograph
>>>
>>> # Generate hydrograph
>>> hyetograph = BetaHyetograph(alpha=2, beta=5)
>>> precip = hyetograph.generate(total_mm=50, duration_min=120, timestep_min=10)
>>> generator = HydrographGenerator(area_km2=45, cn=72, tc_min=90)
>>> result = generator.generate(precip)
>>>
>>> # Generate report
>>> report = HydrologyReportGenerator()
>>> report.generate(
...     result=result,
...     hyetograph=precip,
...     watershed_name="Zlewnia Testowa",
...     output_path="raport.md"
... )
"""

from hydrolog.reports.formatters import FormulaRenderer, TableGenerator
from hydrolog.reports.generator import HydrologyReportGenerator, ReportConfig

__all__ = [
    "HydrologyReportGenerator",
    "ReportConfig",
    "FormulaRenderer",
    "TableGenerator",
]
