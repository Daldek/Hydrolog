"""Report section generators.

Each module provides a function to generate a specific section
of the hydrological report in Markdown format.
"""

from typing import TYPE_CHECKING

from hydrolog._deprecation import renamed_attributes
from hydrolog.reports.sections.concentration import generate_tc_section
from hydrolog.reports.sections.convolution import generate_convolution_section
from hydrolog.reports.sections.hyetograph import generate_hyetograph_section
from hydrolog.reports.sections.scs_cn import generate_scs_cn_section
from hydrolog.reports.sections.unit_hydrograph import generate_uh_section
from hydrolog.reports.sections.water_balance import generate_water_balance_section
from hydrolog.reports.sections.watershed import generate_watershed_section

__all__ = [
    "generate_watershed_section",
    "generate_tc_section",
    "generate_hyetograph_section",
    "generate_scs_cn_section",
    "generate_uh_section",
    "generate_convolution_section",
    "generate_water_balance_section",
]

if not TYPE_CHECKING:
    # the old names of Hydrolog 0.11.0, with a warning (ADR-0077)
    __getattr__ = renamed_attributes(__name__, globals())
