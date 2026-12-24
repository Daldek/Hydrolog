"""Hydrological statistics of a discharge or stage series.

Provides:
- Characteristic values of the first and second degree (Polish system: NNQ–WWQ),
  from a daily series or IMGW-PIB's half-year characteristics
- Runoff volumes
- The flow regime (Pardé's coefficients, Dynowska's types, Walsh and Lawler's
  seasonality index of the monthly volumes)
- Baseflow (Lyne and Hollick's filter) and the recession constant
- Hydrological signatures of the CAMELS data sets: the slope of the duration curve,
  high- and low-flow days, the share of days without flow, the half-flow date
- Low-flow frequency analysis (Fisher-Tippett distribution of minima) and drought
  sequences

The general statistics of a series (frequency analysis of annual maxima and the
intervals of its quantiles, trend and homogeneity tests, harmonics and seasonality,
events beyond a threshold, duration curves, daily and monthly statistics) are
Statystyk's (``statystyk``, Nogat ECO-108), on which the low flows and the signatures
build; the meteorological statistics are Meteorolog's (``meteorolog``).
"""

from hydrolog.statistics.baseflow import (
    BaseflowSeparation,
    BaseflowYear,
    RecessionConstant,
    baseflow_index,
    baseflow_separation,
    lyne_hollick_filter,
    recession_constant,
    recession_ratio,
)
from hydrolog.statistics.characteristic import (
    CHARACTERISTIC_KEYS,
    CharacteristicValues,
    FirstDegreeValues,
    HalfYearExtremes,
    HalfYearLeftOut,
    HalfYearPart,
    HalfYearValues,
    PartialYearExtreme,
    PeriodValues,
    SecondDegreeValues,
    annual_extremes_from_half_years,
    calculate_characteristic_values,
    characteristic_labels,
    characteristic_values_from_half_years,
    first_degree_labels,
)
from hydrolog.statistics.low_flows import (
    LowFlowAnalysis,
    LowFlowAnalysisResult,
    LowFlowFrequencyResult,
    LowFlowSequence,
    fit_fisher_tippett_minima,
)
from hydrolog.statistics.regime import (
    FlowRegime,
    RegimeCriteria,
    RegimeType,
    dynowska_regime_type,
    flow_regime,
    seasonality_index,
)
from hydrolog.statistics.signatures import (
    FlowDays,
    fdc_slope,
    half_flow_date,
    high_flow_days,
    low_flow_days,
    zero_flow_fraction,
)
from hydrolog.statistics.volumes import (
    DAY_SECONDS,
    MonthVolume,
    RunoffVolumes,
    YearVolume,
    runoff_volumes,
)

__all__ = [
    # Characteristic values
    "CHARACTERISTIC_KEYS",
    "CharacteristicValues",
    "FirstDegreeValues",
    "HalfYearExtremes",
    "HalfYearLeftOut",
    "HalfYearPart",
    "HalfYearValues",
    "PartialYearExtreme",
    "PeriodValues",
    "SecondDegreeValues",
    "annual_extremes_from_half_years",
    "calculate_characteristic_values",
    "characteristic_labels",
    "characteristic_values_from_half_years",
    "first_degree_labels",
    # Runoff volumes
    "DAY_SECONDS",
    "MonthVolume",
    "RunoffVolumes",
    "YearVolume",
    "runoff_volumes",
    # Regime
    "FlowRegime",
    "RegimeCriteria",
    "RegimeType",
    "dynowska_regime_type",
    "flow_regime",
    "seasonality_index",
    # Baseflow
    "BaseflowSeparation",
    "BaseflowYear",
    "RecessionConstant",
    "baseflow_index",
    "baseflow_separation",
    "lyne_hollick_filter",
    "recession_constant",
    "recession_ratio",
    # Hydrological signatures
    "FlowDays",
    "fdc_slope",
    "half_flow_date",
    "high_flow_days",
    "low_flow_days",
    "zero_flow_fraction",
    # Low-flow
    "LowFlowAnalysis",
    "LowFlowFrequencyResult",
    "LowFlowSequence",
    "LowFlowAnalysisResult",
    "fit_fisher_tippett_minima",
]
