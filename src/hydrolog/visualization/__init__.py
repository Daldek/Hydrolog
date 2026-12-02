"""Visualization module for Hydrolog.

This module provides plotting functions for hydrological data visualization,
including hyetographs, hydrographs, unit hydrographs, and combined plots.

Requirements
------------
This module requires matplotlib and seaborn (optional dependencies).
Install with: pip install hydrolog[viz]

Examples
--------
>>> from hydrolog.visualization import plot_rainfall_runoff, setup_hydrolog_style
>>> setup_hydrolog_style()
>>> fig = plot_rainfall_runoff(hyetograph, hydrograph)
>>> fig.savefig('output.png')
"""

from typing import TYPE_CHECKING

from hydrolog._deprecation import renamed_attributes
from hydrolog.exceptions import MissingDependencyError

# Check for required dependencies
try:
    import matplotlib.pyplot as plt  # noqa: F401  # availability probe

    HAS_MATPLOTLIB = True
except ImportError:
    HAS_MATPLOTLIB = False

try:
    import seaborn as sns  # noqa: F401  # availability probe

    HAS_SEABORN = True
except ImportError:
    HAS_SEABORN = False


def _check_visualization_deps() -> None:
    """Raise ``MissingDependencyError`` if the ``viz`` extra is not installed."""
    if not HAS_MATPLOTLIB:
        raise MissingDependencyError(
            "The visualization module needs matplotlib",
            hint="Install the extra: pip install hydrolog[viz]",
        )


# Only import submodules if matplotlib is available
if HAS_MATPLOTLIB:
    from hydrolog.visualization.combined import plot_rainfall_runoff
    from hydrolog.visualization.hydrograph import (
        plot_hydrograph,
        plot_unit_hydrograph,
    )
    from hydrolog.visualization.hyetograph import (
        plot_hyetograph,
        plot_hyetograph_comparison,
    )
    from hydrolog.visualization.interpolation import (
        plot_stations_map,
    )
    from hydrolog.visualization.morphometry import (
        plot_elevation_histogram,
        plot_hypsometric_curve,
    )
    from hydrolog.visualization.network import (
        plot_bifurcation_ratios,
        plot_stream_order_stats,
    )
    from hydrolog.visualization.statistics import (
        plot_annual_hydrographs,
        plot_daily_characteristics,
        plot_flow_histogram,
        plot_frequency_comparison,
        plot_frequency_curve,
        plot_low_flow_sequences,
        plot_monthly_statistics,
        plot_non_exceedance_curve,
        plot_rating_curve,
        plot_water_level_frequency,
    )
    from hydrolog.visualization.styles import (
        COLORS,
        LABELS_PL,
        PALETTE,
        add_peak_annotation,
        add_stats_box,
        add_watermark,
        format_time_axis,
        get_color,
        get_label,
        setup_hydrolog_style,
    )
    from hydrolog.visualization.unit_hydrograph import (
        plot_uh_comparison,
    )
    from hydrolog.visualization.water_balance import (
        plot_cn_curve,
        plot_water_balance,
    )

    __all__ = [
        # Styles
        "setup_hydrolog_style",
        "COLORS",
        "LABELS_PL",
        "PALETTE",
        "get_color",
        "get_label",
        "add_watermark",
        "add_peak_annotation",
        "add_stats_box",
        "format_time_axis",
        # Hyetograph
        "plot_hyetograph",
        "plot_hyetograph_comparison",
        # Hydrograph
        "plot_hydrograph",
        "plot_unit_hydrograph",
        # Combined
        "plot_rainfall_runoff",
        # Unit Hydrograph comparison
        "plot_uh_comparison",
        # Water balance
        "plot_water_balance",
        "plot_cn_curve",
        # Morphometry
        "plot_hypsometric_curve",
        "plot_elevation_histogram",
        # Network
        "plot_stream_order_stats",
        "plot_bifurcation_ratios",
        # Interpolation
        "plot_stations_map",
        # Statistics & hydrometrics
        "plot_frequency_curve",
        "plot_frequency_comparison",
        "plot_non_exceedance_curve",
        "plot_daily_characteristics",
        "plot_monthly_statistics",
        "plot_annual_hydrographs",
        "plot_flow_histogram",
        "plot_low_flow_sequences",
        "plot_rating_curve",
        "plot_water_level_frequency",
    ]

    if not TYPE_CHECKING:
        # the old names of Hydrolog 0.11.0, with a warning (ADR-0077)
        __getattr__ = renamed_attributes(__name__, globals())
else:
    __all__ = []

    def __getattr__(name: str) -> None:
        """Raise helpful error when matplotlib is not installed."""
        _check_visualization_deps()
