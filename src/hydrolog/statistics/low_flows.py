"""Low-flow frequency analysis and drought sequence detection.

Implements the Fisher-Tippett distribution of *smallest* values (the generalized
extreme value distribution for minima; Gumbel minimum and the three-parameter
Weibull distribution are its special cases) fitted to annual minimum series,
empirical plotting positions for low-flow frequency, and vectorised detection of
drought sequences based on threshold exceedance.

The annual minima are those of the Polish hydrological years (1 November - 31 October)
of the daily series with enough days with a value, by default 300 (ADR-0087); the other
years are left out with a warning. The return periods of low flows are non-exceedance
return periods (a flow equalled or undercut once in *T* years): the fitted quantiles
(:class:`LowFlowFrequencyResult`) and the empirical plotting positions
(:class:`statystyk.LowFlowEmpiricalFrequency`) follow the same convention.

The general statistics the analysis builds on are Statystyk's (Nogat ECO-108): the
maximum-likelihood fit of the GEV (:func:`statystyk.fit_maximum_likelihood`), the
plotting positions (:func:`statystyk.compute_non_exceedance_positions`), the delta
interval of the quantiles (:func:`statystyk.quantile_interval_delta`) and the runs of
days below a threshold (:func:`statystyk.threshold_runs`). The Fisher-Tippett
distribution of minima (:data:`SPECS`) and the low-flow sequences with their deficit
volumes (:data:`TIER_B`) are Hydrolog's formulas.

References
----------
Fisher, R. A. & Tippett, L. H. C. (1928): Limiting forms of the frequency
    distribution of the largest or smallest member of a sample. Proc. Cambridge
    Philos. Soc. 24(2), 180-190.
Gumbel, E. J. (1958): Statistics of Extremes. Columbia University Press.
Coles, S. (2001): An Introduction to Statistical Modeling of Extreme Values.
    Springer, ch. 3 (minima are modelled as maxima of the negated series).
Stedinger, J. R., Vogel, R. M. & Foufoula-Georgiou, E. (1993): Frequency analysis
    of extreme events. In: Maidment, D. R. (Ed.), Handbook of Hydrology, ch. 18.
WMO No. 1029 (2009): Manual on Low-flow Estimation and Prediction.
Tallaksen & van Lanen (Eds., 2004): Hydrological Drought — Processes and
    Estimation Methods for Streamflow and Groundwater. Elsevier.
"""

from __future__ import annotations

import math
import warnings
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Final, NamedTuple

import numpy as np
from numpy.typing import NDArray
from scipy.stats import genextreme, kstest
from statystyk import (
    MIN_YEAR_DAYS,
    AnnualExtremes,
    ConfidenceInterval,
    EmpiricalFrequency,
    FittedParameters,
    LowFlowEmpiricalFrequency,
    annual_extremes,
    compute_non_exceedance_positions,
    compute_plotting_positions,
    confidence_levels,
    fit_maximum_likelihood,
    gev_quantiles,
    interval_entries,
    intervals_not_computed,
    quantile_interval_delta,
    threshold_runs,
)
from szkarpawa import JsonResultMixin, checked_inputs, checked_outputs
from szkarpawa.nogat_formulas import (
    UNITS,
    Constant,
    Constraint,
    FormulaSpec,
    Limit,
    Oracle,
    Output,
    Properties,
    Range,
    Scaling,
    Source,
    TierBSpec,
    Tolerance,
    Values,
    Variable,
    assert_within,
)

from hydrolog._warnings import (
    IncompleteYears,
    IntervalNotComputed,
    NegativeQuantiles,
    SmallSample,
)
from hydrolog.exceptions import CalculationError, InvalidParameterError
from hydrolog.statistics._hydrological_year import (
    on_daily_calendar,
)

_DEFAULT_RETURN_PERIODS = np.array([2.0, 5.0, 10.0, 20.0, 50.0, 100.0, 500.0, 1000.0])
_MIN_RELIABLE_YEARS = 10  # below it the estimates may be unreliable

# --- sources and ranges of the specs ------------------------------------------------

_SMITH_1985: Final = (
    "Smith, R.L. (1985). Maximum likelihood estimation in a class of nonregular "
    "cases. Biometrika 72(1), 67-90"
)
_WMO_1029: Final = (
    "WMO (2008). Manual on Low-flow Estimation and Prediction, Operational Hydrology "
    "Report No. 50, WMO-No. 1029"
)
_WMO_1029_URL: Final = "https://library.wmo.int/idurl/4/32176"
_ANY_VALUE: Final = Range(
    test_low=-1.0e6,
    test_high=1.0e6,
    test_reason=(
        "the formulas are homogeneous in the unit of the sample (their scalings), so "
        "any bound tests their arithmetic: a million m3/s exceeds the discharge of "
        "every river, and a stage may lie below its gauge's zero, so the same bound "
        "holds below 0"
    ),
)
"""Any finite value: an annual minimum of a discharge or of a stage."""
_MINIMA: Final = Range(
    low=0.0,
    high=78.0,
    source=Source(
        citation=_WMO_1029,
        locator="table 7.1, p. 64: the AM(7) annual minima of stations 223204 and "
        "223207, 0 to 78 in the unit of the table",
        url=_WMO_1029_URL,
    ),
)
"""The annual minima of the worked examples of WMO-No. 1029."""


# ---------------------------------------------------------------------------
# Result dataclasses
# ---------------------------------------------------------------------------


@dataclass
class LowFlowFrequencyResult(JsonResultMixin):
    """Result of fitting the Fisher-Tippett distribution of smallest values.

    The fitted distribution function of the annual minima *x* is::

        F(x) = 1 - exp(-(1 + shape * (x - loc) / scale) ** (1 / shape))

    where ``1 + shape * (x - loc) / scale > 0``. For ``shape -> 0`` it becomes
    the Gumbel minimum ``F(x) = 1 - exp(-exp((x - loc) / scale))``; for
    ``shape > 0`` the minima have the lower bound ``loc - scale / shape`` (the
    three-parameter Weibull distribution with shape ``1 / shape``). The
    quantile with non-exceedance probability *p* is
    ``loc + scale / shape * ((-ln(1 - p)) ** shape - 1)``.

    Attributes
    ----------
    distribution_name : str
        Always ``"fisher_tippett"``.
    parameters : dict[str, float]
        Fitted distribution parameters: ``shape`` (the ``c`` of
        :data:`scipy.stats.genextreme`, i.e. minus the shape ``xi`` of the usual
        GEV notation), ``loc`` and ``scale`` (in the unit of the flows).
    return_periods : NDArray[np.float64]
        Return periods *T* (years) — in low-flow context these are
        *non-exceedance* return periods (drought recurrence intervals).
    quantiles : NDArray[np.float64]
        Quantile estimates (minimum flow level) for each return period; NaN (null in
        JSON) where the fitted distribution would give a negative discharge.
    non_exceedance_probabilities : NDArray[np.float64]
        Non-exceedance probability 1/*T* for each return period.
    ks_statistic : float
        Kolmogorov-Smirnov test statistic.
    ks_p_value : float
        Kolmogorov-Smirnov *p*-value.
    ks_valid : bool
        Always ``False`` — parameters estimated from the same data.
    intervals : list of ConfidenceInterval
        The interval of ``quantiles`` at each confidence level asked, in the order
        asked (ECO-091), by the delta method of the GEV of the negated minima (spec
        ``quantile_interval_delta``, extremes ``minima``); a bound of a discharge
        below 0 is NaN; not computed (null, the warning ``interval_not_computed``,
        ``nonregular_fit``) where the likelihood is not regular.
    """

    distribution_name: str
    parameters: dict[str, float]
    return_periods: NDArray[np.float64]
    quantiles: NDArray[np.float64]
    non_exceedance_probabilities: NDArray[np.float64]
    ks_statistic: float
    ks_p_value: float
    ks_valid: bool
    intervals: list[ConfidenceInterval] = field(default_factory=list)


@dataclass
class LowFlowSequence(JsonResultMixin):
    """A single drought (low-flow) sequence.

    Attributes
    ----------
    start_index : int
        Index in the original daily flow array where the sequence begins.
    end_index : int
        Index in the original daily flow array where the sequence ends
        (inclusive).
    duration_days : int
        Total length of the sequence in days (calendar days, bridged gaps
        included).
    min_flow : float
        Minimum flow observed during the sequence.
    mean_flow : float
        Mean flow of the days of the sequence that have a value.
    deficit_volume : float
        Cumulative deficit: ``sum(threshold - Q[i])`` for all days where
        ``Q[i] < threshold`` within the sequence window.
    missing_days : int
        Days of the sequence without a value (a ``NaN`` or an absent date).
    open_start, open_end : bool
        The day before the first (after the last) has no value: the sequence may
        have begun earlier (lasted longer).
    """

    start_index: int
    end_index: int
    duration_days: int
    min_flow: float
    mean_flow: float
    deficit_volume: float
    missing_days: int = 0
    open_start: bool = False
    open_end: bool = False


@dataclass
class LowFlowAnalysisResult(JsonResultMixin):
    """Summary of drought sequence detection.

    Attributes
    ----------
    threshold : float
        Threshold flow value used for event identification.
    sequences : list[LowFlowSequence]
        Detected drought sequences.
    total_deficit : float
        Sum of deficit volumes across all sequences.
    max_duration_days : int
        Duration of the longest individual sequence.
    n_events : int
        Total number of identified drought events.
    """

    threshold: float
    sequences: list[LowFlowSequence] = field(default_factory=list)
    total_deficit: float = 0.0
    max_duration_days: int = 0
    n_events: int = 0


# ---------------------------------------------------------------------------
# Main analysis class
# ---------------------------------------------------------------------------


class LowFlowAnalysis:
    """Low-flow frequency and drought sequence analysis.

    Parameters
    ----------
    daily_flows : NDArray[np.float64]
        Daily streamflow values (m³/s or any consistent unit).
    dates : NDArray[np.datetime64]
        Corresponding dates (dtype ``datetime64[D]``).
    return_periods : NDArray[np.float64] or None, optional
        Return periods for quantile estimation.  Defaults to
        ``[2, 5, 10, 20, 50, 100, 500, 1000]``.
    confidence_level : float or sequence of float, optional
        The confidence level, or distinct levels, of the intervals of the low-flow
        quantiles, each in (0, 1), by default 0.95 (``intervals`` of
        :meth:`fit_fisher_tippett`).
    min_year_days : int, optional
        The least number of days with a value of a year that has an annual minimum, 1
        to 366, by default 300 (ADR-0087); 366 asks for every day.

    Raises
    ------
    InvalidParameterError
        If *daily_flows* is empty or lengths of *daily_flows* and *dates*
        do not match, or a confidence level is not in (0, 1) or is given twice.

    Notes
    -----
    The annual minima are those of the hydrological years with enough days (see
    :meth:`annual_minima`); a ``NaN`` flow and a day absent from ``dates`` are
    days without a value. The return periods of the results are non-exceedance
    return periods: a low flow of return period *T* is equalled or undercut once
    in *T* years.

    Examples
    --------
    >>> import numpy as np
    >>> from hydrolog.statistics.low_flows import LowFlowAnalysis
    >>> rng = np.random.default_rng(0)
    >>> dates = np.arange(
    ...     np.datetime64("2010-11-01"),
    ...     np.datetime64("2020-11-01"),
    ...     dtype="datetime64[D]",
    ... )
    >>> flows = rng.uniform(1, 100, size=len(dates))
    >>> lfa = LowFlowAnalysis(flows, dates)  # doctest: +SKIP
    """

    def __init__(
        self,
        daily_flows: NDArray[np.float64],
        dates: NDArray[np.datetime64],
        return_periods: NDArray[np.float64] | None = None,
        *,
        confidence_level: float | Sequence[float] = 0.95,
        min_year_days: int = MIN_YEAR_DAYS,
    ) -> None:
        daily_flows = np.asarray(daily_flows, dtype=np.float64)
        dates = np.asarray(dates)

        if len(daily_flows) == 0 or len(dates) == 0:
            raise InvalidParameterError("daily_flows and dates must not be empty.")
        if len(daily_flows) != len(dates):
            raise InvalidParameterError(
                f"daily_flows (length {len(daily_flows)}) and dates "
                f"(length {len(dates)}) must have the same length."
            )

        self._flows = daily_flows
        self._dates = dates
        self._return_periods = (
            np.asarray(return_periods, dtype=np.float64)
            if return_periods is not None
            else _DEFAULT_RETURN_PERIODS.copy()
        )
        self._levels = confidence_levels(confidence_level)
        self._min_year_days = min_year_days

    # ------------------------------------------------------------------
    # Public methods
    # ------------------------------------------------------------------

    def annual_minima(self) -> NDArray[np.float64]:
        """Extract annual minimum flows (one per hydrological year that counts).

        Uses the Polish hydrological year (Nov 1 – Oct 31). A year counts when at
        least ``min_year_days`` of its days have a value (a ``NaN`` flow is a day
        without one) and the record neither begins nor ends inside it
        (:func:`statystyk.annual_extremes`). The minimum of a year with missing days
        may be higher than the true one. The other years are left out and named in a
        warning. A calendar-year series (1 January - 31 December) loses its first
        hydrological year (which lacks November and December) and its last one (which
        holds only those two months).

        Returns
        -------
        NDArray[np.float64]
            Array of annual minima, one value per hydrological year that counts,
            sorted by hydrological year.

        Raises
        ------
        CalculationError
            If the series has no hydrological year that counts.

        Warns
        -----
        UserWarning
            If years were left out, and if fewer than 10 years count.

        Notes
        -----
        Versions before 0.8.0 took the minimum of every hydrological year that
        appears in the dates, including the stub years at both ends of a
        calendar-year series (for a 1991-2020 series: 31 "years", the last holding
        only November and December 2020, with a minimum above the true annual one).
        """
        extremes = self._annual_extremes()
        if extremes.left_out:
            warnings.warn(
                IncompleteYears(
                    skipped=len(extremes.left_out),
                    total=len(extremes.left_out) + len(extremes.years),
                    years=extremes.incomplete_years,
                    days_with_data=[item.days_with_data for item in extremes.left_out],
                    days_in_year=[item.days_in_year for item in extremes.left_out],
                ),
                stacklevel=2,
            )
        years = len(extremes.years)
        if years < _MIN_RELIABLE_YEARS:
            warnings.warn(
                SmallSample(years=years, minimum=_MIN_RELIABLE_YEARS), stacklevel=2
            )
        return extremes.values.copy()

    def fit_fisher_tippett(self) -> LowFlowFrequencyResult:
        """Fit the Fisher-Tippett distribution of smallest values to annual minima.

        The annual minima are modelled with the generalized extreme value (GEV)
        distribution *for minima* (Fisher-Tippett distribution of smallest
        values; see :class:`LowFlowFrequencyResult` for the distribution
        function and its special cases, Gumbel minimum and Weibull). Because the
        minimum of a sample is the negative of the maximum of the negated sample,
        ``min(x) = -max(-x)``, the parameters are estimated by maximum
        likelihood from the *negated* minima with :data:`scipy.stats.genextreme`
        (Fisher & Tippett 1928; Gumbel 1958; Coles 2001, ch. 3), by Statystyk's
        search of maximum likelihood
        (:func:`statystyk.fit_maximum_likelihood`: the standardised
        sample, the L-moments' start, run again until it gains nothing). The
        quantile of the minima with non-exceedance probability
        ``p = 1/T`` is ``Q_T = -genextreme.isf(p, c, loc=-loc, scale=scale)``, the
        flow that is equalled or *not exceeded* once in *T* years on average.

        Returns
        -------
        LowFlowFrequencyResult
            Fitted result with quantile estimates.

        Raises
        ------
        CalculationError
            If the series has no hydrological year that counts.
        InvalidParameterError
            If the annual minima are refused by the spec ``fisher_tippett_minima``:
            ``details.reason`` ``precondition_failed`` with ``details.constraint``
            ``enough_values`` (fewer than 4), ``values_not_all_equal`` or
            ``likelihood_has_a_maximum`` (a shape of 1 or more puts the lower bound
            at the smallest minimum, the search ends at an end of the shapes it
            covers or does not settle), or ``outside_physical_range`` for a
            negative discharge minimum.

        Warns
        -----
        UserWarning
            If years were left out or fewer than 10 years count (see
            :meth:`annual_minima`), quantiles are left out as negative discharges
            (``negative_quantiles``), or an interval or bound is not computed
            (``interval_not_computed``).

        Notes
        -----
        Versions before 0.8.0 fitted the distribution of *maxima* directly to the
        minima and read its quantiles at ``p``. That is the mirror-image
        distribution family: it can approximate the bulk of the minima, but its
        left tail is not that of the smallest-value distribution, so the
        quantiles of rare droughts were biased, increasingly with ``T``, and could
        even be negative. The fit to the negated minima is consistent: for a
        sample from a minimum-type distribution its quantiles converge to the
        true ones.

        The fitted distribution is not constrained to positive flows: with
        ``shape <= 0`` the minima have no lower bound, and with ``shape > 0`` the
        bound ``loc - scale / shape`` may lie below 0 (WMO No. 1029, 2009, sec. 7.5,
        wants it at 0 or above). A quantile below 0 would be a negative discharge,
        which cannot occur: it is NaN, and the warning ``negative_quantiles`` names
        its return periods and the return period at which the fitted distribution
        reaches 0. Versions up to 0.8.1 returned such quantiles, and also those of
        scipy's ``fit`` stopped far from the maximum of the likelihood (the 10-year
        low flow -0.047 m³/s instead of 0.017 for 20 minima of a small stream). For
        short records (a few tens of years) the shape, and with it the quantiles of
        rare droughts, is very uncertain.

        The interval of the quantiles at each confidence level (``intervals``,
        ECO-091) is the delta method of the GEV of the negated minima with its
        observed information (spec ``quantile_interval_delta``, extremes
        ``minima``): a bound below 0 is NaN (``below_physical_range``), and a fit
        whose likelihood is not regular (scipy's c of 0.5 or more) has none
        (``nonregular_fit``).
        """
        return _fisher_tippett(
            self.annual_minima(),
            self._return_periods,
            discharge=True,
            levels=self._levels,
        )

    def empirical_frequency(self, method: str = "weibull") -> EmpiricalFrequency:
        """Compute empirical plotting positions for annual minima.

        Parameters
        ----------
        method : str, optional
            Plotting position method, by default ``"weibull"``.
            Options: ``"weibull"``, ``"hazen"``, ``"cunnane"``.

        Returns
        -------
        EmpiricalFrequency
            Annual minima sorted in descending order with exceedance
            probabilities and return periods.

        Notes
        -----
        The probabilities and return periods of the result belong to the
        *exceedance* of the minima: the deepest low flow has the largest
        exceedance probability ``n / (n + 1)`` and the shortest return period
        ``(n + 1) / n``. They are not the return periods of low flows used by
        :meth:`fit_fisher_tippett`; to compare the sample with the fitted
        quantiles use :meth:`empirical_non_exceedance`.
        """
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            minima = self.annual_minima()

        return compute_plotting_positions(minima, method=method)

    def empirical_non_exceedance(
        self, method: str = "weibull"
    ) -> LowFlowEmpiricalFrequency:
        """Compute empirical non-exceedance plotting positions of annual minima.

        The empirical counterpart of :meth:`fit_fisher_tippett`, in the same
        convention: the annual minima are sorted ascending, the ``m``-th smallest
        gets the non-exceedance probability ``F = m / (n + 1)`` (Weibull) and the
        return period ``T = 1 / F``, the average interval in years between years
        whose minimum is equal to or lower than the value (WMO No. 1029, 2009;
        Tallaksen and van Lanen, 2004). The deepest low flow of ``n`` years has
        ``T = n + 1``; compare these ``(F, value)`` pairs with the fitted
        quantiles at ``F = 1 / T``.

        Parameters
        ----------
        method : str, optional
            Plotting position method, by default ``"weibull"``.
            Options: ``"weibull"`` (``F = m / (n + 1)``), ``"hazen"``
            (``F = (m - 0.5) / n``), ``"cunnane"`` (``F = (m - 0.4) / (n + 0.2)``).

        Returns
        -------
        LowFlowEmpiricalFrequency
            Annual minima sorted in ascending order with non-exceedance
            probabilities and return periods.

        Raises
        ------
        CalculationError
            If the series has no hydrological year that counts.
        InvalidParameterError
            If ``method`` is not one of the supported options.
        """
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            minima = self.annual_minima()

        return compute_non_exceedance_positions(minima, method=method)

    def detect_sequences(
        self,
        threshold: float,
        min_duration_days: int = 5,
        max_gap_days: int = 4,
    ) -> LowFlowAnalysisResult:
        """Detect drought (low-flow) sequences using threshold level method.

        A drought event is defined as a continuous period where streamflow
        falls below *threshold*.  Short gaps between two sub-threshold runs
        are bridged if the gap length is strictly less than *max_gap_days*
        (i.e. gap < max_gap_days).  After merging, only sequences whose
        total duration meets or exceeds *min_duration_days* are retained.

        The flows are laid on the calendar of their dates: a day whose date is
        absent or whose flow is ``NaN`` has no value, is never below the threshold
        and counts as a gap day (:func:`statystyk.threshold_runs`), so a
        series with gaps in the record has its sequences across them.

        Parameters
        ----------
        threshold : float
            Flow threshold (same unit as *daily_flows*), any finite number: a stage
            may lie at or below the gauge zero, and no flow is below a threshold of 0.
        min_duration_days : int, optional
            Minimum event duration to report, by default 5 days.
        max_gap_days : int, optional
            Maximum gap length (exclusive) that triggers merging of two
            adjacent events, by default 4 days.

        Returns
        -------
        LowFlowAnalysisResult
            Detected sequences with summary statistics.

        Notes
        -----
        Deficit volume is computed as::

            deficit = Σ max(threshold − Q[i], 0)  for i in sequence window

        This includes gap days (which contribute zero deficit if Q > threshold)
        when two runs are merged; days without a value contribute nothing. The
        minimum and the mean are those of the days with a value.

        Versions before 0.8.1 refused a threshold at or below 0, so the low-stage
        periods of a gauge whose mean annual minimum stage (SNW) lies below its zero
        could not be found.

        Raises
        ------
        InvalidParameterError
            If threshold is not finite, min_duration_days < 1 or the dates do not
            increase strictly.
        """
        if not math.isfinite(threshold):
            raise InvalidParameterError(f"threshold must be finite, got {threshold}")
        if min_duration_days < 1:
            raise InvalidParameterError(
                f"min_duration_days must be >= 1, got {min_duration_days}"
            )
        dates = np.asarray(self._dates).astype("datetime64[D]")
        if np.any(dates[1:] <= dates[:-1]):
            raise InvalidParameterError("the dates must increase strictly")

        _, flows = on_daily_calendar(self._flows, dates)
        present = ~np.isnan(flows)
        with np.errstate(invalid="ignore"):
            below = present & (flows < threshold)
        starts, ends = threshold_runs(
            below, min_duration_days=min_duration_days, max_gap_days=max_gap_days
        )
        # The calendar day of each flow, to give the positions in the given arrays.
        offsets = (dates - dates[0]).astype(np.int64)
        last = flows.size - 1
        sequences: list[LowFlowSequence] = []
        for start, end in zip(starts.tolist(), ends.tolist(), strict=True):
            window = flows[start : end + 1]
            known = window[~np.isnan(window)]
            sequences.append(
                LowFlowSequence(
                    start_index=int(np.searchsorted(offsets, start)),
                    end_index=int(np.searchsorted(offsets, end)),
                    duration_days=end - start + 1,
                    min_flow=float(known.min()),
                    mean_flow=float(known.mean()),
                    deficit_volume=float(np.sum(np.maximum(threshold - known, 0.0))),
                    missing_days=int(window.size - known.size),
                    open_start=start == 0 or not bool(present[start - 1]),
                    open_end=end == last or not bool(present[end + 1]),
                )
            )

        total_deficit = sum(seq.deficit_volume for seq in sequences)
        max_duration = max((seq.duration_days for seq in sequences), default=0)

        return LowFlowAnalysisResult(
            threshold=threshold,
            sequences=sequences,
            total_deficit=total_deficit,
            max_duration_days=max_duration,
            n_events=len(sequences),
        )

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _annual_extremes(self) -> AnnualExtremes:
        """Annual minima of the hydrological years of the series that count.

        Raises
        ------
        CalculationError
            If the series has no hydrological year that counts.
        """
        extremes = annual_extremes(
            self._flows, self._dates, "min", min_year_days=self._min_year_days
        )
        if len(extremes.years) == 0:
            raise CalculationError(
                "The series has no hydrological year (1 November - 31 October) with "
                f"at least {self._min_year_days} days with a value that the record "
                "neither begins nor ends inside, so there are no annual minima",
                details={"incomplete_years": extremes.incomplete_years},
                hint="Give a longer record, or lower min_year_days for years with "
                "gaps.",
            )
        return extremes


def fit_fisher_tippett_minima(
    minima: NDArray[np.float64],
    return_periods: NDArray[np.float64] | None = None,
    *,
    discharge: bool = True,
    confidence_level: float | Sequence[float] = 0.95,
) -> LowFlowFrequencyResult:
    """Fit the Fisher-Tippett distribution of smallest values to annual minima.

    The fit of :meth:`LowFlowAnalysis.fit_fisher_tippett` for minima that are
    already known, such as the smaller of IMGW-PIB's half-year minima: maximum
    likelihood of :data:`scipy.stats.genextreme` on the negated minima, the quantile
    of return period ``T`` at the non-exceedance probability ``1 / T``.

    Parameters
    ----------
    minima : NDArray[np.float64]
        Annual minima in the unit of the series.
    return_periods : NDArray[np.float64] or None, optional
        Return periods [years]; by default 2, 5, 10, 20, 50, 100, 500 and 1000.
    discharge : bool, optional
        Whether the minima are discharges, which cannot be negative (the default): a
        quantile below 0 is then NaN with the warning ``negative_quantiles``. False
        for a variable without that limit, such as a stage, whose zero is the
        gauge's.
    confidence_level : float or sequence of float, optional
        The confidence level, or distinct levels, of the intervals of the quantiles,
        each in (0, 1), by default 0.95 (see
        :meth:`LowFlowAnalysis.fit_fisher_tippett`).

    Returns
    -------
    LowFlowFrequencyResult
        The fitted parameters, the low-flow quantiles, their intervals and the K-S
        statistics.

    Raises
    ------
    InvalidParameterError
        If a minimum is not a finite number, a confidence level is not in (0, 1) or
        is given twice, or the minima are refused by the spec
        ``fisher_tippett_minima`` (see :meth:`LowFlowAnalysis.fit_fisher_tippett`).

    Warns
    -----
    UserWarning
        If fewer than 10 minima are given (``small_sample``), quantiles are left
        out as negative discharges (``negative_quantiles``), or an interval or bound
        is not computed (``interval_not_computed``).
    """
    levels = confidence_levels(confidence_level)
    sample = np.asarray(minima, dtype=np.float64)
    if not np.all(np.isfinite(sample)):
        raise InvalidParameterError(
            "minima must hold finite numbers only (no NaN or infinity).",
            details={"option": "minima", "reason": "not_finite"},
        )
    if sample.size < _MIN_RELIABLE_YEARS:
        warnings.warn(
            SmallSample(years=int(sample.size), minimum=_MIN_RELIABLE_YEARS),
            stacklevel=2,
        )
    periods = (
        np.asarray(return_periods, dtype=np.float64)
        if return_periods is not None
        else _DEFAULT_RETURN_PERIODS.copy()
    )
    return _fisher_tippett(sample, periods, discharge=discharge, levels=levels)


def _fisher_tippett(
    minima: NDArray[np.float64],
    periods: NDArray[np.float64],
    *,
    discharge: bool,
    levels: tuple[float, ...],
) -> LowFlowFrequencyResult:
    """Return the fit of :func:`fit_fisher_tippett_minima`, its K-S and intervals."""
    variable = "discharge" if discharge else "stage"
    try:
        fit = fisher_tippett_minima(minima, periods, variable)
    except InvalidParameterError as exc:
        zeros = int(np.count_nonzero(np.asarray(minima) == 0.0))
        unfitted = ("likelihood_has_a_maximum", "values_not_all_equal")
        if not discharge or zeros < 2 or exc.details.get("constraint") not in unfitted:
            raise
        raise InvalidParameterError(
            f"{zeros} of the {len(minima)} annual minima are 0: the river runs dry in "
            "those years, and a continuous distribution fits no repeated zeros",
            details={**exc.details, "zero_minima": zeros, "minima": len(minima)},
            hint="Describe such a river by the share of its dry years and its low-flow "
            "sequences below a threshold (`stats low-flow-sequences`).",
        ) from None
    fitted = genextreme(fit.shape, loc=0.0 - fit.loc, scale=fit.scale)
    # K-S test (informational; invalid when parameters estimated from data).
    # The statistic is the same for a sample and its mirror image.
    ks_stat, ks_pval = kstest(-np.asarray(minima, dtype=np.float64), fitted.cdf)
    try:
        delta = quantile_interval_delta(
            minima,
            "gev",
            fit.shape,
            fit.loc,
            fit.scale,
            periods,
            levels,
            variable,
            "minima",
        )
        intervals = interval_entries(levels, "delta", delta.lower, delta.upper)
    except InvalidParameterError as exc:
        if exc.details.get("constraint") != "regular_likelihood":
            raise
        warnings.warn(
            IntervalNotComputed(
                reason="nonregular_fit",
                confidence_levels=list(levels),
                distribution="fisher_tippett",
                fit_method="mle",
                return_periods=None,
                complete_years=None,
                required_years=None,
            ),
            stacklevel=3,
        )
        intervals = intervals_not_computed(levels)
    return LowFlowFrequencyResult(
        distribution_name="fisher_tippett",
        parameters={"shape": fit.shape, "loc": fit.loc, "scale": fit.scale},
        return_periods=np.asarray(periods, dtype=np.float64).copy(),
        quantiles=fit.quantiles,
        non_exceedance_probabilities=1.0 / np.asarray(periods, dtype=np.float64),
        ks_statistic=float(ks_stat),
        ks_p_value=float(ks_pval),
        ks_valid=False,
        intervals=intervals,
    )


# --- the spec of the Fisher-Tippett distribution of minima ---------------------


class FisherTippettMinima(NamedTuple):
    """Fisher-Tippett distribution of minima, quantiles (spec fisher_tippett_minima)."""

    shape: float
    loc: float
    scale: float
    quantiles: NDArray[np.float64]


_STATION_223207: Final = (
    27.3, 38.0, 72.9, 53.6, 45.7, 37.0, 21.7, 36.6, 43.1, 12.6, 20.7, 66.7, 76.6,
    53.1, 15.7, 66.6, 78.0, 53.1, 62.6, 40.7, 51.6, 23.1, 23.4, 23.0, 6.0,
)  # fmt: skip
"""The AM(7) annual minima of station 223207 (WMO-No. 1029, table 7.1): the typical
sample of the generated tests."""
_UNBOUNDED_MINIMA: Final = (19.0, *[10.0] * 8, 9.5)
"""Minima whose negated sample has a GEV likelihood without a maximum (its upper
bound runs to the largest value, Smith 1985)."""
_NEGATED: Final = (
    "min(x) = -max(-x): the Fisher-Tippett distribution of the minima is the GEV of "
    "the negated minima, F(x) = 1 - exp{-[1 + c (x - loc) / scale]^(1/c)} with "
    "scipy's genextreme shape c and the location -loc of the negated sample"
)


def _negated_fit(minima: NDArray[np.float64]) -> FittedParameters | None:
    """Return the maximum-likelihood GEV of the negated minima, None without one.

    Statystyk's :func:`~statystyk.fit_maximum_likelihood` refuses a sample
    whose likelihood has no maximum its search settles on (its precondition
    ``likelihood_has_a_maximum``), the only one of its preconditions the negated
    minima can fail once those of ``fisher_tippett_minima`` before it hold. Its
    search is cached by the sample's bytes, so the precondition and the fit run one.
    """
    try:
        return fit_maximum_likelihood(-minima, "gev")
    except InvalidParameterError:
        return None


def _gev_of_the_negated(run: Callable[..., Values]) -> None:
    """Assert that the fit is the mirrored maximum-likelihood GEV of the negated."""
    periods = [1.5, 2.0, 10.0, 100.0, 1000.0]
    out = run(minima=list(_STATION_223207), return_periods_years=periods)
    gev = fit_maximum_likelihood([-value for value in _STATION_223207], "gev")
    assert_within(
        [out.real("shape"), out.real("loc"), out.real("scale")],
        [gev.shape, -gev.loc, gev.scale],
        rel=4.5e-16,
        abs=1e-300,
        reason="the same search on the same negated sample",
    )
    assert_within(
        out.array("quantiles"),
        -gev_quantiles(gev.shape, gev.loc, gev.scale, periods),
        rel=4.5e-16,
        abs=1e-300,
        reason="the non-exceedance 1/T of the minima is the exceedance 1/T of the "
        "negated minima, the same inverse survival function",
    )


FISHER_TIPPETT: Final = FormulaSpec(
    name="fisher_tippett_minima",
    title="Fisher-Tippett distribution of annual minima by maximum likelihood and its "
    "quantiles",
    function="hydrolog.statistics.low_flows.fisher_tippett_minima",
    family="statistic",
    equation=(
        "F(x) = 1 - exp{-[1 + c (x - loc) / scale]^(1/c)}, the GEV of -x (scipy's "
        "genextreme with shape c and location -loc) fitted to the negated minima by "
        "maximum likelihood (fit_maximum_likelihood); Q_T = loc + scale ((-ln(1 - "
        "1/T))**c - 1) / c at the non-exceedance 1/T, loc + scale ln(-ln(1 - 1/T)) "
        "for c = 0; a quantile of a discharge below 0 is a gap"
    ),
    latex=(
        r"F(x) = 1 - \exp\left\{-\left[1 + c\,\frac{x - \xi}{\alpha}\right]^{1/c}"
        r"\right\},\quad Q_T = \xi + \frac{\alpha}{c}\left[\left(-\ln\left(1 - "
        r"\frac{1}{T}\right)\right)^{c} - 1\right]"
    ),
    variables=(
        Variable(
            name="minima",
            symbol="x_i",
            unit="m3/s",
            kind="real_array",
            description="Annual minima of a discharge or a stage.",
            physical=_ANY_VALUE,
            applicability="unstated",
            typical=_MINIMA,
        ),
        Variable(
            name="return_periods_years",
            symbol="T",
            unit="years",
            kind="real_array",
            description="Return periods: the quantile of T years is undercut with the "
            "probability 1/T in a year.",
            physical=Range(
                low=1.0,
                low_inclusive=False,
                test_high=1.0e6,
                test_reason="a million years tests the far lower tail; droughts are "
                "estimated for at most a thousand years",
            ),
            applicability="unstated",
            typical=Range(
                low=2.0,
                high=1000.0,
                source=Source(
                    citation="Hydrolog (2026). stats low-flow and Obserwator's "
                    "low_flow.Q",
                    locator="the default return periods, 2 to 1000 years",
                    url="https://github.com/Daldek/Hydrolog",
                ),
            ),
        ),
        Variable(
            name="variable",
            symbol="v",
            unit="-",
            kind="choice",
            description="What the minima are: a discharge, never below 0, or a stage, "
            "whose 0 is the gauge's.",
            choices=("discharge", "stage"),
        ),
    ),
    outputs=(
        Output(
            name="shape",
            unit="-",
            symbol="c",
            description="Shape c of scipy's genextreme of the negated minima: a lower "
            "bound loc - scale / c of the minima for c > 0.",
            physical=Range(),
        ),
        Output(name="loc", unit="m3/s", symbol=r"\xi", physical=Range()),
        Output(
            name="scale",
            unit="m3/s",
            symbol=r"\alpha",
            physical=Range(low=0.0, low_inclusive=False),
        ),
        Output(
            name="quantiles",
            unit="m3/s",
            kind="real_array",
            symbol="Q_T",
            description="The minima of the return periods; a gap where a discharge "
            "would be negative.",
            physical=Range(),
            gaps_allowed=True,
        ),
    ),
    sources=(
        Source(
            citation=_WMO_1029,
            locator="sect. 7.5, p. 62: if X is EV III distributed, -X is Weibull "
            "distributed; eq. 7.14, p. 64: T of the event X <= x_p",
            url=_WMO_1029_URL,
        ),
        Source(
            citation="Coles, S. (2001). An Introduction to Statistical Modeling of "
            "Extreme Values. Springer",
            locator="sect. 3.1.4: min(X) = -max(-X), the GEV of minima",
            access="author-provided",
        ),
    ),
    constraints=(
        Constraint(
            name="enough_values",
            cls="precondition",
            check=lambda x: x.array("minima").size >= 4,
            text="n >= 4",
            source=Source(
                citation=_SMITH_1985,
                locator="n values fit n parameters exactly, where the likelihood "
                "has no maximum: one value more than the three parameters",
                access="author-provided",
            ),
            satisfied={"minima": [1.0, 2.0, 4.0, 8.0, 16.0]},
            violated={"minima": [1.0, 2.0, 4.0]},
            boundary={"minima": [1.0, 2.0, 4.0, 8.0]},
        ),
        Constraint(
            name="values_not_all_equal",
            cls="precondition",
            check=lambda x: bool(np.ptp(x.array("minima")) > 0.0),
            text="min(x) < max(x)",
            source=Source(
                citation=_WMO_1029,
                locator="sect. 7.5: a distribution of the minima needs their spread",
                url=_WMO_1029_URL,
            ),
            satisfied={"minima": [5.0, 6.0, 6.0, 7.0]},
            violated={"minima": [5.0, 5.0, 5.0, 5.0]},
        ),
        Constraint(
            name="discharges_not_negative",
            cls="physical",
            check=lambda x: (
                x.choice("variable") != "discharge"
                or bool(np.min(x.array("minima")) >= 0.0)
            ),
            text="min(x) >= 0 for a discharge",
            source=Source(
                citation=_WMO_1029,
                locator="sect. 7.5, p. 62: the lower bound of the minima of a flow "
                "is 0 or above",
                url=_WMO_1029_URL,
            ),
            satisfied={"variable": "discharge"},
            violated={"variable": "discharge", "minima": [-0.01, 2.0, 4.0, 8.0]},
            boundary={"variable": "discharge", "minima": [0.0, 2.0, 4.0, 8.0, 16.0]},
        ),
        Constraint(
            name="likelihood_has_a_maximum",
            cls="precondition",
            check=lambda x: _negated_fit(x.array("minima")) is not None,
            text="the GEV likelihood of the negated minima has a maximum the search "
            "settles on (precondition likelihood_has_a_maximum of "
            "fit_maximum_likelihood)",
            source=Source(
                citation=_SMITH_1985,
                locator="the bound placed at the closest value makes the likelihood "
                "grow without limit",
                access="author-provided",
            ),
            satisfied={"variable": "stage"},
            violated={"minima": list(_UNBOUNDED_MINIMA)},
        ),
    ),
    properties=Properties(
        units="homogeneous",
        scalings=(
            Scaling(
                name="unit_of_the_minima",
                inputs={"minima": 1.0},
                outputs={"loc": 1.0, "scale": 1.0, "quantiles": 1.0},
                tolerance=Tolerance(
                    abs=1e-300,
                    rel=4.5e-16,
                    reason="the search runs on the sample divided by a power of two "
                    "and the quantile is loc + scale times the standard one, so "
                    "doubling the minima rounds alike",
                ),
            ),
        ),
        limits=(
            Limit(
                name="gev_of_the_negated",
                text="the parameters and quantiles are those of the maximum-likelihood "
                "GEV of the negated minima, mirrored",
                check=_gev_of_the_negated,
            ),
        ),
    ),
    validation="none: the maximum-likelihood fit of the distribution of minima",
    formula_version=1,
    status="oracle only",
    conventions=(
        _NEGATED,
        "the quantile of T years at the non-exceedance probability 1/T (WMO-No. 1029 "
        "eq. 7.14), from the inverse survival function of the negated sample",
        "a discharge quantile below 0 is a gap (NaN, null in JSON) with the notice "
        "negative_quantiles; a stage keeps it",
        "the search of fit_maximum_likelihood: the GEVs with a mean, -1 < c < 1",
    ),
    assumptions=("the annual minima are independent and identically distributed",),
    notices=("negative_quantiles",),
    traps={
        "singular_at_bound": "constraint case likelihood_has_a_maximum-violated: the "
        "density infinite at a bound placed on a value",
        "unbounded_iteration": "the search of Statystyk's fit_maximum_likelihood "
        "(its tests/unit/test_formulas_flood_frequency.py, "
        "test_a_search_that_does_not_settle_is_refused)",
        "gap_propagation": "type case minima-nan_element: a gap is refused; the gaps "
        "of the quantiles are the negative discharges",
    },
    oracles=(
        Oracle(
            kind="algorithm",
            description="the maximum-likelihood GEV of the negated minima and its "
            "quantiles, mirrored",
            test="tests/unit/test_formulas_low_flows.py (limit gev_of_the_negated)",
        ),
        Oracle(
            kind="frozen",
            description="evd 2.3.7.1 fgev and extRemes 2.2.1 fevd on the negated "
            "minima of a small stream: log-likelihood "
            "54.537, Q10 0.017422 m3/s",
            test="tests/unit/test_maximum_likelihood.py "
            "(test_small_stream_low_flows_are_the_maximum_and_never_negative)",
            conventions=("evd's xi of the negated sample is -c",),
        ),
    ),
    base={
        "minima": list(_STATION_223207),
        "return_periods_years": [2.0, 10.0, 100.0],
        "variable": "discharge",
    },
)


def fisher_tippett_minima(
    minima: NDArray[np.float64] | list[float] | tuple[float, ...],
    return_periods_years: NDArray[np.float64] | list[float] | tuple[float, ...],
    variable: str,
) -> FisherTippettMinima:
    """Return the Fisher-Tippett distribution of minima, spec fisher_tippett_minima.

    Parameters
    ----------
    minima : array_like of float
        Annual minima.
    return_periods_years : array_like of float
        Return periods [years].
    variable : str
        ``"discharge"`` or ``"stage"``.

    Returns
    -------
    FisherTippettMinima
        The parameters and the quantile of each return period.

    Raises
    ------
    InvalidParameterError
        If an input is refused by the spec.

    Warns
    -----
    NegativeQuantiles
        If quantiles of a discharge are left out as negative.
    """
    x = checked_inputs(
        FISHER_TIPPETT,
        minima=minima,
        return_periods_years=return_periods_years,
        variable=variable,
    )
    fit = _negated_fit(x.array("minima"))
    if fit is None:  # the precondition likelihood_has_a_maximum holds
        raise CalculationError("fisher_tippett_minima: the search ended without a fit")
    c, loc_negated, scale = fit
    fitted = genextreme(c, loc=loc_negated, scale=scale)
    periods = x.array("return_periods_years")
    # the non-exceedance 1/T of the minima is the exceedance 1/T of the negated
    quantiles = np.asarray(0.0 - fitted.isf(1.0 / periods), dtype=np.float64)
    negative = quantiles < 0.0
    if x.choice("variable") == "discharge" and negative.any():
        # the distribution reaches below zero flow: F(0) = P(-x >= 0) > 1 / T
        warnings.warn(
            NegativeQuantiles(
                return_periods=[float(period) for period in periods[negative]],
                zero_return_period=float(1.0 / fitted.sf(0.0)),
            ),
            stacklevel=2,
        )
        quantiles = np.where(negative, np.nan, quantiles)
    # ``0.0 - x`` instead of ``-x``: a location of 0 must give 0.0, not -0.0.
    out = checked_outputs(
        FISHER_TIPPETT,
        {"shape": c, "loc": 0.0 - loc_negated, "scale": scale, "quantiles": quantiles},
    )
    return FisherTippettMinima(
        out.real("shape"), out.real("loc"), out.real("scale"), out.array("quantiles")
    )


SPECS: Final = (FISHER_TIPPETT,)
"""The Tier A formulas of the module, in the order of ``docs/FORMULAS.md``."""

# --- the Tier B formulas of the low-flow sequences ----------------------------------

_THRESHOLD_LEVEL: Final = Source(
    citation="WMO (2008). Manual on Low-flow Estimation and Prediction, WMO-No. 1029, "
    "Operational Hydrology Report No. 50 (Gustard, A. and Demuth, S., eds.)",
    locator="sect. 8.2, pp. 71-72: a deficit starts when the flow goes below the "
    "threshold and ends as soon as it returns above it, with its duration, volume, "
    "minimum flow and time of occurrence; the IT method pools deficits that occur "
    "less than t_min days apart, d_pool = d_i + d_i+1 and v_pool = v_i + v_i+1 "
    "(eqs. 8.1)",
    url=_WMO_1029_URL,
)
_FLEIG: Final = Source(
    citation="Fleig, A.K., Tallaksen, L.M., Hisdal, H. and Demuth, S. (2006). A global "
    "evaluation of streamflow drought characteristics. Hydrology and Earth System "
    "Sciences 10, 535-552",
    locator="sect. 2.1, p. 539, eqs. (1) and (2): the full duration of a pooled "
    "drought runs from the first day of the first event to the last day of the last, "
    "the excess periods included, and its deficit volume is the sum of the pooled "
    "deficits",
    url="https://hess.copernicus.org/articles/10/535/2006/hess-10-535-2006.pdf",
)
_DAY: Final = Constant(
    name="day",
    value=UNITS["d"].factor,
    unit="s/d",
    symbol=r"\Delta t",
    source=UNITS["d"].source,
)

TIER_B: Final = (
    TierBSpec(
        name="low_flow_sequences",
        function="hydrolog.statistics.low_flows.LowFlowAnalysis.detect_sequences",
        definition="the flows laid on the calendar of their dates; the runs of days "
        "with a value below the threshold T, Q < T (threshold_runs, by default "
        "min_duration_days 5 and max_gap_days 4); per sequence its duration in "
        "calendar days (gap days included), the minimum and the mean of its days with "
        "a value, the deficit sum(max(T - Q, 0)) over its days with a value in the "
        "unit of the series times a day, its days without a value and whether the day "
        "before (after) it has no value; the sum of the deficits, the longest "
        "duration and the number of sequences",
        convention="below is Q < T, as WMO-No. 1029 (p. 71) and the IMGW-PIB glossary "
        "(29, 'niższe od') say, not Q <= T of Yevjevich in Tokarczyk (2010, p. 33) "
        "or of lfstat; the deficit of a pooled sequence is the sum of the deficits of "
        "its runs, the excess of the days between them not subtracted (Fleig et al. "
        "2006, eq. 2; WMO-No. 1029, eq. 8.1(b); lfstat's vbt, while lfstat's volume "
        "subtracts it); a day without a value adds no deficit and is a gap day; the "
        "defaults are NIŻÓWKA's minimum of 5 days and pooling across 3 days "
        "(Tokarczyk 2010, p. 34); any finite threshold, so a stage below its gauge's "
        "zero too",
        source=_FLEIG,
    ),
    TierBSpec(
        name="low_flow_deficit_volumes",
        function="hydrolog.operations.stats.stats_low_flow_sequences",
        definition="the deficit of a discharge series in m3/s as a volume, "
        "deficit_volume_m3 = deficit x 86,400 s/d [m3], of each sequence, of each "
        "hydrological year and of the period; None for a stage (parameter H); a "
        "sequence counts in the hydrological year of its first day, with its whole "
        "duration and deficit",
        convention="the day of 86,400 s (the SI's non-SI day, BIPM 2019, table 8, "
        "from the units table of nogat_formulas): the daily deficits [m3/s] times the "
        "days give m3, the deficit volume of WMO-No. 1029 (sect. 8.3 (c)(iii), 'the "
        "sum of the daily deficit flows multiplied by the duration in days'); "
        "Tokarczyk (2010, p. 34, eq. 1) sums (Q0 - Q_t) Δt with Δt a day",
        source=_THRESHOLD_LEVEL,
        constants=(_DAY,),
    ),
)
"""The Tier B formulas of the module (CMP-2.2): the low-flow sequences of
:meth:`LowFlowAnalysis.detect_sequences`, which runs Statystyk's ``threshold_runs``,
and their volumes in ``stats low-flow-sequences``."""
